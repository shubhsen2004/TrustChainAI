from collections.abc import Mapping
from dataclasses import dataclass

from trustchain.decision.policy import Decision
from trustchain.pipeline import DecisionPipeline, DecisionResult


@dataclass(frozen=True)
class EvidenceEffect:
    evidence_id: str
    decision_without: Decision


@dataclass(frozen=True)
class Attribution:
    category: str
    evidence_effects: tuple[EvidenceEffect, ...] = ()


def attribute_error(
    pipeline: DecisionPipeline, applicant: Mapping[str, object], result: DecisionResult, default: int,
) -> Attribution | None:
    if default not in (0, 1):
        raise ValueError("Default outcome must be binary")
    expected = Decision.REJECT if default else Decision.APPROVE
    if result.decision in (expected, Decision.REFER_TO_HUMAN):
        return None

    effects = []
    for claim in result.evidence:
        remaining = (other for other in result.evidence if other.id != claim.id)
        alternative = pipeline.evaluate_evidence(applicant, remaining)
        if alternative.decision != result.decision:
            effects.append(EvidenceEffect(claim.id, alternative.decision))

    if any(not check.passed for check in result.assessment.policy_checks):
        category = "policy_gap"
    elif any(effect.decision_without == expected for effect in effects):
        category = "unreliable_source"
    elif result.missing_information:
        category = "missing_information"
    else:
        category = "model_error"
    return Attribution(category, tuple(effects))
