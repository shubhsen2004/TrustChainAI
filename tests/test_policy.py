from pathlib import Path

from trustchain.decision.engine import DecisionAssessment
from trustchain.decision.policy import Decision, evaluate_policy
from trustchain.pipeline import DecisionPipeline
from trustchain.models.risk_model import CATEGORICAL_FEATURES, NUMERIC_FEATURES

import yaml


ROOT = Path(__file__).resolve().parents[1]
RULES = yaml.safe_load((ROOT / "configs/policy_rules.yaml").read_text())["rules"]


def test_hard_reject_takes_precedence_over_referral():
    checks = evaluate_policy({"age": 21, "dti_ratio": 0.51}, False, RULES)
    assert DecisionAssessment(0.01, None, checks).decide(0.60) == Decision.REJECT
    assert [check.passed for check in checks] == [False, True, False]


def test_pipeline_uses_document_kyc_and_refers_with_missing_model_inputs(monkeypatch):
    monkeypatch.setattr("trustchain.pipeline.predict_scores", lambda *_: ([0.10], [0.10]))
    pipeline = DecisionPipeline({}, RULES, {
        "conflict_penalty_weight": 0.5,
        "missing_penalty_per_item": 0.07,
        "refer_threshold": 0.60,
    })
    applicant = {field: 1 for field in NUMERIC_FEATURES}
    applicant.update(dict.fromkeys(CATEGORICAL_FEATURES, "other"))
    applicant.update(age=21, dti_ratio=0.5, kyc_verified=True)
    assert pipeline.evaluate(applicant, []).decision == Decision.REFER_TO_HUMAN

    kyc = {"doc_type": "kyc", "doc_id": "kyc", "text": "KYC Status: VERIFIED"}
    assert pipeline.evaluate(applicant, [kyc]).decision == Decision.APPROVE
    assert pipeline.evaluate({"age": 21, "dti_ratio": 0.5}, [kyc]).decision == Decision.REFER_TO_HUMAN
