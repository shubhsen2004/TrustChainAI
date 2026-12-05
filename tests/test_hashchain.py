import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from trustchain.audit.hashchain import AuditChain
from trustchain.audit.trace import build_trace
from trustchain.decision.policy import Decision
from trustchain.pipeline import DecisionPipeline


def test_chain_detects_tampering(tmp_path):
    chain = AuditChain(str(tmp_path / "chain.jsonl"))
    chain.append({"decision_id": "D-1", "decision": "APPROVE"})
    chain.append({"decision_id": "D-2", "decision": "REJECT"})
    assert chain.verify() == (True, None)

    lines = chain.path.read_text().splitlines()
    first = json.loads(lines[0])
    first["decision"] = "REJECT"
    lines[0] = json.dumps(first)
    chain.path.write_text("\n".join(lines) + "\n")

    valid, broken_at = chain.verify()
    assert valid is False and broken_at == 0
    with pytest.raises(ValueError, match="broken"):
        chain.append({"decision_id": "D-3"})


def test_concurrent_writes_and_malformed_entry(tmp_path):
    path = tmp_path / "chain.jsonl"
    chain = AuditChain(path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i: AuditChain(path).append({"decision_id": i}), range(12)))
    assert chain.verify() == (True, None)
    assert {entry["decision_id"] for entry in chain.records()} == set(range(12))
    with path.open("a", encoding="utf-8") as stream:
        stream.write("{")
    assert chain.verify() == (False, 12)


def test_pipeline_trace_and_independent_self_audit(tmp_path):
    settings = {"refer_threshold": 0.60, "conflict_penalty_weight": 0.5, "missing_penalty_per_item": 0.07}
    rules = [{"id": "DTI_CAP", "max_dti": 0.5, "on_fail": "REJECT"}]
    pipeline = DecisionPipeline({"kind": "test"}, rules, settings)
    chain = AuditChain(tmp_path / "chain.jsonl")
    applicant = {"dti_ratio": 0.75}
    docs = [{"doc_type": "kyc", "doc_id": "kyc", "text": "KYC Status: VERIFIED"}]
    trace = pipeline.evaluate_and_record(applicant, docs, chain)
    assert trace["decision"] == "REJECT"
    assert trace["evidence"][0]["source"] == "kyc"
    assert trace["audit_checks"]["invariants_passed"]
    assert chain.verify() == (True, None)
    bad = replace(pipeline.evaluate(applicant, docs), decision=Decision.APPROVE)
    failures = build_trace(bad, pipeline.bundle, settings)["audit_checks"]["failures"]
    assert "hard_reject_overridden" in failures
