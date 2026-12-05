from datetime import date

import requests

from trustchain.evidence.conflict import detect_conflicts
from trustchain.evidence.extractor import extract_evidence
from trustchain.evidence.gemini import configured_gemini
from trustchain.evidence.graph import build_evidence_graph
from trustchain.evidence.missing import detect_missing


def test_evidence_uses_text_and_builds_conflict_graph():
    documents = [
        {
            "doc_type": "application_form", "doc_id": "form", "doc_date": "2018-01-02",
            "text": "City: Delhi\nEmployer: Apex Ltd\nStated Monthly Income: INR 80,000",
            "fields": {"city": "Jaipur"},
        },
        {
            "doc_type": "bank_statement", "doc_id": "bank", "source_reliability": 0.54,
            "text": "Registered City: Jaipur\nAverage Monthly Credit: INR 50,000",
        },
        {"doc_type": "itr", "doc_id": "itr", "text": "Total Annual Income: INR 600,000"},
        {"doc_type": "salary_slip", "doc_id": "salary", "text": "Employer: apex   LTD"},
    ]
    claims = extract_evidence(documents)
    by_id = {claim.id: claim for claim in claims}
    assert by_id["form:city"].timestamp == date(2018, 1, 2)
    assert by_id["bank:city"].reliability == 0.54
    assert by_id["itr:monthly_income"].value == 50000
    assert {conflict.type for conflict in detect_conflicts(claims)} == {
        "address_mismatch", "income_mismatch",
    }
    graph = build_evidence_graph(claims)
    assert graph["form:city"]["bank:city"]["relation"] == "contradicts"
    assert graph["form:employer"]["salary:employer"]["relation"] == "supports"
    assert detect_missing(claims) == ["salary_slip"]


def test_llm_can_fill_missing_fields_and_regex_survives_bad_json():
    document = {"doc_type": "salary_slip", "doc_id": "salary", "text": "Employer: Apex Ltd"}
    claims = extract_evidence([document], llm=lambda *_: '{"monthly_income": 50000, "employer": "Other"}')
    assert {claim.field: claim.value for claim in claims} == {
        "employer": "Apex Ltd", "monthly_income": 50000,
    }
    claims = extract_evidence([document], llm=lambda *_: "invalid JSON")
    assert [claim.value for claim in claims] == ["Apex Ltd"]


def test_configured_gemini_fills_only_non_policy_gaps(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    assert configured_gemini() is None
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": '{"monthly_income": 50000}'}]}}]}

    def respond(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(requests, "post", respond)
    gemini = configured_gemini()
    salary = {"doc_type": "salary_slip", "doc_id": "salary", "text": "Employer: Apex Ltd\nSalary is 50,000 per month"}
    kyc = {"doc_type": "kyc", "doc_id": "kyc", "text": "Identity record without verified status"}
    claims = extract_evidence([salary, kyc], llm=gemini)
    assert [(claim.field, claim.extraction_method) for claim in claims] == [
        ("employer", "regex"), ("monthly_income", "llm"),
    ]
    [(url, payload)] = calls
    assert url.endswith("/test-model:generateContent")
    assert payload["headers"]["x-goog-api-key"] == "test-key"
    assert payload["json"]["generationConfig"]["responseMimeType"] == "application/json"

    def timeout(*args, **kwargs):
        raise requests.Timeout

    monkeypatch.setattr(requests, "post", timeout)
    assert [claim.value for claim in extract_evidence([salary], llm=gemini)] == ["Apex Ltd"]
