"""Phase 1 pipeline: applicants + synthetic documents + ground truth.

Run from the project root:
    python scripts/generate_data.py
    python scripts/generate_data.py --source lending_club --raw-path data/raw/accepted_2007_to_2018Q4.csv --n 30000

Outputs (in --out-dir, default data/synthetic):
    applicants.csv      applicant features + ground-truth flags + train/test split
    documents.jsonl     one line per applicant with all generated documents
    data_report.json    summary statistics for the README and the pitch
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from trustchain.data.loader import load_applicants  # noqa: E402
from trustchain.data.synthetic_docs import (  # noqa: E402
    generate_documents,
    noise_from_config,
    save_documents_jsonl,
)


def read_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        import yaml
    except ImportError:
        print("PyYAML not installed, using default config values.")
        return {}
    with path.open() as f:
        return yaml.safe_load(f) or {}


def build_report(df: pd.DataFrame, source: str, n_docs: int) -> dict:
    return {
        "source": source,
        "n_applicants": int(len(df)),
        "n_documents": int(n_docs),
        "default_rate": round(float(df["default"].mean()), 4),
        "split_counts": {k: int(v) for k, v in df["split"].value_counts().items()},
        "default_rate_by_split": {
            k: round(float(v), 4) for k, v in df.groupby("split")["default"].mean().items()
        },
        "date_range": [
            str(df["issue_date"].min().date()),
            str(df["issue_date"].max().date()),
        ],
        "ground_truth_rates": {
            "income_conflict": round(float(df["has_income_conflict"].mean()), 4),
            "address_conflict": round(float(df["has_address_conflict"].mean()), 4),
            "employer_conflict": round(float(df["has_employer_conflict"].mean()), 4),
            "stale_document": round(float(df["has_stale_doc"].mean()), 4),
            "any_missing_document": round(float((df["n_missing"] > 0).mean()), 4),
            "kyc_not_verified": round(float((~df["kyc_verified"]).mean()), 4),
            "under_age": round(float((df["age"] < 21).mean()), 4),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="TrustChain Phase 1 data generation")
    parser.add_argument("--source", default="auto", choices=["auto", "lending_club", "synthetic"])
    parser.add_argument("--raw-path", default=None, help="Path to Lending Club CSV")
    parser.add_argument("--n", type=int, default=20000, help="Number of applicants")
    parser.add_argument("--nrows", type=int, default=None, help="Read only first N rows of raw CSV")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--config", default=str(ROOT / "configs" / "config.yaml"))
    parser.add_argument("--out-dir", default=str(ROOT / "data" / "synthetic"))
    args = parser.parse_args()

    cfg = read_config(Path(args.config))
    data_cfg = cfg.get("data", {})
    train_end = pd.Timestamp(data_cfg.get("train_end_date", "2016-12-31"))

    print("Step 1/4: loading applicants...")
    df, source = load_applicants(
        source=args.source, raw_path=args.raw_path, n=args.n, seed=args.seed, nrows=args.nrows
    )
    print(f"  source={source}, applicants={len(df)}")

    print("Step 2/4: generating documents with controlled noise...")
    noise = noise_from_config(data_cfg)
    docs, truth = generate_documents(df, noise=noise, seed=args.seed)
    df = df.merge(truth, on="applicant_id", how="left")

    print("Step 3/4: assigning time-based train/test split...")
    df["split"] = np.where(df["issue_date"] <= train_end, "train", "test")

    print("Step 4/4: saving outputs...")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "applicants.csv", index=False)
    save_documents_jsonl(docs, out_dir / "documents.jsonl")
    n_docs = sum(len(v) for v in docs.values())
    report = build_report(df, source, n_docs)
    (out_dir / "data_report.json").write_text(json.dumps(report, indent=2))

    print(json.dumps(report, indent=2))
    print(f"\nDone. Files saved in: {out_dir}")


if __name__ == "__main__":
    main()
