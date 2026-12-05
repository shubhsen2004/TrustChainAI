from dataclasses import dataclass

from .confidence import Confidence
from .policy import Decision, PolicyCheck


@dataclass(frozen=True)
class DecisionAssessment:
    calibrated_pd: float | None
    confidence: Confidence | None
    policy_checks: tuple[PolicyCheck, ...]

    def decide(self, refer_threshold: float) -> Decision:
        if not 0 <= refer_threshold <= 1:
            raise ValueError("Referral threshold must be between zero and one")
        actions = {check.action for check in self.policy_checks}
        if Decision.REJECT in actions:
            return Decision.REJECT
        if (
            Decision.REFER_TO_HUMAN in actions
            or self.calibrated_pd is None
            or self.confidence is None
            or self.confidence.final < refer_threshold
        ):
            return Decision.REFER_TO_HUMAN
        return Decision.REJECT if self.calibrated_pd >= 0.5 else Decision.APPROVE
