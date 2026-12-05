from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Evidence:
    id: str
    field: str
    value: str | float | bool
    document_id: str
    source: str
    reliability: float
    timestamp: date | None
    extraction_method: str = "regex"
