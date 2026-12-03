"""Bộ giải thích cục bộ và toàn cục dựa trên TreeSHAP cho mô hình TH2 HistGradientBoosting."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Mapping, Optional

import joblib
import numpy as np
import pandas as pd
import shap

from machine_learning.config import (
    ARTIFACTS_DIR,
    CLASSES,
    SHORT_CLASS_MAP,
    FeatureSetType,
)
from machine_learning.preprocessing import StatelessCleaner
from xai.schemas import FeatureAttribution, GlobalExplanation, LocalExplanation


class ThyroidTreeExplainer:
    """Wrapper chính thức cho TreeSHAP tích hợp với pipeline Machine Learning của Thyroid-CDSS."""

    def __init__(
        self,
        artifact_path: Optional[Path | str] = None,
        feature_set: FeatureSetType = "TH2",
    ) -> None:
        self.feature_set: FeatureSetType = feature_set
        if artifact_path is None:
            self.artifact_path = ARTIFACTS_DIR / f"{feature_set.lower()}_hist_gradient_boosting.joblib"
        else:
            self.artifact_path = Path(artifact_path)

        if not self.artifact_path.exists():
            raise FileNotFoundError(f"Không tìm thấy artifact mô hình tại {self.artifact_path}")

        # Tải pipeline đã huấn luyện sẵn (không huấn luyện lại, không refit)
        self.pipeline = joblib.load(self.artifact_path)
        self.preprocessor = self.pipeline.named_steps["preprocessor"]
        self.classifier = self.pipeline.named_steps["classifier"]
        self.feature_names: list[str] = list(self.preprocessor.feature_names_out)

        # Khởi tạo shap.TreeExplainer với cấu hình tree_path_dependent
        # HistGradientBoostingClassifier đa lớp của scikit-learn
        self.explainer = shap.TreeExplainer(
            self.classifier,
            feature_perturbation="tree_path_dependent",
            model_output="raw",
        )

        # Lưu expected values cho 3 lớp: [negative (0), compensated (1), primary (2)]
        self.expected_values: np.ndarray = np.array(self.explainer.expected_value, dtype=np.float64)
        self.class_indices: dict[str, int] = {
            SHORT_CLASS_MAP[CLASSES[i]]: i for i in range(len(CLASSES))
        }

    def explain_patient(
        self,
        patient_data: Mapping[str, Any],
        target_class: Optional[str] = None,
        top_n: int = 5,
    ) -> LocalExplanation:
        """Tính toán giá trị TreeSHAP cục bộ chính xác cho một ca bệnh."""
        t0 = time.perf_counter()

        # 1. Làm sạch và chuẩn hóa dữ liệu đầu vào bằng StatelessCleaner
        df_row = StatelessCleaner.clean_patient_dict(patient_data, feature_set=self.feature_set)
        raw_row_dict = df_row.iloc[0].to_dict()

        # 2. Chuyển đổi qua Preprocessor (KNN Imputer -> Skew Transform -> StandardScaler -> OneHot)
        X_trans_df = self.preprocessor.transform(df_row)
        transformed_row = X_trans_df.iloc[0].values

        # 3. Tính toán raw decision function và xác suất Softmax
        raw_decision = self.classifier.decision_function(X_trans_df)[0]  # shape (3,)
        probs_arr = self.classifier.predict_proba(X_trans_df)[0]       # shape (3,)

        # 4. Tính toán SHAP values thực tế qua TreeSHAP C++ kernel
        shap_out = self.explainer(X_trans_df)
        # shap_out.values shape: (1, n_features, 3_classes)
        shap_values_3d = np.array(shap_out.values[0], dtype=np.float64)  # (21, 3)

        # Xác định lớp cần giải thích (mặc định là lớp có xác suất cao nhất)
        pred_idx = int(np.argmax(probs_arr))
        full_class = CLASSES[pred_idx]
        short_pred_class = SHORT_CLASS_MAP[full_class]

        active_class = target_class if target_class is not None else short_pred_class
        active_idx = self.class_indices.get(active_class, pred_idx)
        active_full_class = CLASSES[active_idx]

        # 5. Kiểm tra tính cộng tính toán học: Margin = Expected_Value + Sum(SHAP)
        exp_val = float(self.expected_values[active_idx])
        dec_val = float(raw_decision[active_idx])
        active_shap_1d = shap_values_3d[:, active_idx]
        sum_shap = float(np.sum(active_shap_1d))
        residual = abs((exp_val + sum_shap) - dec_val)
        is_additive = bool(residual < 1e-5)

        # 6. Đóng gói thuộc tính cho tất cả các lớp
        class_attributions: dict[str, list[FeatureAttribution]] = {}
        for c_name, c_idx in self.class_indices.items():
            c_shap = shap_values_3d[:, c_idx]
            total_abs = float(np.sum(np.abs(c_shap)))
            safe_denom = total_abs if total_abs > 1e-12 else 1.0

            attr_list = []
            for f_idx, f_name in enumerate(self.feature_names):
                val_s = float(c_shap[f_idx])
                attr_list.append(
                    FeatureAttribution(
                        feature=f_name,
                        signed_shap=round(val_s, 6),
                        abs_shap=round(abs(val_s), 6),
                        normalized_pct=round((abs(val_s) / safe_denom) * 100.0, 2),
                        raw_value=raw_row_dict.get(f_name),
                        transformed_value=round(float(transformed_row[f_idx]), 6),
                    )
                )
            class_attributions[c_name] = attr_list

        # 7. Xếp hạng Top-N đặc trưng của lớp đang giải thích theo |SHAP| giảm dần
        active_all_features = class_attributions[active_class]
        ranked_top = sorted(active_all_features, key=lambda a: a.abs_shap, reverse=True)[:top_n]

        comp_ms = (time.perf_counter() - t0) * 1000.0

        return LocalExplanation(
            explained_class=active_class,
            explained_class_full=active_full_class,
            predicted_probability=round(float(probs_arr[active_idx]), 6),
            expected_value=round(exp_val, 6),
            decision_value=round(dec_val, 6),
            sum_shap=round(sum_shap, 6),
            additivity_residual=float(f"{residual:.6e}"),
            is_additive=is_additive,
            top_features=ranked_top,
            all_features=active_all_features,
            class_attributions=class_attributions,
            output_scale="raw_log_odds",
            computation_time_ms=round(comp_ms, 4),
            status="AVAILABLE",
        )

    def explain_dataset(
        self,
        X_raw: pd.DataFrame,
        batch_size: int = 500,
    ) -> tuple[pd.DataFrame, np.ndarray, GlobalExplanation]:
        """Tính toán ma trận SHAP toàn cục trên tập dữ liệu để đánh giá Global Explainability."""
        # 1. Transform qua preprocessor
        X_trans_df = self.preprocessor.transform(X_raw)
        n_samples = len(X_trans_df)

        all_shap_list = []
        for start in range(0, n_samples, batch_size):
            end = min(start + batch_size, n_samples)
            batch = X_trans_df.iloc[start:end]
            out = self.explainer(batch)
            all_shap_list.append(np.array(out.values, dtype=np.float64))

        # Ma trận SHAP tổng: (N, n_features, 3)
        shap_matrix_3d = np.concatenate(all_shap_list, axis=0)

        # 2. Tính toán Mean Absolute SHAP per feature cho từng lớp
        mean_abs_by_class: dict[str, dict[str, float]] = {}
        for c_name, c_idx in self.class_indices.items():
            mean_abs_vector = np.mean(np.abs(shap_matrix_3d[:, :, c_idx]), axis=0)
            mean_abs_by_class[c_name] = {
                f_name: round(float(mean_abs_vector[f_idx]), 6)
                for f_idx, f_name in enumerate(self.feature_names)
            }

        # 3. Overall Global Importance: Trung bình trên 3 lớp
        overall_imp: dict[str, float] = {}
        for f_name in self.feature_names:
            class_means = [mean_abs_by_class[c][f_name] for c in self.class_indices]
            overall_imp[f_name] = round(float(np.mean(class_means)), 6)

        # 4. Normalized Relative Percentages
        total_imp = sum(overall_imp.values())
        safe_denom = total_imp if total_imp > 0 else 1.0
        rel_pct = {
            f_name: round((val / safe_denom) * 100.0, 2)
            for f_name, val in overall_imp.items()
        }

        # Sắp xếp giảm dần theo tầm quan trọng
        overall_imp = dict(sorted(overall_imp.items(), key=lambda x: x[1], reverse=True))
        rel_pct = dict(sorted(rel_pct.items(), key=lambda x: x[1], reverse=True))

        global_exp = GlobalExplanation(
            mean_abs_shap_by_class=mean_abs_by_class,
            overall_importance=overall_imp,
            relative_percentages=rel_pct,
            sample_count=n_samples,
            aggregation_method="mean_over_classes(mean(|SHAP|))",
        )

        return X_trans_df, shap_matrix_3d, global_exp
