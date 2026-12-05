from dataclasses import dataclass

import pandas as pd

from trustchain.metrics.calibration_metrics import expected_calibration_error

from .recalibrate import fit_rolling_calibrator


@dataclass(frozen=True)
class ReplayMonth:
    month: str
    decisions: int
    outcomes_available: int
    baseline_ece: float
    rolling_ece: float


def replay_calibration(
    predictions: pd.DataFrame, *, window_days: int = 365, min_samples: int = 100,
) -> list[ReplayMonth]:
    """Evaluate each cohort after its outcomes mature using only earlier feedback for fitting."""
    if window_days < 1 or min_samples < 1:
        raise ValueError("Replay window and minimum sample count must be positive")
    frame = predictions.copy()
    for column in ("issue_date", "outcome_date"):
        frame[column] = pd.to_datetime(frame[column])
    if frame[["issue_date", "outcome_date"]].isna().any().any() or (
        frame["outcome_date"] < frame["issue_date"]
    ).any():
        raise ValueError("Outcomes must have dates on or after their decisions")

    report = []
    for month, cohort in frame.groupby(frame["issue_date"].dt.to_period("M"), sort=True):
        start = month.start_time
        history = frame[
            (frame["outcome_date"] >= start - pd.Timedelta(days=window_days))
            & (frame["outcome_date"] < start)
        ]
        calibrator = fit_rolling_calibrator(history["raw_pd"], history["default"], min_samples)
        baseline = cohort["baseline_pd"]
        rolling = calibrator.predict(cohort["raw_pd"]) if calibrator is not None else baseline
        report.append(ReplayMonth(
            str(month), len(cohort), len(history),
            expected_calibration_error(cohort["default"], baseline),
            expected_calibration_error(cohort["default"], rolling),
        ))
    return report
