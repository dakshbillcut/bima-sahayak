"""The advisor's candidate policies: the 110 standalone hospitalisation products.

Membership is ``bima.library.is_standalone`` (the app's single answer to
which specs are offered). The list is Track B's spec check (``results/spec_product_lines.json``,
``category == "hospitalisation"``; HEADLINE N-SPEC-1, agent-judged, 18 Nov
2026). Personal accident, out-patient-only, add-ons, narrow covers and the
home-and-health package are never offered as health policies. The readable
product name comes from the same file (the specs' own ``product_name`` is a
file stem).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path

from .. import library
from ..schemas.policy_spec import PolicySpec

ROOT = Path(__file__).resolve().parents[3]
PRODUCT_LINES = ROOT / "results" / "spec_product_lines.json"
SPECS = ROOT / "data" / "policy_specs" / "wordings"
CATEGORY = "hospitalisation"


@dataclass(frozen=True)
class Candidate:
    doc_id: str
    spec_file: str          # file name under data/policy_specs/wordings/
    insurer: str
    product: str            # readable name
    uin: str | None

    @property
    def spec_key(self) -> str:
        """The key ``portability_terms.json`` uses."""
        return f"data/policy_specs/wordings/{self.spec_file}"

    def as_dict(self) -> dict:
        return {"doc_id": self.doc_id, "insurer": self.insurer, "product": self.product,
                "uin": self.uin}


@lru_cache(maxsize=1)
def candidates() -> tuple[Candidate, ...]:
    rows = json.loads(PRODUCT_LINES.read_text(encoding="utf-8"))["rows"]
    out = [Candidate(r["doc_id"], r["spec"], r["insurer"], r.get("product") or r["spec"],
                     r.get("uin") or None)
           for r in rows if library.is_standalone(r["doc_id"])]
    return tuple(sorted(out, key=lambda c: (c.product.lower(), c.doc_id)))


@cache
def load(doc_id: str) -> PolicySpec:
    c = by_doc_id()[doc_id]
    return PolicySpec.model_validate_json((SPECS / c.spec_file).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def by_doc_id() -> dict[str, Candidate]:
    return {c.doc_id: c for c in candidates()}


def provenance() -> dict:
    """Where the list came from, for every report."""
    meta = json.loads(PRODUCT_LINES.read_text(encoding="utf-8"))
    return {"file": "results/spec_product_lines.json", "category": CATEGORY,
            "n": len(candidates()), "judged_by": meta.get("judged_by"),
            "headline": "N-SPEC-1"}
