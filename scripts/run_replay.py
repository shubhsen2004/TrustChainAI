import argparse
from dataclasses import asdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from trustchain.feedback.replay import replay_calibration
from trustchain.models.risk_model import add_features, load_bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay delayed loan outcomes")
    parser.add_argument("--data", type=Path, default=ROOT / "data/synthetic/applicants.csv")
    parser.add_argument("--bundle", type=Path, default=ROOT / "artifacts/model/risk_bundle.joblib")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/reports/replay.csv")
    parser.add_argument("--delay-days", type=int, default=90)
    args = parser.parse_args()

    data = pd.read_csv(args.data, parse_dates=["issue_date"]).query('split == "test"').copy()
    if data.empty:
        parser.error("Replay requires held-out test applicants")
    bundle = load_bundle(args.bundle)
    data["raw_pd"] = bundle["model"].predict_proba(add_features(data)[bundle["features"]])[:, 1]
    data["baseline_pd"] = bundle["calibrator"].predict(data["raw_pd"])
    data["outcome_date"] = data["issue_date"] + pd.Timedelta(days=args.delay_days)
    report = pd.DataFrame(asdict(month) for month in replay_calibration(data))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(args.output, index=False)
    print(report.to_string(index=False))


if __name__ == "__main__":
    main()
