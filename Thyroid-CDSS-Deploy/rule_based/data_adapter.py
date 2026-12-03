"""Data Adapter cho module Rule-Based C5.0 của hệ thống Thyroid-CDSS.

Chuyển đổi bản ghi Allhypo thô (file `.data`/`.test`, `dict`, hoặc `pandas.DataFrame`)
sang định dạng chuẩn hóa phục vụ `RuleEngine`, hỗ trợ cả hai chế độ FTI:
- `calculated`: FTI = TT4 / T4U (có tùy chọn fallback về FTI ghi sẵn nếu thiếu TT4/T4U).
- `recorded`: sử dụng trực tiếp giá trị FTI ghi sẵn trong dữ liệu.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Optional

try:
    import pandas as pd
except ImportError:
    pd = None

FTIMode = Literal["calculated", "recorded"]
FTISource = Literal["calculated", "recorded_fallback", "recorded", "missing"]

_DEFAULT_MAPPING_PATH = Path(__file__).resolve().parent / "feature_mapping.json"


@dataclass(frozen=True)
class AdaptedRecord:
    """Bản ghi đã chuẩn hóa theo lược đồ 6 thuộc tính của 9 quy tắc C5.0."""

    record_id: Optional[str]
    features: dict[str, Any]
    c5_target: Optional[str]
    diagnosis_raw: Optional[str]
    fti_mode: FTIMode
    fti_source: FTISource
    missing_required_attrs: tuple[str, ...]


class DataAdapter:
    """Bộ chuyển đổi dữ liệu đầu vào cho `RuleEngine` không làm biến đổi dữ liệu gốc."""

    def __init__(
        self,
        mapping_path: Path | str | None = None,
        fti_mode: FTIMode = "calculated",
        fallback_to_recorded_fti: bool = True,
    ) -> None:
        if fti_mode not in ("calculated", "recorded"):
            raise ValueError(f"fti_mode không hợp lệ: {fti_mode!r}. Chỉ chấp nhận 'calculated' hoặc 'recorded'.")

        self.fti_mode: FTIMode = fti_mode
        self.fallback_to_recorded_fti = bool(fallback_to_recorded_fti)

        resolved_path = Path(mapping_path) if mapping_path is not None else _DEFAULT_MAPPING_PATH
        with resolved_path.open("r", encoding="utf-8") as f:
            self.mapping: dict[str, Any] = json.load(f)

        self.allhypo_columns: list[str] = self.mapping["allhypo_columns"]
        self.required_attributes: list[str] = self.mapping["required_attributes"]
        self.categorical_attributes: set[str] = set(self.mapping["categorical_attributes"])
        self.continuous_attributes: set[str] = set(self.mapping["continuous_attributes"])
        self.boolean_map: dict[str, str] = self.mapping["boolean_map"]
        self.missing_tokens: set[str] = {tok.lower() for tok in self.mapping["missing_tokens"]}
        self.label_map: dict[str, str] = self.mapping["label_map"]

        # Cho phép tra cứu cả tên chuẩn C5.0 lẫn tên cột Allhypo (snake_case)
        self._canonical_to_aliases: dict[str, list[str]] = {}
        for alias, canonical in self.mapping["attribute_aliases"].items():
            self._canonical_to_aliases.setdefault(canonical, []).append(alias)

    def _is_missing(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, float):
            return math.isnan(value) or math.isinf(value)
        if isinstance(value, str):
            return value.strip().lower() in self.missing_tokens
        if pd is not None:
            try:
                return bool(pd.isna(value))
            except (TypeError, ValueError):
                return False
        return False

    def _parse_boolean(self, value: Any) -> Optional[str]:
        if self._is_missing(value):
            return None
        if isinstance(value, bool):
            return "t" if value else "f"
        key = str(value).strip().lower()
        return self.boolean_map.get(key)

    def _parse_float(self, value: Any) -> Optional[float]:
        if self._is_missing(value):
            return None
        try:
            num = float(value)
        except (TypeError, ValueError):
            return None
        if math.isnan(num) or math.isinf(num):
            return None
        return num

    def _extract_raw_value(self, raw_record: Mapping[str, Any], canonical_name: str) -> Any:
        if canonical_name in raw_record:
            return raw_record[canonical_name]
        for alias in self._canonical_to_aliases.get(canonical_name, []):
            if alias in raw_record:
                return raw_record[alias]
        return None

    @staticmethod
    def parse_diagnosis_and_id(raw_diag: Any) -> tuple[Optional[str], Optional[str]]:
        """Tách chuỗi `<class>.|<id>` thành `(diagnosis_raw, patient_id)`."""
        if raw_diag is None:
            return None, None
        text = str(raw_diag).strip()
        if not text:
            return None, None
        if ".|" in text:
            diag, pid = text.split(".|", 1)
            return diag.strip(), pid.strip() or None
        return text.rstrip(".").strip(), None

    def _resolve_fti(
        self, tt4: Optional[float], t4u: Optional[float], recorded_fti: Optional[float]
    ) -> tuple[Optional[float], FTISource]:
        if self.fti_mode == "calculated":
            if tt4 is not None and t4u is not None and t4u > 0.0:
                return tt4 / t4u, "calculated"
            if self.fallback_to_recorded_fti and recorded_fti is not None:
                return recorded_fti, "recorded_fallback"
            return None, "missing"

        if recorded_fti is not None:
            return recorded_fti, "recorded"
        return None, "missing"

    def adapt_record(self, raw_record: Mapping[str, Any]) -> AdaptedRecord:
        """Chuẩn hóa một bản ghi thô sang `AdaptedRecord`."""
        thyroid_surgery = self._parse_boolean(self._extract_raw_value(raw_record, "thyroid surgery"))
        on_thyroxine = self._parse_boolean(self._extract_raw_value(raw_record, "on thyroxine"))

        tsh = self._parse_float(self._extract_raw_value(raw_record, "TSH"))
        tt4 = self._parse_float(self._extract_raw_value(raw_record, "TT4"))
        t3 = self._parse_float(self._extract_raw_value(raw_record, "T3"))
        t4u = self._parse_float(self._extract_raw_value(raw_record, "T4U"))
        recorded_fti = self._parse_float(self._extract_raw_value(raw_record, "FTI"))

        fti_value, fti_source = self._resolve_fti(tt4=tt4, t4u=t4u, recorded_fti=recorded_fti)

        features: dict[str, Any] = {
            "thyroid surgery": thyroid_surgery,
            "on thyroxine": on_thyroxine,
            "TSH": tsh,
            "TT4": tt4,
            "T3": t3,
            "FTI": fti_value,
        }

        missing_attrs = tuple(attr for attr in self.required_attributes if features.get(attr) is None)

        # Trích xuất nhãn và patient_id nếu có
        record_id = raw_record.get("patient_id") or raw_record.get("record_id")
        if record_id is not None:
            record_id = str(record_id).strip() or None

        diagnosis_raw: Optional[str] = None
        if "diagnosis_raw" in raw_record and not self._is_missing(raw_record["diagnosis_raw"]):
            parsed_diag, parsed_id = self.parse_diagnosis_and_id(raw_record["diagnosis_raw"])
            diagnosis_raw = parsed_diag
            if record_id is None:
                record_id = parsed_id
        elif "diagnosis" in raw_record and not self._is_missing(raw_record["diagnosis"]):
            parsed_diag, parsed_id = self.parse_diagnosis_and_id(raw_record["diagnosis"])
            diagnosis_raw = parsed_diag
            if record_id is None:
                record_id = parsed_id

        c5_target = self.label_map.get(diagnosis_raw) if diagnosis_raw is not None else None

        return AdaptedRecord(
            record_id=record_id,
            features=features,
            c5_target=c5_target,
            diagnosis_raw=diagnosis_raw,
            fti_mode=self.fti_mode,
            fti_source=fti_source,
            missing_required_attrs=missing_attrs,
        )

    def load_allhypo_file(self, filepath: Path | str) -> list[AdaptedRecord]:
        """Đọc và chuẩn hóa file Allhypo định dạng 30 cột (`.data` hoặc `.test`)."""
        path = Path(filepath)
        adapted_records: list[AdaptedRecord] = []
        expected_cols = len(self.allhypo_columns)

        with path.open("r", encoding="utf-8") as f:
            for line_idx, line in enumerate(f, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                parts = stripped.split(",")
                if len(parts) != expected_cols:
                    raise ValueError(
                        f"Dòng {line_idx} trong {path} có {len(parts)} trường thay vì {expected_cols}."
                    )
                raw_dict = dict(zip(self.allhypo_columns, parts))
                adapted_records.append(self.adapt_record(raw_dict))

        return adapted_records

    def adapt_dataframe(self, df: Any) -> list[AdaptedRecord]:
        """Chuyển đổi toàn bộ `pandas.DataFrame` sang danh sách `AdaptedRecord`."""
        if pd is None:
            raise ImportError("Cần cài đặt thư viện pandas để sử dụng phương thức adapt_dataframe.")
        return [self.adapt_record(row) for row in df.to_dict(orient="records")]
