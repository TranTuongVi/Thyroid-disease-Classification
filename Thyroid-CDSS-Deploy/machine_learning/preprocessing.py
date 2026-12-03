"""Pipeline tiền xử lý dữ liệu cho module Machine Learning (0% Data Leakage).

Tuân thủ chính xác quy trình từ notebook TH1 và TH2:
1. `StatelessCleaner`: chuẩn hóa `'?' -> NaN`, loại `secondary hypothyroid`, lọc tuổi `[0, 110]`,
   loại `TBG`/`TBG_measured`/`FTI_measured`, mã hóa `t/f -> 1.0/0.0`, `sex F/M -> 0.0/1.0`,
   và loại trùng lặp nội bộ trên tập train.
2. `KNNImputerWrapper`: điền khuyết các biến số bằng KNN (`k=5, weights="distance"`) trong
   không gian `ln(TSH) + z-score`, khôi phục về thang đo gốc (giữ nguyên giá trị đã quan sát),
   và điền khuyết biến nhị phân bằng `mode` học từ tập huấn luyện.
3. `SkewTransform`: biến đổi `ln(TSH.clip(lower=1e-3))`.
4. `ThyroidPreprocessor`: kết hợp `KNNImputerWrapper` + `SkewTransform` + `StandardScaler`,
   chỉ `fit()` trên tập/fold huấn luyện tương ứng.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Optional

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import KNNImputer
from sklearn.preprocessing import StandardScaler

from machine_learning.config import (
    AGE_MAX,
    AGE_MIN,
    ALLHYPO_COLUMNS,
    CLASSES,
    KNN_K,
    KNN_WEIGHTS,
    MEASURED_COLS,
    NUM_COLS,
    NUMERIC_RAW_COLS,
    SECONDARY_CLASS,
    TH1_BIN_COLS,
    TH2_BIN_COLS,
    TSH_CLIP_MIN,
    FeatureSetType,
)


def read_allhypo_raw(filepath: Path | str, split_name: str) -> pd.DataFrame:
    """Đọc file Allhypo định dạng gốc 30 trường (`<29 features>,<class>.|<id>`)."""
    path = Path(filepath)
    rows: list[list[Any]] = []
    expected_features = len(ALLHYPO_COLUMNS)

    with path.open("r", encoding="utf-8", errors="ignore") as fh:
        for ln, line in enumerate(fh, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            left, _, rid = stripped.partition("|")
            fields = [x.strip() for x in left.rstrip(".").split(",")]
            label = fields[-1].rstrip(".")
            feats = fields[:-1]
            if len(feats) != expected_features:
                raise ValueError(
                    f"{path} dòng {ln}: kỳ vọng {expected_features} thuộc tính, nhận được {len(feats)}."
                )
            rows.append(feats + [label, rid.strip() or np.nan, split_name])

    return pd.DataFrame(rows, columns=list(ALLHYPO_COLUMNS) + ["class", "record_id", "split"])


class StatelessCleaner:
    """Bộ làm sạch không học tham số từ dữ liệu (0% Data Leakage)."""

    @staticmethod
    def _encode_binary_value(val: Any) -> float:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return np.nan
        if isinstance(val, bool):
            return 1.0 if val else 0.0
        if isinstance(val, (int, float)):
            return float(val)
        text = str(val).strip().lower()
        if text in ("?", "", "na", "nan", "none", "null"):
            return np.nan
        if text in ("t", "y", "true", "1", "1.0"):
            return 1.0
        if text in ("f", "n", "false", "0", "0.0"):
            return 0.0
        raise ValueError(f"Giá trị nhị phân không hợp lệ: {val!r}")

    @staticmethod
    def _encode_sex_value(val: Any) -> float:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return np.nan
        if isinstance(val, (int, float)):
            return float(val)
        text = str(val).strip().upper()
        if text in ("?", "", "NA", "NAN", "NONE", "NULL"):
            return np.nan
        if text == "F":
            return 0.0
        if text == "M":
            return 1.0
        raise ValueError(f"Giá trị sex không hợp lệ: {val!r}")

    @classmethod
    def clean_datasets(
        cls,
        raw_train: pd.DataFrame,
        raw_test: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
        """Làm sạch đồng bộ tập train và test theo đúng quy trình TH1/TH2."""
        df = pd.concat([raw_train, raw_test], ignore_index=True)
        prep_log: dict[str, Any] = {
            "rows_raw": {"train": len(raw_train), "test": len(raw_test)}
        }

        df = df.where(df != "?", np.nan)
        for col in NUMERIC_RAW_COLS:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        sec_mask = df["class"] == SECONDARY_CLASS
        prep_log["secondary_removed"] = df.loc[sec_mask, "split"].value_counts().to_dict()
        df = df.loc[~sec_mask].reset_index(drop=True)

        bad_age = df["age"].notna() & ~df["age"].between(AGE_MIN, AGE_MAX)
        prep_log["age_set_to_nan"] = {
            "count": int(bad_age.sum()),
            "values": [float(v) for v in df.loc[bad_age, "age"].tolist()],
        }
        df.loc[bad_age, "age"] = np.nan

        drop_cols = ["TBG", "TBG_measured", "FTI_measured"]
        df = df.drop(columns=[c for c in drop_cols if c in df.columns])
        prep_log["dropped_columns"] = drop_cols

        features = [c for c in ALLHYPO_COLUMNS if c in df.columns]
        flag_cols = [c for c in features if c not in list(NUM_COLS) + ["sex", "referral_source"]]

        for col in flag_cols:
            df[col] = df[col].map({"t": 1.0, "f": 0.0})
        df["sex"] = df["sex"].map({"F": 0.0, "M": 1.0})
        df["y"] = df["class"].map({c: i for i, c in enumerate(CLASSES)}).astype(int)

        # Khử trùng lặp nội bộ trên tập train (giữ nguyên tập test chính thức)
        hash_cols = features + ["class"]
        df["_row_hash"] = pd.util.hash_pandas_object(df[hash_cols], index=False).astype("uint64")
        tr_mask = df["split"] == "train"
        dup_in_train = df.loc[tr_mask].duplicated("_row_hash", keep="first")
        drop_idx = df.loc[tr_mask].index[dup_in_train].tolist()
        prep_log["train_duplicates_removed"] = len(drop_idx)

        df = df.drop(index=drop_idx).drop(columns=["_row_hash"]).reset_index(drop=True)

        train_df = df[df["split"] == "train"].reset_index(drop=True)
        test_df = df[df["split"] == "test"].reset_index(drop=True)
        prep_log["final_rows"] = {"train": len(train_df), "test": len(test_df)}
        return train_df, test_df, prep_log

    @classmethod
    def clean_patient_dict(
        cls,
        raw_record: Mapping[str, Any],
        feature_set: FeatureSetType = "TH2",
    ) -> pd.DataFrame:
        """Chuẩn hóa một bản ghi bệnh nhân từ form/API thành DataFrame 1 dòng."""
        row: dict[str, Any] = {}

        for col in NUM_COLS:
            val = raw_record.get(col)
            if val is None or (isinstance(val, str) and val.strip() in ("", "?")):
                row[col] = np.nan
            else:
                num = float(val)
                if col == "age" and not (AGE_MIN <= num <= AGE_MAX):
                    row[col] = np.nan
                else:
                    row[col] = num

        # Hỗ trợ tự tính FTI = TT4 / T4U nếu FTI thiếu nhưng TT4 & T4U hợp lệ
        if np.isnan(row["FTI"]) and not np.isnan(row["TT4"]) and not np.isnan(row["T4U"]) and row["T4U"] > 0:
            row["FTI"] = row["TT4"] / row["T4U"]

        row["sex"] = cls._encode_sex_value(raw_record.get("sex", "F"))

        bin_cols = TH1_BIN_COLS if feature_set == "TH1" else TH2_BIN_COLS
        for col in bin_cols:
            if col == "sex":
                continue
            if col in MEASURED_COLS:
                base_lab = col.replace("_measured", "")
                if col in raw_record and raw_record[col] is not None:
                    row[col] = cls._encode_binary_value(raw_record[col])
                else:
                    row[col] = 0.0 if np.isnan(row[base_lab]) else 1.0
            else:
                # Hỗ trợ cả tên có khoảng trắng từ RuleEngine ('thyroid surgery', 'on thyroxine')
                alt_key = col.replace("_", " ")
                raw_val = raw_record.get(col, raw_record.get(alt_key, False))
                row[col] = cls._encode_binary_value(raw_val)

        ordered_cols = list(NUM_COLS) + list(bin_cols)
        return pd.DataFrame([row], columns=ordered_cols)


class SkewTransform(BaseEstimator, TransformerMixin):
    """Biến đổi `ln(TSH.clip(lower=1e-3))` không rò rỉ dữ liệu."""

    def __init__(self, clip_min: float = TSH_CLIP_MIN) -> None:
        self.clip_min = clip_min

    def fit(self, X: pd.DataFrame, y: Any = None) -> "SkewTransform":
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        out = X.copy()
        out["TSH"] = np.log(out["TSH"].clip(lower=self.clip_min))
        return out


class KNNImputerWrapper(BaseEstimator, TransformerMixin):
    """Điền khuyết KNN (`k=5, weights='distance'`) trên không gian `ln(TSH) + z-score`."""

    def __init__(
        self,
        num_cols: tuple[str, ...] = NUM_COLS,
        bin_cols: tuple[str, ...] = TH2_BIN_COLS,
        k: int = KNN_K,
        weights: str = KNN_WEIGHTS,
        clip_min: float = TSH_CLIP_MIN,
    ) -> None:
        self.num_cols = num_cols
        self.bin_cols = bin_cols
        self.k = k
        self.weights = weights
        self.clip_min = clip_min

    def _to_distance_space(self, num_df: pd.DataFrame) -> pd.DataFrame:
        log_df = num_df.copy()
        log_df["TSH"] = np.log(log_df["TSH"].clip(lower=self.clip_min))
        return (log_df - self.mu_) / self.sd_

    def fit(self, X: pd.DataFrame, y: Any = None) -> "KNNImputerWrapper":
        num_list = list(self.num_cols)
        bin_list = list(self.bin_cols)
        log_df = X[num_list].copy()
        log_df["TSH"] = np.log(log_df["TSH"].clip(lower=self.clip_min))
        self.mu_ = log_df.mean()
        self.sd_ = log_df.std(ddof=0).replace(0.0, 1.0)
        self.knn_ = KNNImputer(n_neighbors=self.k, weights=self.weights)
        self.knn_.fit(self._to_distance_space(X[num_list]))
        self.mode_ = X[bin_list].mode().iloc[0]
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        num_list = list(self.num_cols)
        bin_list = list(self.bin_cols)
        num_raw = X[num_list]
        imputed_z = self.knn_.transform(self._to_distance_space(num_raw))
        back = pd.DataFrame(imputed_z, index=X.index, columns=num_list) * self.sd_ + self.mu_
        back["TSH"] = np.exp(back["TSH"])

        out = X[num_list + bin_list].copy()
        out[num_list] = num_raw.where(num_raw.notna(), back)
        out[bin_list] = out[bin_list].fillna(self.mode_)
        return out


class ThyroidPreprocessor(BaseEstimator, TransformerMixin):
    """Pipeline tiền xử lý hoàn chỉnh cho TH1 (25 features) hoặc TH2 (21 features)."""

    def __init__(
        self,
        feature_set: FeatureSetType = "TH2",
        k: int = KNN_K,
        weights: str = KNN_WEIGHTS,
        clip_min: float = TSH_CLIP_MIN,
    ) -> None:
        if feature_set not in ("TH1", "TH2"):
            raise ValueError(f"feature_set phải là 'TH1' hoặc 'TH2', nhận được {feature_set!r}.")
        self.feature_set = feature_set
        self.k = k
        self.weights = weights
        self.clip_min = clip_min

    @property
    def bin_cols(self) -> tuple[str, ...]:
        return TH1_BIN_COLS if self.feature_set == "TH1" else TH2_BIN_COLS

    @property
    def feature_names_out(self) -> list[str]:
        return list(NUM_COLS) + list(self.bin_cols)

    def fit(self, X: pd.DataFrame, y: Any = None) -> "ThyroidPreprocessor":
        self.imputer_ = KNNImputerWrapper(
            num_cols=NUM_COLS,
            bin_cols=self.bin_cols,
            k=self.k,
            weights=self.weights,
            clip_min=self.clip_min,
        )
        self.skew_ = SkewTransform(clip_min=self.clip_min)
        self.scaler_ = StandardScaler()

        x_imp = self.imputer_.fit_transform(X)
        x_skew = self.skew_.transform(x_imp)
        self.scaler_.fit(x_skew[list(NUM_COLS)])
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        x_imp = self.imputer_.transform(X)
        x_skew = self.skew_.transform(x_imp)
        x_scaled = x_skew.copy()
        x_scaled[list(NUM_COLS)] = self.scaler_.transform(x_skew[list(NUM_COLS)])
        return x_scaled[self.feature_names_out]
