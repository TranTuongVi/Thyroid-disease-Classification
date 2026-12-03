"""Cấu hình tập trung cho module Machine Learning (`machine_learning/`)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

ML_ROOT_DIR: Path = Path(__file__).resolve().parent
PROJECT_ROOT_DIR: Path = ML_ROOT_DIR.parent
DATA_DIR: Path = PROJECT_ROOT_DIR / "data"
ARTIFACTS_DIR: Path = ML_ROOT_DIR / "artifacts"

TRAIN_DATA_PATH: Path = DATA_DIR / "allhypo.data"
TEST_DATA_PATH: Path = DATA_DIR / "allhypo.test"

RANDOM_STATE: int = 42
N_SPLITS: int = 5
N_REPEATS: int = 3

AGE_MIN: int = 0
AGE_MAX: int = 110

KNN_K: int = 5
KNN_WEIGHTS: Literal["uniform", "distance"] = "distance"
TSH_CLIP_MIN: float = 1e-3

FeatureSetType = Literal["TH1", "TH2"]
ModelNameType = Literal["hist_gradient_boosting", "random_forest"]

ALLHYPO_COLUMNS: tuple[str, ...] = (
    "age",
    "sex",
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
    "TSH_measured",
    "TSH",
    "T3_measured",
    "T3",
    "TT4_measured",
    "TT4",
    "T4U_measured",
    "T4U",
    "FTI_measured",
    "FTI",
    "TBG_measured",
    "TBG",
    "referral_source",
)

NUMERIC_RAW_COLS: tuple[str, ...] = ("age", "TSH", "T3", "TT4", "T4U", "FTI", "TBG")
NUM_COLS: tuple[str, ...] = ("age", "T3", "TT4", "T4U", "FTI", "TSH")
MEASURED_COLS: tuple[str, ...] = ("TSH_measured", "T3_measured", "TT4_measured", "T4U_measured")

COMMON_FLAG_COLS: tuple[str, ...] = (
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
)

TH1_BIN_COLS: tuple[str, ...] = ("sex",) + COMMON_FLAG_COLS + MEASURED_COLS
TH2_BIN_COLS: tuple[str, ...] = ("sex",) + COMMON_FLAG_COLS

TH1_FEATURES: tuple[str, ...] = NUM_COLS + TH1_BIN_COLS
TH2_FEATURES: tuple[str, ...] = NUM_COLS + TH2_BIN_COLS

CLASSES: tuple[str, ...] = ("negative", "compensated hypothyroid", "primary hypothyroid")
SECONDARY_CLASS: str = "secondary hypothyroid"

SHORT_CLASS_MAP: dict[str, str] = {
    "negative": "negative",
    "compensated hypothyroid": "compensated",
    "primary hypothyroid": "primary",
}
