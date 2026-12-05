from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations

from trustchain.schemas import Evidence


CONFLICT_TYPES = {
    "monthly_income": "income_mismatch",
    "city": "address_mismatch",
    "employer": "employer_mismatch",
}


@dataclass(frozen=True)
class Conflict:
    between: tuple[str, str]
    type: str
    severity: float


def compare_claims(left: Evidence, right: Evidence) -> Conflict | None:
    if left.field != right.field or left.field not in CONFLICT_TYPES:
        return None
    if left.source == right.source:
        return None
    if left.field == "monthly_income":
        high = max(left.value, right.value)
        severity = abs(left.value - right.value) / high if high else 0.0
        if severity < 0.15:
            return None
    else:
        left_text = " ".join(left.value.casefold().split())
        right_text = " ".join(right.value.casefold().split())
        if left_text == right_text:
            return None
        severity = 1.0
    return Conflict((left.id, right.id), CONFLICT_TYPES[left.field], severity)


def comparable_pairs(evidence: Iterable[Evidence]) -> Iterable[tuple[Evidence, Evidence]]:
    claims = [claim for claim in evidence if claim.field in CONFLICT_TYPES]
    for left, right in combinations(claims, 2):
        if left.field == right.field and left.source != right.source:
            yield left, right


def detect_conflicts(evidence: Iterable[Evidence]) -> list[Conflict]:
    return [
        conflict
        for left, right in comparable_pairs(evidence)
        if (conflict := compare_claims(left, right)) is not None
    ]
