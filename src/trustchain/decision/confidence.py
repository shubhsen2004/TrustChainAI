from collections.abc import Iterable
from dataclasses import dataclass

from trustchain.evidence.conflict import Conflict


@dataclass(frozen=True)
class Confidence:
    base: float
    conflict_penalty: float
    missing_penalty: float
    final: float


def compose_confidence(
    pd: float,
    conflicts: Iterable[Conflict],
    missing_count: int,
    *,
    conflict_penalty_weight: float,
    missing_penalty_per_item: float,
) -> Confidence:
    if not 0 <= pd <= 1:
        raise ValueError("Probability of default must be between zero and one")
    base = max(pd, 1 - pd)
    strongest = max((conflict.severity for conflict in conflicts), default=0.0)
    conflict_penalty = strongest * conflict_penalty_weight
    missing_penalty = missing_count * missing_penalty_per_item
    return Confidence(base, conflict_penalty, missing_penalty, max(0.0, base - conflict_penalty - missing_penalty))
