import json
from pathlib import Path

import pandas as pd
import requests
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.main import create_app
from trustchain.audit.hashchain import AuditChain


def test_external_audit_path_survives_app_restart(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "persistent" / "chain.jsonl"
    monkeypatch.setenv("AUDIT_CHAIN_PATH", str(path))
    log = AuditChain(path)
    trace = log.append({"decision_id": "persisted", "decision": "APPROVE"})
    for _ in range(2):
        client = TestClient(create_app(root))
        assert client.get("/audit/persisted").json()["trace"] == trace
        assert client.get("/verify-chain").json()["valid"]


def test_application_outcome_and_audit_round_trip(tmp_path):
    root = Path(__file__).resolve().parents[1]
    client = TestClient(create_app(root, tmp_path / "audit.jsonl"))
    sample = root / "data/samples"
    with (sample / "documents_sample.jsonl").open(encoding="utf-8") as source:
        row = json.loads(next(source))
    data = pd.read_csv(sample / "applicants_sample.csv").set_index("applicant_id")
    applicant = json.loads(data.loc[row["applicant_id"]].to_json())
    response = client.post("/decide", json={"applicant": applicant, "documents": row["documents"]})
    assert response.status_code == 200, response.text
    trace = response.json()
    assert trace["model"]["calibrated_pd"] is not None
    assert trace["audit_checks"]["invariants_passed"]
    decision_id = trace["decision_id"]
    assert client.post("/outcome", json={"decision_id": decision_id, "default": 1}).status_code == 201
    audit = client.get(f"/audit/{decision_id}").json()
    assert audit["trace"]["hash"] == trace["hash"]
    assert audit["outcomes"][0]["default"] == 1
    report = client.get("/attributions").json()
    assert report["outcomes_recorded"] == 1
    expected = trace["attribution_by_outcome"]["1"]
    assert len(report["errors"]) == int(expected is not None)
    if expected:
        assert report["errors"][0]["category"] == expected["category"]
    assert client.get("/verify-chain").json() == {"valid": True, "broken_at": None}
    assert client.get("/metrics").json()["replay"]
    assert client.get("/metrics/chart/risk_coverage").headers["content-type"] == "image/png"


def test_streamlit_sample_application_and_metrics(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    client = TestClient(create_app(root, tmp_path / "audit.jsonl"))

    def request(method, url, timeout, **kwargs):
        from urllib.parse import urlsplit

        return client.request(method, urlsplit(url).path, **kwargs)

    monkeypatch.setattr(requests, "request", request)
    app = AppTest.from_file(str(root / "app/app.py"), default_timeout=15)
    app.run().switch_page("pages/1_Apply.py").run()
    app.button[0].click().run()
    assert not app.exception, app.exception
    assert app.session_state["decision_trace"]["audit_checks"]["invariants_passed"]
    for page in ("2_Decision.py", "3_Evidence_Graph.py", "4_Audit_Trail.py", "5_Metrics.py"):
        app.switch_page(f"pages/{page}").run()
        assert not app.exception, app.exception
