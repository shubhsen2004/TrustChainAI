from dataclasses import asdict
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import uuid4

from .self_audit import check_invariants

if TYPE_CHECKING:
    from trustchain.pipeline import DecisionResult


def build_trace(result: "DecisionResult", bundle: dict, settings: dict) -> dict:
    assessment = result.assessment
    failures = check_invariants(result, settings)
    return {
        "decision_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "decision": result.decision.value,
        "evidence": [
            {**asdict(claim), "timestamp": claim.timestamp.isoformat() if claim.timestamp else None}
            for claim in result.evidence
        ],
        "conflicts": [asdict(conflict) for conflict in result.conflicts],
        "missing_information": list(result.missing_information),
        "model": {
            "kind": bundle.get("kind"),
            "calibration": bundle.get("method"),
            "calibrated_pd": assessment.calibrated_pd,
            "raw_pd": result.raw_pd,
            "base_model_version": bundle.get("base_model_version"),
            "calibration_version": bundle.get("calibration_version", "baseline"),
        },
        "confidence": asdict(assessment.confidence) if assessment.confidence is not None else None,
        "policy_checks": [asdict(check) for check in assessment.policy_checks],
        "audit_checks": {"invariants_passed": not failures, "failures": list(failures)},
        "outcome": None,
    }
