"""Định nghĩa cấu trúc dữ liệu (schemas) cho module LLM."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence


@dataclass(frozen=True)
class ConsistencyInput:
    """Cấu trúc dữ liệu đại diện cho kết quả đối chiếu giữa ML và Rule Engine kèm thông tin TreeSHAP."""

    ml_predicted_class: Optional[str] = None
    ml_confidence: Optional[float] = None
    is_agreement: Optional[bool] = None
    shap_top_features: tuple[tuple[str, float], ...] = field(default_factory=tuple)  # (tên_đặc_trưng, signed_shap_log_odds)
    status: str = "ML_NOT_READY"  # "ML_READY", "ML_NOT_READY", "AGREEMENT", "DISAGREEMENT"
    xai_method: str = "TreeSHAP"
    expected_value: Optional[float] = None


@dataclass(frozen=True)
class CitationSource:
    """Thông tin trích dẫn bài báo / tài liệu y khoa."""

    source_title: str
    citation_text: str
    doi_or_url: Optional[str] = None
    section: Optional[str] = None


@dataclass(frozen=True)
class PromptContext:
    """Ngữ cảnh đầy đủ để đưa vào Template hoặc Prompt LLM."""

    patient_summary: Mapping[str, Any]
    rule_prediction: Mapping[str, Any]
    consistency: ConsistencyInput
    evidence_items: tuple[Mapping[str, Any], ...]
    allowed_citations: tuple[str, ...]
    user_question: Optional[str] = None


@dataclass(frozen=True)
class ValidationReport:
    """Báo cáo hậu kiểm tính xác thực và an toàn y tế từ ResponseValidator."""

    is_valid: bool
    label_consistent: bool
    hallucinated_citations: tuple[str, ...]
    invalid_lab_values: tuple[str, ...]
    missing_safety_warnings: tuple[str, ...]
    details: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ExplanationResult:
    """Kết quả giải thích hoàn chỉnh trả về cho người dùng hoặc API backend."""

    predicted_class: str
    generation_mode: str  # "template", "ollama", "template_fallback"
    explanation_markdown: str
    structured_sections: dict[str, str]
    citations: tuple[CitationSource, ...]
    validation_report: ValidationReport
    clinical_alert: Optional[str] = None
    is_disclaimer_included: bool = True
