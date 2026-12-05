import json

from trustchain.audit.hashchain import AuditChain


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
