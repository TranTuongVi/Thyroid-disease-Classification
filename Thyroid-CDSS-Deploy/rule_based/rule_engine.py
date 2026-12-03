"""Rule Engine thực thi nguyên trạng 9 quy tắc C5.0 cho dự án Thyroid-CDSS.

Đặc điểm chính:
- Unordered ruleset: đánh giá độc lập toàn bộ 9 quy tắc.
- Confidence-weighted voting: cộng dồn confidence cho từng lớp kích hoạt.
- Phá hòa phiếu 3 bậc tất định:
  1. Tổng điểm confidence cao nhất.
  2. Confidence của quy tắc đơn lẻ cao nhất trong lớp (`highest_confidence_class`).
  3. Thứ tự ưu tiên lớp cố định: `negative` (default_class) > `compensated` > `primary`.
- Default class fallback: trả về `negative` với cờ `is_default=True` khi 0 luật kích hoạt.
- Cảnh báo lâm sàng phụ trợ (`DEC-004` Quyết định 4): gắn cờ `SUSPECT_SECONDARY_HYPOTHYROID`
  khi `TSH <= 6.0` và (`TT4 <= 61.0` hoặc `FTI <= 65.0`), không làm thay đổi nhãn dự đoán C5.0.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping, Optional, Sequence

from rule_based.data_adapter import AdaptedRecord

EvidenceStatus = Literal["RULE_TRIGGERED", "DEFAULT_FALLBACK"]

_DEFAULT_RULES_PATH = Path(__file__).resolve().parent / "c5_original_rules.json"
_VALID_OPERATORS = {"==", ">", "<=", "<", ">="}
_CLASS_PRIORITY: dict[str, int] = {
    "negative": 3,
    "compensated": 2,
    "primary": 1,
}


@dataclass(frozen=True)
class RulePrediction:
    """Kết quả suy luận có cấu trúc cho một bản ghi bệnh nhân."""

    predicted_class: str
    is_default: bool
    triggered_rule_ids: tuple[int, ...]
    triggered_rules: tuple[dict[str, Any], ...]
    class_scores: dict[str, float]
    max_rule_confidence: dict[str, float]
    has_conflict: bool
    tie_broken: bool
    missing_attributes: tuple[str, ...]
    evidence_status: EvidenceStatus
    clinical_alert: Optional[str]


class RuleEngine:
    """Bộ suy luận dựa trên 9 quy tắc C5.0 nguyên bản."""

    def __init__(self, rules_path: Path | str | None = None) -> None:
        resolved_path = Path(rules_path) if rules_path is not None else _DEFAULT_RULES_PATH
        with resolved_path.open("r", encoding="utf-8") as f:
            spec = json.load(f)

        self.metadata: dict[str, Any] = spec["ruleset_metadata"]
        self.rules: list[dict[str, Any]] = spec["rules"]
        self.default_class: str = self.metadata["default_class"]
        self.required_attributes: list[str] = self.metadata["required_attributes"]

        self._validate_spec()

    def _validate_spec(self) -> None:
        if len(self.rules) != 9:
            raise ValueError(f"Bộ quy tắc phải có đúng 9 luật, hiện có {len(self.rules)}.")
        if self.default_class != "negative":
            raise ValueError(f"default_class phải là 'negative', hiện là {self.default_class!r}.")

        for rule in self.rules:
            conf = rule.get("confidence")
            if not isinstance(conf, (int, float)) or not (0.0 < float(conf) <= 1.0):
                raise ValueError(f"Rule {rule.get('rule_id')} có confidence không hợp lệ: {conf!r}.")
            conditions = rule.get("conditions", [])
            if not conditions:
                raise ValueError(f"Rule {rule.get('rule_id')} có danh sách conditions rỗng.")
            for cond in conditions:
                op = cond.get("operator")
                if op not in _VALID_OPERATORS:
                    raise ValueError(f"Rule {rule.get('rule_id')} chứa toán tử không hợp lệ: {op!r}.")

    @staticmethod
    def _is_missing(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, float):
            return math.isnan(value) or math.isinf(value)
        if isinstance(value, str):
            return value.strip().lower() in {"?", "", "na", "nan", "none", "null"}
        return False

    @classmethod
    def evaluate_condition(cls, value: Any, operator: str, threshold: Any) -> bool:
        """Đánh giá một điều kiện đơn lẻ; trả về `False` nếu giá trị bị thiếu."""
        if cls._is_missing(value):
            return False

        if operator == "==":
            if isinstance(value, bool):
                norm_val = "t" if value else "f"
            else:
                norm_val = str(value).strip().lower()
            return norm_val == str(threshold).strip().lower()

        try:
            num_val = float(value)
            num_thresh = float(threshold)
        except (TypeError, ValueError):
            return False

        if math.isnan(num_val) or math.isinf(num_val):
            return False

        if operator == ">":
            return num_val > num_thresh
        if operator == "<=":
            return num_val <= num_thresh
        if operator == "<":
            return num_val < num_thresh
        if operator == ">=":
            return num_val >= num_thresh
        raise ValueError(f"Toán tử không được hỗ trợ: {operator!r}")

    @classmethod
    def match_rule(cls, features: Mapping[str, Any], rule: Mapping[str, Any]) -> bool:
        """Kiểm tra một bản ghi có thỏa mãn toàn bộ điều kiện của quy tắc hay không."""
        for cond in rule["conditions"]:
            attr = cond["attribute"]
            val = features.get(attr)
            if not cls.evaluate_condition(val, cond["operator"], cond["value"]):
                return False
        return True

    @staticmethod
    def aggregate_votes(
        triggered_rules: Sequence[Mapping[str, Any]],
    ) -> tuple[str, dict[str, float], dict[str, float], bool, bool]:
        """Tổng hợp phiếu bầu có trọng số confidence và phá hòa 3 bậc tất định."""
        class_scores: dict[str, float] = {}
        max_rule_confidence: dict[str, float] = {}

        for rule in triggered_rules:
            cls_name = str(rule["target_class"])
            conf = float(rule["confidence"])
            class_scores[cls_name] = class_scores.get(cls_name, 0.0) + conf
            prev_max = max_rule_confidence.get(cls_name, 0.0)
            if conf > prev_max:
                max_rule_confidence[cls_name] = conf

        has_conflict = len(class_scores) > 1

        ranked_classes = sorted(
            class_scores.keys(),
            key=lambda c: (
                round(class_scores[c], 12),
                round(max_rule_confidence[c], 12),
                _CLASS_PRIORITY.get(c, 0),
            ),
            reverse=True,
        )

        winner = ranked_classes[0]
        tie_broken = False
        if len(ranked_classes) > 1:
            top_score = round(class_scores[ranked_classes[0]], 12)
            second_score = round(class_scores[ranked_classes[1]], 12)
            tie_broken = top_score == second_score

        return winner, class_scores, max_rule_confidence, has_conflict, tie_broken

    @classmethod
    def evaluate_clinical_alert(cls, features: Mapping[str, Any]) -> Optional[str]:
        """Gắn cờ cảnh báo suy giáp thứ phát tiềm ẩn theo DEC-004 Quyết định 4."""
        tsh = features.get("TSH")
        tt4 = features.get("TT4")
        fti = features.get("FTI")

        if cls._is_missing(tsh):
            return None
        try:
            tsh_val = float(tsh)
        except (TypeError, ValueError):
            return None

        if tsh_val > 6.0:
            return None

        low_tt4 = False
        if not cls._is_missing(tt4):
            try:
                low_tt4 = float(tt4) <= 61.0
            except (TypeError, ValueError):
                low_tt4 = False

        low_fti = False
        if not cls._is_missing(fti):
            try:
                low_fti = float(fti) <= 65.0
            except (TypeError, ValueError):
                low_fti = False

        if low_tt4 or low_fti:
            return "SUSPECT_SECONDARY_HYPOTHYROID"
        return None

    def _extract_features(self, record: AdaptedRecord | Mapping[str, Any]) -> dict[str, Any]:
        if isinstance(record, AdaptedRecord):
            return record.features
        return {
            attr: record[attr] if attr in record else record.get(attr.replace(" ", "_"))
            for attr in self.required_attributes
        }

    def predict(self, record: AdaptedRecord | Mapping[str, Any]) -> RulePrediction:
        """Dự đoán lớp phân loại C5.0 và xuất bằng chứng giải thích cho một bản ghi."""
        features = self._extract_features(record)
        missing_attrs = tuple(
            attr for attr in self.required_attributes if self._is_missing(features.get(attr))
        )
        clinical_alert = self.evaluate_clinical_alert(features)

        triggered = [rule for rule in self.rules if self.match_rule(features, rule)]
        if not triggered:
            return RulePrediction(
                predicted_class=self.default_class,
                is_default=True,
                triggered_rule_ids=(),
                triggered_rules=(),
                class_scores={},
                max_rule_confidence={},
                has_conflict=False,
                tie_broken=False,
                missing_attributes=missing_attrs,
                evidence_status="DEFAULT_FALLBACK",
                clinical_alert=clinical_alert,
            )

        winner, class_scores, max_conf, has_conflict, tie_broken = self.aggregate_votes(triggered)
        triggered_summary = tuple(
            {
                "rule_id": int(r["rule_id"]),
                "target_class": str(r["target_class"]),
                "confidence": float(r["confidence"]),
            }
            for r in triggered
        )

        return RulePrediction(
            predicted_class=winner,
            is_default=False,
            triggered_rule_ids=tuple(int(r["rule_id"]) for r in triggered),
            triggered_rules=triggered_summary,
            class_scores=class_scores,
            max_rule_confidence=max_conf,
            has_conflict=has_conflict,
            tie_broken=tie_broken,
            missing_attributes=missing_attrs,
            evidence_status="RULE_TRIGGERED",
            clinical_alert=clinical_alert,
        )

    def predict_batch(self, records: Iterable[AdaptedRecord | Mapping[str, Any]]) -> list[RulePrediction]:
        """Dự đoán hàng loạt cho nhiều bản ghi, giữ nguyên thứ tự đầu vào."""
        return [self.predict(rec) for rec in records]
