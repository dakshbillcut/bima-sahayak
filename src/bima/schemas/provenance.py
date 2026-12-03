"""Provenance wrapper.

Every extracted value in a PolicySpec must be traceable to the clause and page
it came from. Untraceable numbers are the failure mode this project exists to
eliminate, so provenance is enforced by the type system rather than by
convention: you cannot construct a Sourced value without saying where it came
from.
"""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class Evidence(BaseModel):
    """Where a value was found in the source document."""

    doc_id: str = Field(..., description="Stable id of the source PDF (sha256 prefix)")
    page: int = Field(..., ge=1, description="1-indexed page number")
    clause_id: str | None = Field(
        None, description="Clause/section number as printed, e.g. '4.1.a' or 'Excl01'"
    )
    quote: str = Field(
        ..., min_length=1, description="Verbatim span supporting the value"
    )
    bbox: tuple[float, float, float, float] | None = Field(
        None, description="(x0, top, x1, bottom) in PDF points, if layout-aware"
    )

    model_config = {"frozen": True}


class Sourced(BaseModel, Generic[T]):
    """A value plus the evidence for it, plus how confident the extractor was."""

    value: T
    evidence: list[Evidence] = Field(default_factory=list)
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    extractor: str | None = Field(
        None, description="Which method produced this, e.g. 'regex', 'qwen2.5-vl-7b-lora'"
    )

    @model_validator(mode="after")
    def _require_evidence_for_present_values(self) -> Sourced[T]:
        if self.value is not None and not self.evidence:
            raise ValueError(
                "a present value must carry at least one Evidence span; "
                "use value=None to record 'not found in document'"
            )
        return self

    @property
    def is_missing(self) -> bool:
        """True when the document genuinely does not state this.

        Distinguishing 'absent from the policy' from 'we failed to find it' is
        the same NotMentioned distinction ContractNLI models, and it is the
        distinction insurers exploit when they deny on unstated grounds.
        """
        return self.value is None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        pages = ",".join(str(e.page) for e in self.evidence)
        return f"Sourced({self.value!r} @p{pages})"


def missing(reason: str = "not stated in document") -> Sourced[None]:
    """Explicit 'the document does not say' marker."""
    return Sourced[None](value=None, evidence=[], confidence=1.0, extractor=reason)
