"""Giao diện suy luận Machine Learning (`ThyroidMLPredictor`) cho Backend & XAI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional

import joblib

from machine_learning.config import (
    ARTIFACTS_DIR,
    CLASSES,
    NUM_COLS,
    SHORT_CLASS_MAP,
    FeatureSetType,
    ModelNameType,
)
from machine_learning.preprocessing import StatelessCleaner


@dataclass(frozen=True)
class MLPrediction:
    """Kết quả dự đoán có cấu trúc từ mô hình Machine Learning kèm XAI (TreeSHAP)."""

    predicted_class: str
    predicted_class_full: str
    probabilities: dict[str, float]
    top_features: list[dict[str, Any]]
    model_name: str
    feature_set: str
    xai_method: str = "TreeSHAP"
    explained_class: Optional[str] = None
    expected_value: Optional[float] = None
    decision_value: Optional[float] = None
    additivity_residual: Optional[float] = None
    is_additive: bool = True
    xai_status: str = "AVAILABLE"  # "AVAILABLE", "UNAVAILABLE"


class ThyroidMLPredictor:
    """Bộ suy luận tải pipeline `.joblib` đã huấn luyện để dự đoán ca bệnh đơn lẻ."""

    def __init__(
        self,
        feature_set: FeatureSetType = "TH2",
        model_name: ModelNameType = "hist_gradient_boosting",
        artifacts_dir: Path | str | None = None,
    ) -> None:
        if feature_set not in ("TH1", "TH2"):
            raise ValueError(f"feature_set không hợp lệ: {feature_set!r}.")
        if model_name not in ("hist_gradient_boosting", "random_forest"):
            raise ValueError(f"model_name không hợp lệ: {model_name!r}.")

        self.feature_set: FeatureSetType = feature_set
        self.model_name: ModelNameType = model_name
        base_dir = Path(artifacts_dir) if artifacts_dir is not None else ARTIFACTS_DIR
        self.artifact_path = base_dir / f"{feature_set.lower()}_{model_name}.joblib"

        if not self.artifact_path.exists():
            raise FileNotFoundError(
                f"Không tìm thấy artifact mô hình tại {self.artifact_path}. "
                "Hãy chạy `python -m machine_learning.train` trước."
            )
        self.pipeline = joblib.load(self.artifact_path)

        # Khởi tạo TreeExplainer nếu là mô hình HistGradientBoosting
        self._tree_explainer = None
        if self.model_name == "hist_gradient_boosting":
            try:
                from xai.explainer import ThyroidTreeExplainer
                self._tree_explainer = ThyroidTreeExplainer(
                    artifact_path=self.artifact_path,
                    feature_set=self.feature_set,
                )
            except Exception as e:
                self._tree_explainer = None

    def _extract_rf_top_features(
        self,
        raw_df_row: Mapping[str, Any],
        top_n: int = 5,
    ) -> list[dict[str, Any]]:
        preprocessor = self.pipeline.named_steps["preprocessor"]
        classifier = self.pipeline.named_steps["classifier"]
        feature_names = preprocessor.feature_names_out

        if hasattr(classifier, "feature_importances_"):
            importances = classifier.feature_importances_
            ranked = sorted(
                zip(feature_names, importances),
                key=lambda x: float(x[1]),
                reverse=True,
            )[:top_n]
            return [
                {
                    "feature": name,
                    "importance": round(float(imp), 6),
                    "signed_shap": None,
                    "abs_shap": round(float(imp), 6),
                    "normalized_pct": round(float(imp) * 100.0, 2),
                    "raw_value": None
                    if raw_df_row.get(name) is None or (isinstance(raw_df_row.get(name), float) and raw_df_row.get(name) != raw_df_row.get(name))
                    else raw_df_row.get(name),
                    "attribution_type": "global_random_forest_mdi",
                }
                for name, imp in ranked
            ]
        return []

    def predict(self, patient_data: Mapping[str, Any]) -> MLPrediction:
        """Dự đoán lớp suy giáp, xác suất từng lớp và đặc trưng nổi bật (TreeSHAP) cho 1 ca bệnh."""
        df_row = StatelessCleaner.clean_patient_dict(patient_data, feature_set=self.feature_set)
        pred_idx = int(self.pipeline.predict(df_row)[0])
        probs_arr = self.pipeline.predict_proba(df_row)[0]

        full_class = CLASSES[pred_idx]
        short_class = SHORT_CLASS_MAP[full_class]
        probabilities = {
            SHORT_CLASS_MAP[CLASSES[i]]: round(float(probs_arr[i]), 6)
            for i in range(len(CLASSES))
        }

        # Tính toán đặc trưng giải thích bằng TreeSHAP thực tế (nếu khả dụng)
        if self._tree_explainer is not None:
            try:
                loc_exp = self._tree_explainer.explain_patient(patient_data, target_class=short_class, top_n=5)
                top_features = [
                    {
                        "feature": f.feature,
                        "signed_shap": f.signed_shap,
                        "abs_shap": f.abs_shap,
                        "normalized_pct": f.normalized_pct,
                        "raw_value": f.raw_value,
                        "importance": f.signed_shap,  # Giá trị SHAP có dấu thực tế cho backward-compat
                        "attribution_type": "local_treeshap",
                    }
                    for f in loc_exp.top_features
                ]
                return MLPrediction(
                    predicted_class=short_class,
                    predicted_class_full=full_class,
                    probabilities=probabilities,
                    top_features=top_features,
                    model_name=self.model_name,
                    feature_set=self.feature_set,
                    xai_method="TreeSHAP",
                    explained_class=loc_exp.explained_class,
                    expected_value=loc_exp.expected_value,
                    decision_value=loc_exp.decision_value,
                    additivity_residual=loc_exp.additivity_residual,
                    is_additive=loc_exp.is_additive,
                    xai_status="AVAILABLE",
                )
            except Exception as e:
                # Nếu tính SHAP thất bại, trả về status UNAVAILABLE, không bịa đặt giá trị
                return MLPrediction(
                    predicted_class=short_class,
                    predicted_class_full=full_class,
                    probabilities=probabilities,
                    top_features=[],
                    model_name=self.model_name,
                    feature_set=self.feature_set,
                    xai_method="TreeSHAP_ERROR",
                    xai_status="UNAVAILABLE",
                )

        # Fallback cho mô hình Random Forest (Global MDI Feature Importance)
        raw_row_dict = df_row.iloc[0].to_dict()
        top_features = self._extract_rf_top_features(raw_row_dict, top_n=5)

        return MLPrediction(
            predicted_class=short_class,
            predicted_class_full=full_class,
            probabilities=probabilities,
            top_features=top_features,
            model_name=self.model_name,
            feature_set=self.feature_set,
            xai_method="Global_MDI_RandomForest",
            xai_status="AVAILABLE",
        )
