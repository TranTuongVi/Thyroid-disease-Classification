"""ContextBuilder: Chuẩn bị ngữ cảnh cho Template và LLM từ Rule Engine, ML và RAG."""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional, Sequence

from llm.schemas import (
    CitationSource,
    ConsistencyInput,
    PromptContext,
)

# Regex trích xuất DOI và URL để xây dựng allowed_citations
_DOI_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)
_URL_PATTERN = re.compile(r"https?://[^\s<>\"'`)]+", re.IGNORECASE)


class ContextBuilder:
    """Xây dựng PromptContext chuẩn hóa kết hợp dữ liệu bệnh nhân, suy luận quy tắc và RAG."""

    def __init__(self, default_top_k: int = 4) -> None:
        self.default_top_k = default_top_k

    @staticmethod
    def _extract_patient_summary(patient_features: Mapping[str, Any]) -> dict[str, Any]:
        """Trích xuất và định dạng các thông tin xét nghiệm quan trọng của bệnh nhân."""
        key_labs = ["age", "sex", "TSH", "TT4", "T3", "T4U", "FTI"]
        summary: dict[str, Any] = {}
        for k in key_labs:
            if k in patient_features:
                val = patient_features[k]
                summary[k] = val

        # Lấy thêm các cờ triệu chứng lâm sàng quan trọng nếu có
        flags = [
            "on_thyroxine",
            "query_on_thyroxine",
            "on_antithyroid_medication",
            "sick",
            "pregnant",
            "thyroid_surgery",
            "I131_treatment",
            "query_hypothyroid",
            "query_hyperthyroid",
            "lithium",
            "goitre",
            "tumor",
            "hypopituitary",
            "psych",
        ]
        active_flags = []
        for f in flags:
            val = patient_features.get(f)
            if val in {1, "t", "true", "True", True}:
                active_flags.append(f)
        summary["active_symptoms_flags"] = active_flags
        return summary

    @staticmethod
    def _extract_rule_prediction_summary(rule_prediction: Any) -> dict[str, Any]:
        """Chuẩn hóa dữ liệu kết quả từ RulePrediction sang dict."""
        if hasattr(rule_prediction, "predicted_class"):
            return {
                "predicted_class": rule_prediction.predicted_class,
                "is_default": getattr(rule_prediction, "is_default", False),
                "triggered_rule_ids": list(getattr(rule_prediction, "triggered_rule_ids", ())),
                "class_scores": dict(getattr(rule_prediction, "class_scores", {})),
                "has_conflict": getattr(rule_prediction, "has_conflict", False),
                "missing_attributes": list(getattr(rule_prediction, "missing_attributes", ())),
                "clinical_alert": getattr(rule_prediction, "clinical_alert", None),
                "evidence_status": getattr(rule_prediction, "evidence_status", "RULE_TRIGGERED"),
            }
        if isinstance(rule_prediction, dict):
            return dict(rule_prediction)
        return {
            "predicted_class": str(rule_prediction),
            "is_default": False,
            "triggered_rule_ids": [],
            "class_scores": {},
            "has_conflict": False,
            "missing_attributes": [],
            "clinical_alert": None,
            "evidence_status": "RULE_TRIGGERED",
        }

    def _generate_rag_query(
        self,
        predicted_class: str,
        triggered_rule_ids: Sequence[int],
        clinical_alert: Optional[str],
        user_question: Optional[str],
    ) -> str:
        """Tự động xây dựng câu truy vấn RAG giàu ngữ cảnh."""
        query_parts = []

        if user_question and user_question.strip():
            query_parts.append(user_question.strip())

        if clinical_alert == "SUSPECT_SECONDARY_HYPOTHYROID":
            query_parts.append(
                "secondary central hypothyroidism normal or low TSH with low FT4 pituitary dysfunction"
            )

        if predicted_class == "primary":
            query_parts.append("primary overt hypothyroidism elevated TSH low FT4 diagnostic criteria")
        elif predicted_class == "compensated":
            query_parts.append("compensated subclinical hypothyroidism elevated TSH normal FT4")
        elif predicted_class == "negative":
            query_parts.append("negative euthyroid normal thyroid reference ranges TSH FT4")

        if triggered_rule_ids:
            rule_str = " ".join(f"rule_{rid}" for rid in triggered_rule_ids)
            query_parts.append(f"C5 decision rules {rule_str}")

        return " | ".join(query_parts) if query_parts else "thyroid function test interpretation guideline"

    def build_context(
        self,
        patient_features: Mapping[str, Any],
        rule_prediction: Any,
        knowledge_base: Optional[Any] = None,
        consistency_result: Optional[ConsistencyInput] = None,
        user_question: Optional[str] = None,
        top_k: Optional[int] = None,
    ) -> PromptContext:
        """Kết hợp toàn bộ nguồn thông tin thành PromptContext thống nhất."""
        patient_summary = self._extract_patient_summary(patient_features)
        pred_summary = self._extract_rule_prediction_summary(rule_prediction)

        predicted_class = pred_summary.get("predicted_class", "negative")
        triggered_rule_ids = pred_summary.get("triggered_rule_ids", [])
        clinical_alert = pred_summary.get("clinical_alert")

        evidence_items: list[dict[str, Any]] = []
        allowed_citations: set[str] = set()

        if knowledge_base is not None and hasattr(knowledge_base, "retrieve_evidence"):
            query = self._generate_rag_query(
                predicted_class=predicted_class,
                triggered_rule_ids=triggered_rule_ids,
                clinical_alert=clinical_alert,
                user_question=user_question,
            )
            k = top_k or self.default_top_k
            try:
                # Truy xuất bằng hybrid search, lọc bỏ chunk chỉ là mục References thuần túy
                chunks = knowledge_base.retrieve_evidence(
                    query=query,
                    rule_ids=triggered_rule_ids if triggered_rule_ids else None,
                    predicted_class=predicted_class,
                    top_k=k,
                    include_references=False,
                    search_mode="hybrid",
                    auto_route=True,
                )
                for chunk in chunks:
                    meta = getattr(chunk, "metadata", {}) or {}
                    content = getattr(chunk, "content", "")
                    citations = getattr(chunk, "citations", []) or []

                    item = {
                        "chunk_id": getattr(chunk, "chunk_id", ""),
                        "content": content,
                        "score": getattr(chunk, "score", 0.0),
                        "source_file": meta.get("source_file", ""),
                        "section": meta.get("section", ""),
                        "citations": citations,
                    }
                    evidence_items.append(item)

                    # Thu thập DOI / URL hợp lệ từ citations và content
                    for cit in citations:
                        cit_clean = cit.rstrip("`.,;)\"")
                        allowed_citations.add(cit_clean)
                        for d in _DOI_PATTERN.findall(cit):
                            allowed_citations.add(d.rstrip("`.,;)\""))
                        for u in _URL_PATTERN.findall(cit):
                            allowed_citations.add(u.rstrip("`.,;)\""))

                    for d in _DOI_PATTERN.findall(content):
                        allowed_citations.add(d.rstrip("`.,;)\""))
                    for u in _URL_PATTERN.findall(content):
                        allowed_citations.add(u.rstrip("`.,;)\""))
            except Exception as e:
                # Ghi nhận lỗi mềm, không làm sập ứng dụng
                evidence_items.append({
                    "chunk_id": "rag_unavailable",
                    "content": f"Kho tri thức tạm thời không truy xuất được: {e}",
                    "score": 0.0,
                    "source_file": "",
                    "section": "",
                    "citations": [],
                })

        consistency = consistency_result or ConsistencyInput()

        return PromptContext(
            patient_summary=patient_summary,
            rule_prediction=pred_summary,
            consistency=consistency,
            evidence_items=tuple(evidence_items),
            allowed_citations=tuple(sorted(allowed_citations)),
            user_question=user_question,
        )
