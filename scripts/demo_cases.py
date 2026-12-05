import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from trustchain.audit.hashchain import AuditChain
from trustchain.data.synthetic_docs import load_documents_jsonl
from trustchain.decision.policy import Decision
from trustchain.pipeline import DecisionPipeline


def main() -> None:
    pipeline = DecisionPipeline.from_project(ROOT)
    samples = ROOT / "data/samples"
    data = pd.read_csv(samples / "applicants_sample.csv")
    documents = load_documents_jsonl(samples / "documents_sample.jsonl")
    cases = {}
    for applicant in data.to_dict("records"):
        docs = documents[applicant["applicant_id"]]
        result = pipeline.evaluate(applicant, docs)
        if result.decision == Decision.APPROVE:
            cases.setdefault("Clean application", (applicant, docs, Decision.APPROVE))
        if result.decision == Decision.REFER_TO_HUMAN and result.conflicts and all(
            check.passed for check in result.assessment.policy_checks
        ):
            cases.setdefault("Conflicting evidence", (applicant, docs, Decision.REFER_TO_HUMAN))
        if len(cases) == 2:
            break
    applicant, docs, _ = cases["Clean application"]
    cases["DTI policy violation"] = ({**applicant, "dti_ratio": 0.75}, docs, Decision.REJECT)

    with TemporaryDirectory() as directory:
        chain = AuditChain(Path(directory) / "decisions.jsonl")
        for label, (applicant, docs, expected) in cases.items():
            trace = pipeline.evaluate_and_record(applicant, docs, chain)
            if trace["decision"] != expected:
                raise RuntimeError(f"Unexpected decision for {label}")
            print(f"{label}: {trace['decision']}")
        if len(cases) != 3 or chain.verify() != (True, None):
            raise RuntimeError("Demo cases or audit records are incomplete")

        rows = chain.path.read_text(encoding="utf-8").splitlines()
        trace = json.loads(rows[0])
        trace["decision"] = Decision.REJECT
        rows[0] = json.dumps(trace)
        chain.path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        if chain.verify() != (False, 0):
            raise RuntimeError("Expected the first audit record to fail verification")
        print("Audit tampering: detected")


if __name__ == "__main__":
    main()
