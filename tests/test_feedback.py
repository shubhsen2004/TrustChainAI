import pandas as pd

from trustchain.audit.attribution import attribute_error
from trustchain.decision.policy import Decision
from trustchain.feedback.replay import replay_calibration
from trustchain.pipeline import DecisionPipeline


def test_replay_waits_for_outcomes(monkeypatch):
    observed = []

    def fit(scores, outcomes, min_samples):
        observed.append(list(outcomes))
        return None

    monkeypatch.setattr("trustchain.feedback.replay.fit_rolling_calibrator", fit)
    rows = pd.DataFrame({
        "issue_date": ["2018-01-01", "2018-02-01", "2018-03-01"],
        "outcome_date": ["2018-02-01", "2018-03-02", "2018-04-01"],
        "raw_pd": [0.2, 0.3, 0.4],
        "baseline_pd": [0.2, 0.3, 0.4],
        "default": [0, 1, 0],
    })
    report = replay_calibration(rows)
    assert observed == [[], [], [0]]
    assert [month.outcomes_available for month in report] == [0, 0, 1]
    assert all(month.baseline_ece == month.rolling_ece for month in report)


def test_attribution_replays_without_each_claim(monkeypatch):
    from trustchain.models.risk_model import CATEGORICAL_FEATURES, NUMERIC_FEATURES

    monkeypatch.setattr("trustchain.pipeline.predict_scores", lambda *_: ([0.1], [0.1]))
    pipeline = DecisionPipeline({}, [{"id": "KYC_REQUIRED", "on_fail": "REFER_TO_HUMAN"}], {
        "conflict_penalty_weight": 0.5, "missing_penalty_per_item": 0.07, "refer_threshold": 0.60,
    })
    applicant = {field: 1 for field in NUMERIC_FEATURES}
    applicant.update(dict.fromkeys(CATEGORICAL_FEATURES, "other"))
    result = pipeline.evaluate(applicant, [{"doc_type": "kyc", "doc_id": "kyc", "text": "KYC Status: VERIFIED"}])
    assert result.decision == Decision.APPROVE
    assert attribute_error(pipeline, applicant, result, 0) is None
    attribution = attribute_error(pipeline, applicant, result, 1)
    assert attribution.evidence_effects[0].evidence_id == "kyc:kyc_verified"
    assert attribution.evidence_effects[0].decision_without == Decision.REFER_TO_HUMAN
