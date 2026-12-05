import pytest

from trustchain.decision.confidence import compose_confidence
from trustchain.decision.engine import DecisionAssessment
from trustchain.decision.policy import Decision, PolicyCheck
from trustchain.evidence.conflict import Conflict
from trustchain.metrics.risk_coverage import risk_coverage


def test_confidence_penalties_can_trigger_referral():
    conflicts = [
        Conflict(("form", "bank"), "address_mismatch", 1),
        Conflict(("form", "salary"), "income_mismatch", 0.3),
    ]
    confidence = compose_confidence(0.1, conflicts, 1, conflict_penalty_weight=0.5, missing_penalty_per_item=0.07)
    assert confidence.final == pytest.approx(0.33)
    assert DecisionAssessment(0.1, confidence, ()).decide(0.6) == Decision.REFER_TO_HUMAN


def test_risk_coverage_retains_hard_rejections_and_counts_only_automated_errors():
    confidence = compose_confidence(0.3, [], 0, conflict_penalty_weight=0.5, missing_penalty_per_item=0.07)
    cases = [
        (DecisionAssessment(0.3, confidence, ()), 1),
        (DecisionAssessment(None, None, (PolicyCheck("DTI_CAP", False, Decision.REJECT),)), 1),
        (DecisionAssessment(None, None, ()), 0),
    ]
    low, high = risk_coverage(cases, [0.6, 0.8])
    assert (low.coverage, low.risk, low.errors) == (2 / 3, 0.5, 1)
    assert (high.coverage, high.risk, high.errors) == (1 / 3, 0.0, 0)
    assert risk_coverage(cases[-1:], [0.6])[0].risk is None
