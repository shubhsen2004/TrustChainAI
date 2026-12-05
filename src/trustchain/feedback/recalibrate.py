from collections.abc import Sequence

from trustchain.models.calibration import Calibrator


def fit_rolling_calibrator(
    scores: Sequence[float], outcomes: Sequence[int], min_samples: int = 100,
) -> Calibrator | None:
    if len(scores) != len(outcomes):
        raise ValueError("Scores and outcomes must have the same length")
    if len(outcomes) < min_samples or len(set(outcomes)) < 2:
        return None
    return Calibrator("platt").fit(scores, outcomes)
