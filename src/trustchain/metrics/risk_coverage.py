from collections.abc import Iterable
from dataclasses import dataclass

from trustchain.decision.engine import DecisionAssessment
from trustchain.decision.policy import Decision


@dataclass(frozen=True)
class RiskCoveragePoint:
    threshold: float
    coverage: float
    risk: float | None
    automated: int
    errors: int


def risk_coverage(
    cases: Iterable[tuple[DecisionAssessment, int]],
    thresholds: Iterable[float],
) -> list[RiskCoveragePoint]:
    """Count disagreements with repayment outcomes among automated decisions."""
    cases = list(cases)
    if not cases or any(outcome not in (0, 1) for _, outcome in cases):
        raise ValueError("Provide at least one case and binary default outcomes")
    points = []
    for threshold in thresholds:
        automated = errors = 0
        for assessment, outcome in cases:
            decision = assessment.decide(threshold)
            if decision != Decision.REFER_TO_HUMAN:
                automated += 1
                errors += (decision == Decision.REJECT) != bool(outcome)
        points.append(RiskCoveragePoint(
            threshold, automated / len(cases), errors / automated if automated else None,
            automated, errors,
        ))
    return points
