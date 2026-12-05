"""Probability calibration (Platt scaling and isotonic regression)."""
from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

_EPS = 1e-6


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), _EPS, 1 - _EPS)
    return np.log(p / (1 - p))


class Calibrator:
    """Maps raw model scores to calibrated probabilities.

    method: "platt" (sigmoid on the logit of the raw score),
            "isotonic" (monotone step function), or "none" (identity).
    """

    def __init__(self, method: str = "isotonic"):
        if method not in {"platt", "isotonic", "none"}:
            raise ValueError("method must be one of: platt, isotonic, none")
        self.method = method
        self._model = None

    def fit(self, raw_scores, y_true) -> "Calibrator":
        raw = np.asarray(raw_scores, dtype=float)
        y = np.asarray(y_true)
        if self.method == "platt":
            self._model = LogisticRegression(C=1e6, max_iter=1000)
            self._model.fit(_logit(raw).reshape(-1, 1), y)
        elif self.method == "isotonic":
            self._model = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
            self._model.fit(raw, y)
        return self

    def predict(self, raw_scores) -> np.ndarray:
        raw = np.asarray(raw_scores, dtype=float)
        if self.method == "none":
            return raw
        if self._model is None:
            raise RuntimeError("Calibrator is not fitted")
        if self.method == "platt":
            return self._model.predict_proba(_logit(raw).reshape(-1, 1))[:, 1]
        return np.asarray(self._model.predict(raw), dtype=float)
