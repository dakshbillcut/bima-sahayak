"""Top-up and super top-up products among the parsed specs.

``data/reference/cover_types.csv`` lists the products whose own text makes
them top-ups (review finding D1, 28 Nov 2026), each with its page and a
verbatim quote from the parsed text. ``scripts/review_rd_evidence.py`` finds
the candidates (a top-up name, or "super top-up" in the text); the type and
deductible basis were read by hand from the quoted sentence.

A parsed product spec has no deductible (it is a schedule value), so typing a
spec changes no number by itself. ``bima.personal.policy.effective_spec``
writes the type when a user's schedule supplies the deductible, and the engine
then takes the deductible before the sum insured.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from ..schemas.build import sourced
from ..schemas.provenance import Sourced

TABLE = Path(__file__).resolve().parents[3] / "data" / "reference" / "cover_types.csv"


@lru_cache(maxsize=1)
def _rows() -> dict[str, dict]:
    with TABLE.open(encoding="utf-8") as f:
        return {r["doc_id"]: r for r in csv.DictReader(f)}


def cover_type_for(doc_id: str | None) -> Sourced | None:
    """The product's cover type with its evidence, or None when not listed."""
    row = _rows().get(doc_id or "")
    if row is None:
        return None
    return sourced(row["cover_type"], doc_id=row["doc_id"], page=int(row["page"]),
                   clause_id="cover_type", quote=row["quote"],
                   extractor="reference:cover_types.csv")
