"""Phase 2: train the risk model, calibrate it, and export artifacts.

Run from the project root:
    python scripts/train.py
    python scripts/train.py --model xgboost --calibration isotonic

Reads  data/synthetic/applicants.csv
Writes artifacts/model/risk_bundle.joblib, metrics.json
       artifacts/reports/reliability_diagram.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from trustchain.metrics.calibration_metrics import plot_reliability  # noqa: E402
from trustchain.models.risk_model import save_bundle, train_and_calibrate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="TrustChain Phase 2 training")
    parser.add_argument("--data", default=str(ROOT / "data" / "synthetic" / "applicants.csv"))
    parser.add_argument("--model", default="xgboost", choices=["xgboost", "hgb", "logreg"])
    parser.add_argument("--calibration", default="isotonic", choices=["platt", "isotonic"])
    parser.add_argument("--out-dir", default=str(ROOT / "artifacts" / "model"))
    parser.add_argument("--report-dir", default=str(ROOT / "artifacts" / "reports"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    df = pd.read_csv(args.data, parse_dates=["issue_date"])
    print(f"Loaded {len(df)} applicants from {args.data}")

    result = train_and_calibrate(df, kind=args.model, method=args.calibration, seed=args.seed)
    print("Split sizes:", result["sizes"])

    print("\nTest-set metrics (lower Brier and ECE is better):")
    print(pd.DataFrame(result["metrics"]).T[["auc", "brier", "ece"]].to_string())

    path = save_bundle(result, args.out_dir)
    Path(args.report_dir).mkdir(parents=True, exist_ok=True)
    plot_reliability(
        result["test_probs"], result["y_test"], str(Path(args.report_dir) / "reliability_diagram.png")
    )
    print(f"\nSaved model bundle: {path}")
    print(f"Saved reliability diagram in: {args.report_dir}")


if __name__ == "__main__":
    main()
