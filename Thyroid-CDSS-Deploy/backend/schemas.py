"""Lược đồ dữ liệu (Schemas) cho tầng điều phối Backend."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from pydantic import BaseModel, Field


class PatientInputRequest(BaseModel):
    """Mô hình dữ liệu đầu vào cho một ca bệnh tuyến giáp."""

    # Chỉ số xét nghiệm huyết thanh
    TSH: Optional[float] = Field(None, description="Hormone kích thích tuyến giáp (mU/L)")
    TT4: Optional[float] = Field(None, description="Thyroxine toàn phần (nmol/L)")
    FTI: Optional[float] = Field(None, description="Chỉ số Thyroxine tự do (Free Thyroxine Index)")
    T3: Optional[float] = Field(None, description="Triiodothyronine toàn phần (nmol/L)")
    T4U: Optional[float] = Field(None, description="Hệ số hấp thu T4 (T4 Uptake)")

    # Nhân khẩu học
    age: Optional[int] = Field(None, ge=0, le=120, description="Tuổi bệnh nhân")
    sex: Optional[str] = Field("F", description="Giới tính ('M' hoặc 'F')")

    # Tiền sử & bệnh lý lâm sàng
    thyroid_surgery: bool = Field(False, description="Tiền sử phẫu thuật tuyến giáp")
    on_thyroxine: bool = Field(False, description="Đang điều trị bằng hormone Thyroxine")
    query_on_thyroxine: bool = Field(False, description="Nghi ngờ đang dùng Thyroxine")
    on_antithyroid_medication: bool = Field(False, description="Đang dùng thuốc kháng giáp")
    sick: bool = Field(False, description="Đang mắc bệnh cấp tính / nằm viện")
    pregnant: bool = Field(False, description="Đang mang thai")
    I131_treatment: bool = Field(False, description="Tiền sử điều trị phóng xạ I-131")
    query_hypothyroid: bool = Field(False, description="Lâm sàng nghi ngờ suy giáp")
    query_hyperthyroid: bool = Field(False, description="Lâm sàng nghi ngờ cường giáp")
    lithium: bool = Field(False, description="Đang dùng thuốc Lithium")
    goitre: bool = Field(False, description="Có bướu cổ")
    tumor: bool = Field(False, description="Khối u vùng cổ")
    hypopituitary: bool = Field(False, description="Tiền sử suy tuyến yên")
    psych: bool = Field(False, description="Bệnh lý tâm thần")

    # Tùy chọn thực thi
    explanation_mode: str = Field(
        "auto",
        description="Chế độ sinh diễn giải: 'auto', 'cloud', 'gemini', 'groq', 'template', 'mock'",
    )
    provider: Optional[str] = Field(None, description="Nhà cung cấp LLM ('gemini', 'groq', 'template', 'mock')")
    user_question: Optional[str] = Field(None, description="Câu hỏi bổ sung của bác sĩ")

    def to_features_dict(self) -> dict[str, Any]:
        """Chuyển đổi thành từ điển đặc trưng chuẩn hóa cho RuleEngine và DataAdapter."""
        return {
            "TSH": self.TSH,
            "TT4": self.TT4,
            "FTI": self.FTI,
            "T3": self.T3,
            "T4U": self.T4U,
            "age": self.age,
            "sex": self.sex,
            "thyroid surgery": "t" if self.thyroid_surgery else "f",
            "on thyroxine": "t" if self.on_thyroxine else "f",
            "query_on_thyroxine": "t" if self.query_on_thyroxine else "f",
            "on_antithyroid_medication": "t" if self.on_antithyroid_medication else "f",
            "sick": "t" if self.sick else "f",
            "pregnant": "t" if self.pregnant else "f",
            "thyroid_surgery": "t" if self.thyroid_surgery else "f",
            "on_thyroxine": "t" if self.on_thyroxine else "f",
            "I131_treatment": "t" if self.I131_treatment else "f",
            "query_hypothyroid": "t" if self.query_hypothyroid else "f",
            "query_hyperthyroid": "t" if self.query_hyperthyroid else "f",
            "lithium": "t" if self.lithium else "f",
            "goitre": "t" if self.goitre else "f",
            "tumor": "t" if self.tumor else "f",
            "hypopituitary": "t" if self.hypopituitary else "f",
            "psych": "t" if self.psych else "f",
        }


@dataclass(frozen=True)
class CDSSResponse:
    """Kết quả phản hồi tổng hợp từ hệ thống CDSS."""

    # Kết quả phân loại
    predicted_class: str
    class_display_name: str
    is_default: bool
    triggered_rule_ids: tuple[int, ...]
    class_scores: dict[str, float]
    has_conflict: bool
    clinical_alert: Optional[str]

    # Kết quả diễn giải & trích dẫn
    generation_mode: str
    explanation_markdown: str
    structured_sections: dict[str, str]
    citations: tuple[dict[str, Any], ...]
    is_valid_validation: bool
    validation_details: tuple[str, ...]

    # Kết quả đối chiếu Machine Learning, XAI (TreeSHAP) & Consistency
    ml_predicted_class: Optional[str] = None
    ml_probabilities: dict[str, float] = field(default_factory=dict)
    ml_model_name: Optional[str] = None
    ml_top_features: list[dict[str, Any]] = field(default_factory=list)
    ml_xai_method: Optional[str] = "TreeSHAP"
    ml_explained_class: Optional[str] = None
    ml_expected_value: Optional[float] = None
    ml_decision_value: Optional[float] = None
    ml_additivity_residual: Optional[float] = None
    ml_is_additive: bool = True
    ml_xai_status: str = "AVAILABLE"
    consistency_status: str = "ML_NOT_READY"
    is_agreement: Optional[bool] = None

    # Bằng chứng RAG & snapshot thông số đầu vào
    rag_evidences: tuple[dict[str, Any], ...] = ()
    features_snapshot: dict[str, Any] = field(default_factory=dict)

    # Tầng đánh giá an toàn lâm sàng (Clinical Safety Override)
    final_clinical_assessment: str = ""
    safety_override: bool = False
    out_of_scope_note: Optional[str] = None

    # Trạng thái hệ thống
    status: str = "SUCCESS"
    message: str = "Phân tích và suy luận thành công."
