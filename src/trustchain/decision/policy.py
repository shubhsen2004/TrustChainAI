from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Mapping


class Decision(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REFER_TO_HUMAN = "REFER_TO_HUMAN"


@dataclass(frozen=True)
class PolicyCheck:
    rule: str
    passed: bool
    action: Decision | None


def _numeric_check(value: object, predicate, on_fail: Decision) -> Decision | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        return Decision.REFER_TO_HUMAN
    return None if predicate(value) else on_fail


def evaluate_policy(
    applicant: Mapping[str, object], kyc_verified: bool, rules: list[dict],
) -> tuple[PolicyCheck, ...]:
    checks = []
    for rule in rules:
        rule_id = rule["id"]
        on_fail = Decision(rule["on_fail"])
        if on_fail == Decision.APPROVE:
            raise ValueError(f"Invalid failure action for {rule_id}")
        if rule_id == "DTI_CAP":
            action = _numeric_check(applicant.get("dti_ratio"), lambda dti: 0 <= dti <= rule["max_dti"], on_fail)
        elif rule_id == "MIN_AGE":
            action = _numeric_check(applicant.get("age"), lambda age: age >= rule["min_age"], on_fail)
        elif rule_id == "KYC_REQUIRED":
            action = None if kyc_verified else on_fail
        else:
            raise ValueError(f"Unknown policy rule: {rule_id}")
        checks.append(PolicyCheck(rule_id, action is None, action))
    return tuple(checks)
