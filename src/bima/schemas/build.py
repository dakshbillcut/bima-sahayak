"""Helpers for constructing Sourced values.

Provenance is mandatory by design, which makes hand-building a PolicySpec
verbose. These helpers keep that verbosity to one call per field without
weakening the guarantee: you still have to name a page and quote a span.
"""
from __future__ import annotations

from typing import Any

from .provenance import Evidence, Sourced


def sourced(
    value: Any,
    *,
    doc_id: str = "unknown",
    page: int = 1,
    quote: str = "",
    clause_id: str | None = None,
    confidence: float = 1.0,
    extractor: str | None = None,
) -> Sourced:
    """Wrap a value with a single evidence span.

    ``quote`` defaults to a placeholder derived from the value so that test
    fixtures stay short; real extractors must pass the verbatim span.
    """
    if value is None:
        return Sourced(value=None, evidence=[], confidence=confidence, extractor=extractor)
    return Sourced(
        value=value,
        evidence=[
            Evidence(
                doc_id=doc_id,
                page=page,
                clause_id=clause_id,
                quote=quote or f"<span for {value!r}>",
            )
        ],
        confidence=confidence,
        extractor=extractor,
    )


def absent(reason: str = "not stated in document") -> Sourced:
    """Record that the document genuinely does not state this.

    Distinct from an extraction failure, and distinct from a default value.
    Insurers deny on grounds a policy does not contain, so 'the policy is
    silent' has to be representable.
    """
    return Sourced(value=None, evidence=[], confidence=1.0, extractor=reason)
