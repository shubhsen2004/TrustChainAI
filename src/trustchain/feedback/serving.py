import hashlib
import json
from functools import lru_cache
from math import isfinite

from trustchain.feedback.recalibrate import fit_rolling_calibrator


class ServingCalibration:
    """Rebuild live calibration from verified, model-matched repayment events."""

    def __init__(self, bundle: dict, min_samples: int = 100):
        if isinstance(min_samples, bool) or not isinstance(min_samples, int) or min_samples < 2:
            raise ValueError("feedback.min_samples must be an integer of at least 2")
        self.bundle = bundle
        self.min_samples = min_samples
        self._fit = lru_cache(maxsize=1)(self._fit_samples)

    def _fit_samples(self, samples: tuple):
        return fit_rolling_calibrator(
            [sample[1] for sample in samples], [sample[2] for sample in samples], self.min_samples,
        )

    def resolve(self, records: list[dict]) -> tuple[dict, dict]:
        decisions = {}
        outcomes = {}
        for entry in records:
            decision_id = entry.get("decision_id")
            if "decision" in entry:
                decisions[decision_id] = entry
            elif entry.get("event") == "outcome" and decision_id in decisions:
                outcomes.setdefault(decision_id, set()).add(entry.get("default"))
        samples = []
        for decision_id, values in outcomes.items():
            model = decisions[decision_id].get("model", {})
            score = model.get("raw_pd")
            if (len(values) != 1 or not values.issubset({0, 1})
                    or model.get("base_model_version") != self.bundle["base_model_version"]
                    or not isinstance(score, (int, float)) or not isfinite(score) or not 0 <= score <= 1):
                continue
            samples.append((decision_id, score, next(iter(values))))
        samples = tuple(sorted(samples))
        calibrator = self._fit(samples)
        bundle = dict(self.bundle)
        if calibrator is not None:
            version = hashlib.sha256(json.dumps(
                [self.bundle["base_model_version"], samples], separators=(",", ":"),
            ).encode()).hexdigest()
            bundle.update(calibrator=calibrator, method="platt", calibration_version=version)
        status = {
            "active": calibrator is not None,
            "eligible_outcomes": len(samples),
            "min_samples": self.min_samples,
            "outcome_classes": len({sample[2] for sample in samples}),
            "base_model_version": bundle["base_model_version"],
            "calibration_version": bundle["calibration_version"],
            "method": bundle["method"],
        }
        return bundle, status
