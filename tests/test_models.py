import numpy as np
import pandas as pd

from trustchain.data.loader import load_applicants
from trustchain.metrics.calibration_metrics import expected_calibration_error
from trustchain.models.calibration import Calibrator
from trustchain.models.risk_model import (
    load_bundle, predict_pd, save_bundle, train_and_calibrate,
)


def _data(n=6000):
    df, _ = load_applicants(source="synthetic", n=n, seed=5)
    df["split"] = np.where(df["issue_date"] <= pd.Timestamp("2016-12-31"), "train", "test")
    return df


def test_ece_perfect_and_bad():
    rng = np.random.default_rng(0)
    p = rng.random(20000)
    y = (rng.random(20000) < p).astype(int)
    assert expected_calibration_error(y, p) < 0.02
    assert expected_calibration_error(y, np.clip(p * 0.3, 0, 1)) > 0.1


def test_calibrators_output_valid_probabilities():
    rng = np.random.default_rng(1)
    raw = rng.random(2000)
    y = (rng.random(2000) < raw**2).astype(int)
    for method in ["platt", "isotonic"]:
        out = Calibrator(method).fit(raw, y).predict(raw)
        assert out.min() >= 0 and out.max() <= 1


def test_train_save_load_predict(tmp_path):
    df = _data()
    res = train_and_calibrate(df, kind="hgb", method="isotonic")
    assert res["metrics"]["raw"]["auc"] > 0.6
    path = save_bundle(res, tmp_path)
    bundle = load_bundle(path)
    probs = predict_pd(bundle, df.head(20))
    assert probs.shape == (20,) and ((probs >= 0) & (probs <= 1)).all()
