from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import pandas as pd
import yaml
from dotenv import load_dotenv

from trustchain.audit.hashchain import AuditChain
from trustchain.audit.trace import build_trace

from trustchain.decision.confidence import compose_confidence
from trustchain.decision.engine import DecisionAssessment
from trustchain.decision.policy import Decision, evaluate_policy
from trustchain.evidence.conflict import Conflict, detect_conflicts
from trustchain.evidence.extractor import extract_evidence
from trustchain.evidence.huggingface import configured_huggingface
from trustchain.evidence.missing import detect_missing
from trustchain.models.risk_model import (
    CATEGORICAL_FEATURES, NUMERIC_FEATURES, load_bundle, predict_scores,
)
from trustchain.schemas import Evidence


@dataclass(frozen=True)
class DecisionResult:
    decision: Decision
    assessment: DecisionAssessment
    evidence: tuple[Evidence, ...]
    conflicts: tuple[Conflict, ...]
    missing_information: tuple[str, ...]
    raw_pd: float | None = None


class DecisionPipeline:
    def __init__(
        self, bundle: dict, rules: list[dict], confidence_settings: dict,
        llm: Callable[[str, str], str] | None = None,
    ):
        self.bundle = bundle
        self.rules = rules
        self.confidence_settings = confidence_settings
        self.llm = llm

    def evaluate_and_record(
        self, applicant: Mapping[str, object], documents: Iterable[dict], chain: AuditChain,
    ) -> dict:
        result = self.evaluate(applicant, documents)
        from dataclasses import asdict
        from trustchain.audit.attribution import attribute_error

        trace = build_trace(result, self.bundle, self.confidence_settings)
        trace["attribution_by_outcome"] = {}
        for outcome in (0, 1):
            attribution = attribute_error(self, applicant, result, outcome)
            trace["attribution_by_outcome"][str(outcome)] = asdict(attribution) if attribution else None
        trace = chain.append(trace)
        if not trace["audit_checks"]["invariants_passed"]:
            raise ValueError(f"Decision {trace['decision_id']} failed its audit")
        return trace

    @classmethod
    def from_project(cls, root: str | Path) -> "DecisionPipeline":
        root = Path(root)
        load_dotenv(root / ".env", override=False)
        config = yaml.safe_load((root / "configs/config.yaml").read_text(encoding="utf-8"))
        policy = yaml.safe_load((root / "configs/policy_rules.yaml").read_text(encoding="utf-8"))
        bundle = load_bundle(root / "artifacts/model/risk_bundle.joblib")
        return cls(bundle, policy["rules"], config["confidence"], llm=configured_huggingface())

    def evaluate(self, applicant: Mapping[str, object], documents: Iterable[dict]) -> DecisionResult:
        return self.evaluate_evidence(applicant, extract_evidence(documents, self.llm))

    def evaluate_evidence(
        self, applicant: Mapping[str, object], claims: Iterable[Evidence],
    ) -> DecisionResult:
        evidence = tuple(claims)
        conflicts = tuple(detect_conflicts(evidence))
        missing = tuple(detect_missing(evidence))
        kyc = [claim.value for claim in evidence if claim.source == "kyc" and claim.field == "kyc_verified"]
        checks = evaluate_policy(applicant, bool(kyc) and all(kyc), self.rules)
        calibrated_pd = None
        raw_pd = None
        confidence = None
        if _has_model_inputs(applicant):
            raw, calibrated = predict_scores(self.bundle, pd.DataFrame([dict(applicant)]))
            raw_pd, calibrated_pd = float(raw[0]), float(calibrated[0])
            confidence = compose_confidence(
                calibrated_pd, conflicts, len(missing),
                conflict_penalty_weight=self.confidence_settings["conflict_penalty_weight"],
                missing_penalty_per_item=self.confidence_settings["missing_penalty_per_item"],
            )
        assessment = DecisionAssessment(calibrated_pd, confidence, checks)
        return DecisionResult(
            assessment.decide(self.confidence_settings["refer_threshold"]),
            assessment, evidence, conflicts, missing, raw_pd,
        )


def _has_model_inputs(applicant: Mapping[str, object]) -> bool:
    numeric = (applicant.get(field) for field in NUMERIC_FEATURES if field != "loan_to_income")
    return all(
        isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value)
        for value in numeric
    ) and all(isinstance(applicant.get(field), str) and applicant[field].strip() for field in CATEGORICAL_FEATURES)
