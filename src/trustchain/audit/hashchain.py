import hashlib
import json
from pathlib import Path

GENESIS = "0" * 64


def chain_hash(record: dict, prev_hash: str) -> str:
    payload = json.dumps(record, sort_keys=True, default=str) + prev_hash
    return hashlib.sha256(payload.encode()).hexdigest()


class AuditChain:
    """Append-only, tamper-evident decision log stored as JSON lines."""

    def __init__(self, path: str = "artifacts/audit_log/chain.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def _read_all(self) -> list[dict]:
        with self.path.open() as f:
            return [json.loads(line) for line in f if line.strip()]

    def append(self, record: dict) -> dict:
        entries = self._read_all()
        prev_hash = entries[-1]["hash"] if entries else GENESIS
        record = {**record, "prev_hash": prev_hash}
        record["hash"] = chain_hash({k: v for k, v in record.items() if k != "hash"}, prev_hash)
        with self.path.open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")
        return record

    def verify(self) -> tuple[bool, int | None]:
        """Return (is_valid, index_of_first_broken_record)."""
        prev_hash = GENESIS
        for i, rec in enumerate(self._read_all()):
            body = {k: v for k, v in rec.items() if k != "hash"}
            if rec["prev_hash"] != prev_hash or chain_hash(body, prev_hash) != rec["hash"]:
                return False, i
            prev_hash = rec["hash"]
        return True, None
