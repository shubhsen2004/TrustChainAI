"""Risk model: probability of default (PD) with a time-based split and calibration.

Protected or policy-only attributes (age, name, city) are NOT model features.
Document-derived evidence is handled separately by the evidence layer.
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from trustchain.metrics.calibration_metrics import summarize
from trustchain.models.calibration import Calibrator

NUMERIC_FEATURES = [
    "loan_amnt", "term_months", "int_rate", "annual_inc", "dti_ratio",
    "emp_length_years", "fico", "delinq_2yrs", "open_acc", "revol_util",
    "loan_to_income",
]
CATEGORICAL_FEATURES = ["home_ownership", "purpose"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "default"

BUNDLE_NAME = "risk_bundle.joblib"


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["loan_to_income"] = out["loan_amnt"] / out["annual_inc"].clip(lower=1.0)
    return out


def build_model(kind: str = "xgboost", seed: int = 42) -> Pipeline:
    """Build a preprocessing + classifier pipeline.

    kind: "xgboost", "hgb" (sklearn HistGradientBoosting) or "logreg".
    If xgboost is requested but not installed, falls back to hgb.
    """
    numeric = "passthrough"
    if kind == "xgboost":
        try:
            from xgboost import XGBClassifier

            clf = XGBClassifier(
                n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8,
                colsample_bytree=0.8, eval_metric="logloss", random_state=seed, n_jobs=-1,
            )
        except ImportError:
            print("xgboost not installed, falling back to HistGradientBoosting.")
            kind = "hgb"
    if kind == "hgb":
        clf = HistGradientBoostingClassifier(
            max_depth=4, learning_rate=0.06, max_iter=250, random_state=seed
        )
    elif kind == "logreg":
        clf = LogisticRegression(max_iter=2000, C=1.0)
        numeric = StandardScaler()
    elif kind not in {"xgboost", "hgb"}:
        raise ValueError("kind must be one of: xgboost, hgb, logreg")

    pre = ColumnTransformer(
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
        ]
    )
    return Pipeline([("pre", pre), ("clf", clf)])


def time_split(df: pd.DataFrame, cal_fraction: float = 0.3):
    """Return (fit, calibration, test) frames using the existing time-based `split` column.

    The calibration set is the most recent part of the training period, so the
    calibrator is fitted on data that comes after the model's training data.
    """
    train = df[df["split"] == "train"].sort_values("issue_date")
    test = df[df["split"] == "test"].sort_values("issue_date")
    cut = int(len(train) * (1 - cal_fraction))
    return train.iloc[:cut], train.iloc[cut:], test


def train_and_calibrate(
    df: pd.DataFrame,
    kind: str = "xgboost",
    method: str = "isotonic",
    cal_fraction: float = 0.3,
    seed: int = 42,
) -> dict:
    """Train the risk model, fit calibrators, evaluate on the test period."""
    df = add_features(df)
    fit_df, cal_df, test_df = time_split(df, cal_fraction)

    model = build_model(kind, seed)
    model.fit(fit_df[FEATURES], fit_df[TARGET])

    raw_cal = model.predict_proba(cal_df[FEATURES])[:, 1]
    raw_test = model.predict_proba(test_df[FEATURES])[:, 1]

    calibrators = {m: Calibrator(m).fit(raw_cal, cal_df[TARGET]) for m in ["platt", "isotonic"]}
    test_probs = {"raw": raw_test}
    for m, cal in calibrators.items():
        test_probs[m] = cal.predict(raw_test)

    y_test = test_df[TARGET].to_numpy()
    metrics = {name: summarize(y_test, p) for name, p in test_probs.items()}

    return {
        "model": model,
        "calibrator": calibrators[method],
        "calibrators": calibrators,
        "kind": kind,
        "method": method,
        "features": FEATURES,
        "metrics": metrics,
        "y_test": y_test,
        "test_probs": test_probs,
        "sizes": {"fit": len(fit_df), "calibration": len(cal_df), "test": len(test_df)},
    }


def save_bundle(result: dict, out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": result["model"],
        "calibrator": result["calibrator"],
        "features": result["features"],
        "kind": result["kind"],
        "method": result["method"],
        "metrics": result["metrics"],
    }
    path = out_dir / BUNDLE_NAME
    joblib.dump(bundle, path)
    (out_dir / "metrics.json").write_text(
        json.dumps(
            {"model_kind": result["kind"], "calibration": result["method"],
             "sizes": result["sizes"], "test_metrics": result["metrics"]},
            indent=2,
        )
    )
    return path


def load_bundle(path: str | Path) -> dict:
    bundle = joblib.load(path)
    bundle["base_model_version"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    bundle["calibration_version"] = "baseline"
    return bundle


def predict_pd(bundle: dict, df: pd.DataFrame) -> np.ndarray:
    """Calibrated probability of default for new applicants."""
    return predict_scores(bundle, df)[1]


def predict_scores(bundle: dict, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    x = add_features(df)[bundle["features"]]
    raw = bundle["model"].predict_proba(x)[:, 1]
    return raw, bundle["calibrator"].predict(raw)
