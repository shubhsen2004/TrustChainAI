from collections.abc import Iterable

from trustchain.data.synthetic_docs import REQUIRED_DOCS
from trustchain.schemas import Evidence


def detect_missing(evidence: Iterable[Evidence]) -> list[str]:
    income_sources = {claim.source for claim in evidence if claim.field == "monthly_income"}
    return [source for source in REQUIRED_DOCS if source not in income_sources]
