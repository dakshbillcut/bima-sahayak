"""PersonalPolicy: a product's rules plus one customer's own values.

A ``PolicySpec`` parsed from a wording is a product template. It says "room
rent up to 1% of the sum insured" and then says "see your schedule" for the
sum insured. The schedule, renewal notice or e-card carries the rest: sum
insured, cumulative bonus, deductible, the co-pay chosen, the dates, the
members and what they declared.

``PersonalPolicy`` wraps the spec with those values. Two rules, both from the
November plan (section 1.2, rule 2):

1. **Every personal value says where it came from.** ``Provided.source`` is
   ``schedule`` (with the page), ``user``, or ``not_provided``. The screen
   prints that next to the value.
2. **Nothing is assumed silently.** A value that is ``not_provided`` stays
   that way here. ``bima.personal.estimate`` decides what to do without it,
   states the assumption, and computes the estimate both ways.

``effective_spec`` is the only place personal values enter the engine's
input. With no personal value provided it returns a spec equal to the base
one, which is what makes "the personal estimate differs from the generic one
only when a personal field differs" true by construction rather than by luck.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

from .. import library
from ..reference.cover_types import cover_type_for
from ..schemas.policy_spec import CoPay, Limit, LimitBasis, Money, PolicySpec
from ..schemas.provenance import Evidence, Sourced

ROOT = Path(__file__).resolve().parents[3]
LIBRARY = ROOT / "data" / "policy_specs" / "wordings"

T = TypeVar("T")

Source = Literal["schedule", "user", "not_provided"]


class Provided(BaseModel, Generic[T]):
    """One personal value and where it came from."""

    value: T | None = None
    source: Source = "not_provided"
    page: int | None = None
    quote: str | None = None

    @property
    def given(self) -> bool:
        return self.source != "not_provided" and self.value is not None

    @property
    def label(self) -> str:
        """The words shown on screen next to the value."""
        if not self.given:
            return "not provided"
        if self.source == "schedule":
            return (f"from your schedule, page {self.page}" if self.page
                    else "from your schedule")
        return "you told us"


def from_user(value) -> Provided:
    return Provided(value=value, source="user") if value is not None else Provided()


def from_schedule(value, page: int | None, quote: str | None) -> Provided:
    return Provided(value=value, source="schedule", page=page, quote=quote)


class Member(BaseModel):
    name: str | None = None
    age: int | None = Field(None, ge=0, le=120)
    relation: str | None = None


class PersonalPolicy(BaseModel):
    """The product's rules and this customer's values."""

    spec: PolicySpec
    policy_number: Provided[str] = Provided()
    sum_insured: Provided[Decimal] = Provided()
    #: Rupees, as schedules print it. Converted to a percent for the engine.
    cumulative_bonus: Provided[Decimal] = Provided()
    deductible: Provided[Decimal] = Provided()
    co_pay_pct: Provided[Decimal] = Provided()
    #: Rupees per day, when the schedule or the user states a figure.
    room_limit_per_day: Provided[Decimal] = Provided()
    room_category: Provided[str] = Provided()
    policy_start: Provided[date] = Provided()
    policy_end: Provided[date] = Provided()
    #: Start of continuous coverage: what waiting periods count from.
    continuous_since: Provided[date] = Provided()
    members: Provided[list[Member]] = Provided()
    declared_conditions: Provided[list[str]] = Provided()
    claims_paid_this_year: Provided[Decimal] = Provided()
    maternity_benefit: Provided[bool] = Provided()

    #: Fields that can change an estimate, in the order they are asked for.
    ESTIMATE_FIELDS: tuple[str, ...] = (
        "sum_insured", "cumulative_bonus", "deductible", "co_pay_pct",
        "room_limit_per_day", "continuous_since", "members",
        "declared_conditions", "claims_paid_this_year")

    def field_table(self) -> list[dict]:
        """Every personal field with its value and source, for the screen."""
        rows = []
        for name in ("policy_number", "sum_insured", "cumulative_bonus",
                     "deductible", "co_pay_pct", "room_limit_per_day",
                     "room_category", "policy_start", "policy_end",
                     "continuous_since", "members", "declared_conditions",
                     "claims_paid_this_year", "maternity_benefit"):
            p: Provided = getattr(self, name)
            rows.append({
                "field": name, "value": _plain(p.value) if p.given else None,
                "source": p.source if p.given else "not_provided",
                "source_label": p.label, "page": p.page if p.given else None,
                "quote": p.quote if p.given else None,
                "affects_estimate": name in self.ESTIMATE_FIELDS,
            })
        return rows

    def missing_for_estimate(self) -> list[str]:
        return [n for n in self.ESTIMATE_FIELDS if not getattr(self, n).given]

    @property
    def inception(self) -> date | None:
        """What waiting periods run from: continuous cover if known, else the
        start of this policy period. None when neither was given."""
        if self.continuous_since.given:
            return self.continuous_since.value
        if self.policy_start.given:
            return self.policy_start.value
        return None


def _plain(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, list):
        return [v.model_dump() if isinstance(v, BaseModel) else v for v in value]
    return value


def _evidence(p: Provided, what: str) -> list[Evidence]:
    doc = "your-schedule" if p.source == "schedule" else "told-by-user"
    return [Evidence(doc_id=doc, page=p.page or 1,
                     clause_id="Schedule" if p.source == "schedule" else "You told us",
                     quote=p.quote or f"{what}: {p.value}")]


def effective_spec(pp: PersonalPolicy) -> PolicySpec:
    """The base spec with each *provided* personal value written over it.

    A value that was not provided changes nothing here. In particular the
    parsed library's assumed sum insured (Rs 5,00,000 at confidence 0) is left
    in place; ``bima.personal.estimate`` reports it as an assumption.
    """
    spec = pp.spec.model_copy(deep=True)

    if pp.sum_insured.given:
        spec.sum_insured = Sourced(
            value=Money(amount=pp.sum_insured.value),
            evidence=_evidence(pp.sum_insured, "Sum insured"),
            extractor=pp.sum_insured.source)

    if pp.cumulative_bonus.given:
        si = (spec.sum_insured.value.amount
              if not spec.sum_insured.is_missing else None)
        if si:
            pct = (pp.cumulative_bonus.value * Decimal(100) / si)
            spec.cumulative_bonus_pct = Sourced(
                value=pct, evidence=_evidence(pp.cumulative_bonus, "Cumulative bonus"),
                extractor=pp.cumulative_bonus.source)

    if pp.deductible.given:
        spec.deductible = Sourced(
            value=Money(amount=pp.deductible.value),
            evidence=_evidence(pp.deductible, "Deductible"),
            extractor=pp.deductible.source)
        # A top-up takes its deductible before the sum insured (review D1).
        # Written only with a schedule deductible, so a spec with none stays
        # equal to the base one.
        if spec.cover_type.is_missing:
            typed = cover_type_for(spec.doc_id)
            if typed is not None:
                spec.cover_type = typed

    if pp.co_pay_pct.given and pp.co_pay_pct.value > 0:
        # A co-pay printed on the schedule is one the customer chose; it
        # applies to every claim. "Nil" on a schedule is different: it says no
        # voluntary co-pay was chosen, and does not cancel a co-pay the
        # wording imposes (for example above an age), so that rule stays.
        # Where the wording has its own co-pay as well, the engine can hold
        # only one; the schedule's is used and the estimate flags it.
        spec.co_pay = Sourced(
            value=CoPay(percent=pp.co_pay_pct.value, applies_when="always"),
            evidence=_evidence(pp.co_pay_pct, "Co-payment"),
            extractor=pp.co_pay_pct.source)

    if pp.room_limit_per_day.given:
        spec.room_rent.normal_room = Sourced(
            value=Limit(basis=LimitBasis.ABSOLUTE,
                        amount=pp.room_limit_per_day.value, per="day"),
            evidence=_evidence(pp.room_limit_per_day, "Room rent limit"),
            extractor=pp.room_limit_per_day.source)

    return spec


# ------------------------------------------------------------- the library


@lru_cache(maxsize=1)
def _index() -> list[dict]:
    rows = []
    for path in sorted(LIBRARY.glob("*.json")):
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rows.append({"doc_id": d.get("doc_id"), "uin": d.get("uin"),
                     "insurer": d.get("insurer"),
                     "product_name": d.get("product_name"), "path": str(path),
                     "shown": library.in_demo_library(d.get("doc_id")),
                     **library.describe(d.get("doc_id"))})
    return rows


def search_library(query: str, limit: int = 20) -> list[dict]:
    """Find parsed policies by UIN, insurer or product name (substring).

    The 8 specs that are not hospitalisation products (personal accident,
    out-patient only, a drone policy) are not in the demo library (owner
    decision L6); riders come back with ``rider: true``. See ``bima.library``.
    """
    q = " ".join(query.lower().split())
    if len(q) < 2:
        return []
    words = q.replace("-", " ").replace("_", " ").split()
    hits = []
    for row in _index():
        if not row["shown"]:
            continue
        # The file name is searched too: it carries the insurer's URL words
        # ("active-one", a variant), which people also type (Track B, 16 Nov).
        hay = " ".join([*(str(row[k] or "") for k in ("uin", "insurer", "product_name")),
                        Path(row["path"]).stem])
        hay = hay.lower().replace("-", " ").replace("_", " ")
        if all(w in hay for w in words):
            hits.append({k: row[k] for k in ("doc_id", "uin", "insurer", "product_name",
                                             "product_line", "rider", "product_line_label")})
    hits.sort(key=lambda r: (r["insurer"] or "", r["product_name"] or ""))
    return hits[:limit]


def load_spec(doc_id: str) -> PolicySpec | None:
    """One parsed policy from the library, by doc_id or exact UIN.

    Every parsed spec loads by its exact id, including the 8 left out of the
    demo library (L6): they are not listed or searchable, but a caller that
    already holds the id (the A2 evaluation, the term-flag library, an older
    fixture) still gets the spec. The search is where L6 applies.
    """
    key = doc_id.strip()
    for row in _index():
        if key in (row["doc_id"], row["uin"]):
            return PolicySpec.model_validate_json(
                Path(row["path"]).read_text(encoding="utf-8"))
    return None
