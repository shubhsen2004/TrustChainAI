"""Create a small sample of the generated data for the repo and for deployment."""
import json
from pathlib import Path

import pandas as pd

SRC = Path("data/synthetic")
DST = Path("data/samples")
DST.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(SRC / "applicants.csv")
sample = df.groupby("split", group_keys=False).sample(n=250, random_state=42)
sample = sample.sort_values("issue_date")
sample.to_csv(DST / "applicants_sample.csv", index=False)

keep_ids = set(sample["applicant_id"])
with (SRC / "documents.jsonl").open(encoding="utf-8") as fin, (
    DST / "documents_sample.jsonl"
).open("w", encoding="utf-8") as fout:
    for line in fin:
        if json.loads(line)["applicant_id"] in keep_ids:
            fout.write(line)

print(f"Sample saved: {len(sample)} applicants in {DST}")