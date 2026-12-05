import json
import logging
import math
from collections.abc import Callable, Iterable
from datetime import date

from trustchain.data.synthetic_docs import SOURCE_RELIABILITY
from trustchain.schemas import Evidence

from .regex_fallback import LABELS, extract_fields


logger = logging.getLogger(__name__)


def _valid(field: str, value: object) -> bool:
    if field == "monthly_income":
        return type(value) in (int, float) and math.isfinite(value) and value >= 0
    if field == "kyc_verified":
        return isinstance(value, bool)
    return isinstance(value, str) and bool(value.strip())


def extract_evidence(
    documents: Iterable[dict],
    llm: Callable[[str, str], str] | None = None,
) -> list[Evidence]:
    """The optional LLM adapter receives the source and text, and returns JSON fields in monthly units."""
    evidence = []
    for document in documents:
        source = document["doc_type"]
        if source not in LABELS:
            continue
        text = document.get("text", "")
        fields = extract_fields(source, text)
        llm_fields = set()
        missing_fields = set(LABELS[source].values()) - fields.keys()
        if llm is not None and missing_fields and source != "kyc" and text.strip():
            try:
                parsed = json.loads(llm(source, text))
                if isinstance(parsed, dict):
                    for field in sorted(missing_fields):
                        if _valid(field, parsed.get(field)):
                            fields[field] = parsed[field]
                            llm_fields.add(field)
            except Exception:
                logger.warning("LLM evidence extraction failed for %s. Using regex fields.", source)

        document_id = document["doc_id"]
        timestamp = document.get("doc_date")
        reliability = document.get("source_reliability", SOURCE_RELIABILITY[source])
        for field, value in fields.items():
            evidence.append(Evidence(
                id=f"{document_id}:{field}",
                field=field,
                value=value,
                document_id=document_id,
                source=source,
                reliability=reliability,
                timestamp=date.fromisoformat(timestamp) if timestamp else None,
                extraction_method="llm" if field in llm_fields else "regex",
            ))
    return evidence
