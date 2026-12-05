"""Calibration metrics: Brier score, ECE, reliability table and plot."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score


def reliability_table(y_true, y_prob, n_bins: int = 10) -> pd.DataFrame:
    """Equal-width bin table: mean predicted probability vs observed default rate."""
    y_true = np.asarray(y_true, dtype=float)
    y_prob = np.asarray(y_prob, dtype=float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(y_prob, edges[1:-1], right=False), 0, n_bins - 1)

    rows = []
    for b in range(n_bins):
        mask = idx == b
        count = int(mask.sum())
        rows.append(
            {
                "bin": b,
                "bin_low": edges[b],
                "bin_high": edges[b + 1],
                "count": count,
                "mean_predicted": float(y_prob[mask].mean()) if count else np.nan,
                "observed_rate": float(y_true[mask].mean()) if count else np.nan,
            }
        )
    return pd.DataFrame(rows)


def expected_calibration_error(y_true, y_prob, n_bins: int = 10) -> float:
    """ECE: weighted average gap between predicted probability and observed rate."""
    table = reliability_table(y_true, y_prob, n_bins)
    total = table["count"].sum()
    if total == 0:
        return float("nan")
    gap = (table["mean_predicted"] - table["observed_rate"]).abs()
    return float(((table["count"] / total) * gap).fillna(0.0).sum())


def summarize(y_true, y_prob, n_bins: int = 10) -> dict:
    y_true = np.asarray(y_true)
    return {
        "auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "brier": round(float(brier_score_loss(y_true, y_prob)), 5),
        "ece": round(expected_calibration_error(y_true, y_prob, n_bins), 5),
        "mean_predicted": round(float(np.mean(y_prob)), 4),
        "observed_rate": round(float(np.mean(y_true)), 4),
    }


def plot_reliability(curves: dict, y_true, path: str, n_bins: int = 10) -> None:
    """Save a reliability diagram. `curves` maps a label to predicted probabilities."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 1], [0, 1], "k--", label="Perfect calibration")
    for label, probs in curves.items():
        t = reliability_table(y_true, probs, n_bins).dropna()
        t = t[t["count"] >= 20]
        ece = expected_calibration_error(y_true, probs, n_bins)
        ax.plot(t["mean_predicted"], t["observed_rate"], marker="o", label=f"{label} (ECE={ece:.3f})")
    ax.set_xlabel("Predicted probability of default")
    ax.set_ylabel("Observed default rate")
    ax.set_title("Reliability diagram (test set)")
    ax.legend(loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
