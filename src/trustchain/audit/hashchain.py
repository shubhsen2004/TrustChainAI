import hashlib
import json
from pathlib import Path

from filelock import FileLock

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
        self.lock = FileLock(str(self.path.resolve()) + ".lock")

    def append(self, record: dict) -> dict:
        with self.lock:
            entries, broken_at = self._verified_entries()
            if broken_at is not None:
                raise ValueError(f"Audit chain is broken at record {broken_at}")
            prev_hash = entries[-1]["hash"] if entries else GENESIS
            body = {k: v for k, v in record.items() if k != "hash"}
            body["prev_hash"] = prev_hash
            entry = {**body, "hash": chain_hash(body, prev_hash)}
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, default=str) + "\n")
            return entry

    def verify(self) -> tuple[bool, int | None]:
        """Return (is_valid, index_of_first_broken_record)."""
        with self.lock:
            _, broken_at = self._verified_entries()
        return broken_at is None, broken_at

    def _verified_entries(self) -> tuple[list[dict], int | None]:
        entries = []
        prev_hash = GENESIS
        with self.path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    return entries, len(entries)
                if not isinstance(entry, dict) or entry.get("prev_hash") != prev_hash:
                    return entries, len(entries)
                body = {k: v for k, v in entry.items() if k != "hash"}
                if chain_hash(body, prev_hash) != entry.get("hash"):
                    return entries, len(entries)
                entries.append(entry)
                prev_hash = entry["hash"]
        return entries, None

    def records(self) -> list[dict]:
        with self.lock:
            entries, broken_at = self._verified_entries()
        if broken_at is not None:
            raise ValueError(f"Audit chain is broken at record {broken_at}")
        return entries
