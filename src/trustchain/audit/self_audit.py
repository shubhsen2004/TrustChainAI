from math import isclose, isfinite
from typing import TYPE_CHECKING

from trustchain.decision.policy import Decision

if TYPE_CHECKING:
    from trustchain.pipeline import DecisionResult


def check_invariants(result: "DecisionResult", settings: dict) -> tuple[str, ...]:
    assessment = result.assessment
    failures = []
    failed_actions = {check.action for check in assessment.policy_checks if not check.passed}
    if Decision.REJECT in failed_actions and result.decision != Decision.REJECT:
        failures.append("hard_reject_overridden")
    elif failed_actions and result.decision == Decision.APPROVE:
        failures.append("approval_with_failed_policy")

    ids = {claim.id for claim in result.evidence}
    if len(ids) != len(result.evidence) or any(
        not claim.source or not claim.document_id or not 0 <= claim.reliability <= 1
        for claim in result.evidence
    ):
        failures.append("invalid_evidence_provenance")
    if any(not set(conflict.between) <= ids or not 0 < conflict.severity <= 1 for conflict in result.conflicts):
        failures.append("invalid_conflict_evidence")

    confidence = assessment.confidence
    pd = assessment.calibrated_pd
    if confidence is None or pd is None:
        if (confidence is None) != (pd is None) or result.decision == Decision.APPROVE:
            failures.append("missing_model_assessment")
        return tuple(failures)

    base = max(pd, 1 - pd)
    conflict_penalty = settings["conflict_penalty_weight"] * max(
        (conflict.severity for conflict in result.conflicts), default=0.0,
    )
    missing_penalty = settings["missing_penalty_per_item"] * len(result.missing_information)
    actual = (confidence.base, confidence.conflict_penalty, confidence.missing_penalty, confidence.final)
    expected = (base, conflict_penalty, missing_penalty, max(0.0, base - conflict_penalty - missing_penalty))
    if not 0 <= pd <= 1 or any(not isfinite(value) or not isclose(value, target)
                               for value, target in zip(actual, expected)):
        failures.append("invalid_confidence_breakdown")
    if not failed_actions and confidence.final < settings["refer_threshold"] and result.decision != Decision.REFER_TO_HUMAN:
        failures.append("low_confidence_not_referred")
    return tuple(failures)
