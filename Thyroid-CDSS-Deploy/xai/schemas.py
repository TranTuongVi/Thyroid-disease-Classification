"""Cấu trúc dữ liệu có kiểu rõ ràng cho module Explainable AI (XAI)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class FeatureAttribution:
    """Đóng góp cục bộ của một đặc trưng đơn lẻ từ TreeSHAP."""

    feature: str
    signed_shap: float
    abs_shap: float
    normalized_pct: float
    raw_value: Optional[float | str] = None
    transformed_value: Optional[float] = None


@dataclass(frozen=True)
class LocalExplanation:
    """Kết quả giải thích cục bộ đầy đủ cho một ca bệnh theo TreeSHAP."""

    explained_class: str
    explained_class_full: str
    predicted_probability: float
    expected_value: float
    decision_value: float
    sum_shap: float
    additivity_residual: float
    is_additive: bool
    top_features: list[FeatureAttribution]
    all_features: list[FeatureAttribution]
    class_attributions: dict[str, list[FeatureAttribution]]
    output_scale: str = "raw_log_odds"
    computation_time_ms: float = 0.0
    status: str = "AVAILABLE"  # "AVAILABLE", "UNAVAILABLE", "FALLBACK"


@dataclass(frozen=True)
class GlobalExplanation:
    """Kết quả giải thích toàn cục tổng hợp trên tập dữ liệu đánh giá."""

    mean_abs_shap_by_class: dict[str, dict[str, float]]
    overall_importance: dict[str, float]
    relative_percentages: dict[str, float]
    sample_count: int
    aggregation_method: str = "mean_over_classes(mean(|SHAP|))"
