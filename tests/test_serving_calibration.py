import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import pytest
import yaml
from fastapi.testclient import TestClient

from api.main import create_app
from trustchain.feedback.serving import ServingCalibration
from trustchain.models.calibration import Calibrator


def test_feedback_updates_serving_and_survives_restart(tmp_path):
    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / "configs", tmp_path / "configs")
    shutil.copytree(root / "artifacts/model", tmp_path / "artifacts/model")
    config_path = tmp_path / "configs/config.yaml"
    config = yaml.safe_load(config_path.read_text())
    config["feedback"]["min_samples"] = 4
    config_path.write_text(yaml.safe_dump(config))
    log = tmp_path / "audit.jsonl"
    client = TestClient(create_app(tmp_path, log))
    row = json.loads((root / "data/samples/documents_sample.jsonl").read_text().splitlines()[0])
    data = pd.read_csv(root / "data/samples/applicants_sample.csv").set_index("applicant_id")
    application = {"applicant": json.loads(data.loc[row["applicant_id"]].to_json()), "documents": row["documents"]}
    traces = []
    for value in (0, 0, 0, 1):
        trace = client.post("/decide", json=application).json()
        assert trace["model"]["calibration_version"] == "baseline"
        traces.append(trace)
        assert client.post("/outcome", json={"decision_id": trace["decision_id"], "default": value}).status_code == 201
    status = client.get("/metrics").json()["serving_calibration"]
    assert status["active"] and status["eligible_outcomes"] == 4
    updated = client.post("/decide", json=application).json()
    expected = Calibrator("platt").fit([t["model"]["raw_pd"] for t in traces], [0, 0, 0, 1])
    assert updated["model"]["calibrated_pd"] == pytest.approx(expected.predict([updated["model"]["raw_pd"]])[0])
    assert updated["model"]["calibrated_pd"] != traces[0]["model"]["calibrated_pd"]
    assert updated["model"]["calibration_version"] == status["calibration_version"]
    restarted = TestClient(create_app(tmp_path, log))
    assert restarted.post("/decide", json=application).json()["model"] == updated["model"]
    for trace in traces:
        assert restarted.get(f"/audit/{trace['decision_id']}").json()["trace"] == trace
    payload = {"decision_id": traces[0]["decision_id"], "default": 0}
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: restarted.post("/outcome", json=payload), range(8)))
    assert all(response.status_code == 201 for response in responses)
    assert len(restarted.get(f"/audit/{traces[0]['decision_id']}").json()["outcomes"]) == 1
    assert restarted.post("/outcome", json={**payload, "default": 1}).status_code == 409
    assert restarted.post("/outcome", json={**payload, "decision_id": "missing"}).status_code == 404
    assert restarted.get("/verify-chain").json()["valid"]
    with log.open("a") as stream:
        stream.write("broken\n")
    assert restarted.post("/decide", json=application).status_code == 409
    assert restarted.post("/outcome", json=payload).status_code == 409


def test_only_unique_compatible_outcomes_are_used():
    serving = ServingCalibration({"base_model_version": "current", "calibration_version": "baseline", "method": "isotonic"}, 2)
    records = []
    def decision(key, score=0.2, version="current"):
        records.append({"decision_id": key, "decision": "APPROVE", "model": {"raw_pd": score, "base_model_version": version}})
    def outcome(key, value):
        records.append({"decision_id": key, "event": "outcome", "default": value})
    decision("old", None)
    outcome("old", 1)
    decision("other", version="previous")
    outcome("other", 1)
    decision("conflicting")
    outcome("conflicting", 0)
    outcome("conflicting", 1)
    outcome("unknown", 1)
    decision("pending")
    decision("first")
    outcome("first", 0)
    outcome("first", 0)
    _, status = serving.resolve(records)
    assert status["eligible_outcomes"] == 1 and not status["active"]
    decision("second")
    outcome("second", 0)
    assert not serving.resolve(records)[1]["active"]
    decision("third", 0.8)
    outcome("third", 1)
    bundle, status = serving.resolve(records)
    assert status["active"] and status["eligible_outcomes"] == 3
    assert serving.resolve(records)[0]["calibrator"] is bundle["calibrator"]
    assert serving.bundle["calibration_version"] == "baseline"
