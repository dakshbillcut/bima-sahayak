"""``premium``: the user's own quote, or a premium printed in the insurer's table.

ADVISOR.md section 4.2. A printed premium is used only when exactly one
printed cell matches the policy's UIN, the eldest member's age, the sum
insured and the members (a family-composition column such as "2A 1C", or an
individual table for a household of one). Several matching cells (different
plans, city tiers or deductibles) are not chosen between: the premium is then
"not available" and says why. Never from a quote engine (B5, Track B).

On 27 Nov 2026 the printed tables (``data/premiums``, 17,304 cells) cover 11
HDFC ERGO products, none of which is among the 110 candidates, so in practice
every premium is the user's quote or "premium not available".
"""
from __future__ import annotations

import csv
from decimal import Decimal
from functools import lru_cache

from ..household.profile import NeedsProfile
from ..schemas.policy_spec import PolicySpec

NOT_AVAILABLE = "premium not available"


@lru_cache(maxsize=1)
def uins_with_tables() -> frozenset[str]:
    """UINs that have at least one printed table (read once; the cells file is large)."""
    from ..advisor_data import PREMIUMS
    path = PREMIUMS / "tables.csv"
    if not path.exists():
        return frozenset()
    with path.open(encoding="utf-8") as fh:
        return frozenset(r["uin"] for r in csv.DictReader(fh) if r.get("uin"))


def composition(profile: NeedsProfile) -> str:
    members = profile.members.value or []
    adults = sum(1 for m in members if m.age >= 18)
    children = len(members) - adults
    return f"{adults}A" + (f" {children}C" if children else "")


def premium(spec: PolicySpec, profile: NeedsProfile) -> dict:
    quotes = profile.premiums.value if profile.premiums.given else {}
    if spec.doc_id in (quotes or {}):
        return {"known": True, "amount": float(Decimal(quotes[spec.doc_id])),
                "source": "you told us", "label": None, "tax_basis": "as you typed it",
                "citation": None, "reason": None}
    members = profile.members.value or []
    si = profile.sum_insured.value if profile.sum_insured.given else None
    if not spec.uin or not members or si is None:
        return _none("no UIN, members or sum insured to match a printed table")
    if spec.uin not in uins_with_tables():
        return _none("no printed premium table has been collected for this product; type "
                     "your own quote from the insurer")
    from ..advisor_data import premium_rows
    rows, _ = premium_rows(uin=spec.uin, age=max(m.age for m in members),
                           sum_insured=int(si))
    comp = composition(profile)
    rows = [r for r in rows if (r["members"] or "").replace(" ", "") == comp.replace(" ", "")
            or (r["members"] is None and len(members) == 1)]
    if not rows:
        return _none("no printed premium table for this product matches your household; "
                     "type your own quote from the insurer")
    if len({r["premium"] for r in rows}) > 1:
        return _none(f"{len(rows)} printed premiums match (different plans, city tiers or "
                     f"deductibles); type the one you were quoted")
    r = rows[0]
    return {"known": True, "amount": float(r["premium"]), "source": "printed table",
            "label": r["label"], "tax_basis": r["tax_basis"],
            "citation": {"file": r["file"], "page": r["page"], "source_url": r["source_url"],
                         "table_id": r["table_id"], "age_band": r["age_band"],
                         "column": r["column"]},
            "reason": None}


def _none(reason: str) -> dict:
    return {"known": False, "amount": None, "source": NOT_AVAILABLE, "label": None,
            "tax_basis": None, "citation": None, "reason": reason}
