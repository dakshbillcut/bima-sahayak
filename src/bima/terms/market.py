"""A3 part 1: unfavourable terms, compared with the parsed market.

Definitions are fixed in ``docs/TERM_FLAGS.md`` §1 (committed before any flag
was computed). In short: for each term, the comparison set is the in-patient
indemnity policies that **state** the term; a policy is flagged when its value
is strictly worse than at least ``worse_than_pct`` (75) percent of them, or,
for a yes/no term, when it is in the worse category and at least half of them
are not. Every flag carries the page and quote it rests on.

Deterministic: no model, no network. The same code runs on a library policy
and on a wording the user uploads.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from ..schemas.policy_spec import LimitBasis, PolicySpec

ROOT = Path(__file__).resolve().parents[3]
SPECS = ROOT / "data" / "policy_specs" / "wordings"
CONFIG = ROOT / "configs" / "term_flags.json"
PRODUCT_LINES = ROOT / "results" / "spec_product_lines.json"

#: Parsed documents that are not in-patient indemnity products (travel,
#: personal accident, outpatient-only, surrogacy), from
#: reports/V1_step1_parse.md. Matched on the spec's file name.
NOT_INPATIENT = ("Group-Domestic-Travel", "student-explore", "standard-pa",
                 "Accident-Trauma-Care", "care-opd", "Out-Patient-Care",
                 "Group-OPD-Care", "surrogacy")

SI_FOR_ROOM = Decimal(500000)       # room caps compared in rupees at Rs 5 lakh
INF = Decimal("Infinity")

#: term -> (label, worse direction: "lower", "higher" or "category", ground)
TERMS: dict[str, tuple[str, str, str | None]] = {
    "room_cap": ("Room rent limit", "lower", "room_rent_proportionate"),
    "icu_cap": ("ICU limit", "lower", "room_rent_proportionate"),
    "co_pay": ("Co-payment", "higher", None),
    "deductible": ("Deductible", "higher", None),
    "ped_wait": ("Pre-existing disease waiting period", "higher", "pre_existing_disease"),
    "specified_wait": ("Specified-disease waiting period", "higher", "waiting_period"),
    "initial_wait": ("Initial waiting period", "higher", "waiting_period"),
    "maternity_wait": ("Maternity waiting period", "higher", "waiting_period"),
    "sub_limits": ("Disease-wise sub-limits", "higher", "sub_limit"),
    "proportionate_scope": ("Proportionate deduction on every head", "category",
                            "room_rent_proportionate"),
    "no_restoration": ("No restoration of the sum insured", "category", None),
    "pre_hosp_days": ("Pre-hospitalisation cover", "lower", None),
    "post_hosp_days": ("Post-hospitalisation cover", "lower", None),
}

#: How a category flag reads: (the worse thing, the better thing).
CATEGORY_WORDS = {
    "proportionate_scope": ("scales every associated charge when the room limit is "
                            "exceeded, and exempts no head",
                            "exempt some heads or apply no proportionate deduction"),
    "no_restoration": ("does not restore the sum insured once used",
                       "restore it"),
}


@dataclass(frozen=True)
class TermValue:
    term: str
    value: Decimal | bool | None      # None: not stated
    display: str
    page: int | None
    quote: str
    clause_id: str | None

    def as_dict(self) -> dict:
        d = asdict(self)
        v = self.value
        d["value"] = (None if v is None else v if isinstance(v, bool)
                      else "no limit" if v == INF else float(v))
        return d


@dataclass(frozen=True)
class Flag:
    term: str
    label: str
    display: str
    worse_than: int
    n: int
    worse_than_pct: float
    reason: str
    page: int | None
    quote: str
    clause_id: str | None
    ground: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def _ev(field, code: str | None = None):
    ev = list(field.evidence) if field is not None else []
    hit = [e for e in ev if code and e.clause_id == code] or ev
    return (hit[0].page, hit[0].quote, hit[0].clause_id) if hit else (None, "", None)


def _stated(field) -> bool:
    return field is not None and not field.is_missing


def _limit_rupees(limit) -> Decimal | None:
    if limit.basis is LimitBasis.NO_LIMIT:
        return INF
    if getattr(limit, "per", "day") != "day":
        return None
    return limit.resolve(SI_FOR_ROOM)


def term_values(spec: PolicySpec) -> dict[str, TermValue]:
    """Every comparable term of one policy; value None where not stated."""
    out: dict[str, TermValue] = {}

    def put(term, value, display, field, code=None):
        page, quote, clause = _ev(field, code) if value is not None else (None, "", None)
        out[term] = TermValue(term, value, display, page, quote, clause)

    rr = spec.room_rent
    for term, field in (("room_cap", rr.normal_room), ("icu_cap", rr.icu)):
        v = _limit_rupees(field.value) if _stated(field) else None
        put(term, v, ("no limit" if v == INF else f"Rs {v:,.0f} a day at a sum insured of "
                      f"Rs 5 lakh" if v is not None else "not stated"), field)

    cp = spec.co_pay
    if _stated(cp):
        when = cp.value.applies_when or "always"
        put("co_pay", Decimal(cp.value.percent),
            f"{cp.value.percent}%" + ("" if when in ("always", "voluntary") else f" ({when})"), cp)
    else:
        put("co_pay", None, "not stated", cp)

    d = spec.deductible
    put("deductible", d.value.amount if _stated(d) else None,
        f"Rs {d.value.amount:,.0f}" if _stated(d) else "not stated", d)

    waits = spec.waiting_periods
    by_kind: dict[str, object] = {}
    for wp in (waits.value or []) if _stated(waits) else []:
        cur = by_kind.get(wp.kind)
        if cur is None or wp.months > cur.months:
            by_kind[wp.kind] = wp
    for term, kind in (("ped_wait", "ped"), ("specified_wait", "specific_disease"),
                       ("initial_wait", "initial"), ("maternity_wait", "maternity")):
        wp = by_kind.get(kind)
        put(term, Decimal(wp.months) if wp else None,
            f"{wp.months} months" if wp else "not stated", waits,
            getattr(wp, "exclusion_code", None) if wp else None)

    sl = spec.sub_limits
    if _stated(sl) and sl.value:
        put("sub_limits", Decimal(len(sl.value)),
            f"{len(sl.value)}: " + ", ".join(s.name for s in sl.value[:5]), sl)
    else:
        put("sub_limits", None, "not stated", sl)

    prop = rr.proportionate_deduction_applies
    if _stated(prop):
        exempt = rr.proportionate_deduction_excluded_heads
        all_heads = bool(prop.value) and not (_stated(exempt) and exempt.value)
        put("proportionate_scope", all_heads,
            "applies to every head" if all_heads else
            "applies, some heads exempt" if prop.value else "does not apply", prop)
    else:
        put("proportionate_scope", None, "not stated", prop)

    rs = spec.restoration_available
    put("no_restoration", (not rs.value) if _stated(rs) else None,
        ("not available" if not rs.value else "available") if _stated(rs) else "not stated", rs)

    for term, field in (("pre_hosp_days", spec.pre_hospitalisation_days),
                        ("post_hosp_days", spec.post_hospitalisation_days)):
        put(term, Decimal(field.value) if _stated(field) else None,
            f"{field.value} days" if _stated(field) else "not stated", field)
    return out


def _worse(a, b, direction: str) -> bool:
    """Is value a strictly worse than value b?"""
    if direction == "category":
        return bool(a) and not bool(b)
    return a < b if direction == "lower" else a > b


def compare(mine: TermValue, market: list[TermValue], *, worse_than_pct: float = 75.0
            ) -> Flag | None:
    """The flag for one term, or None. ``market`` may include ``mine``."""
    label, direction, ground = TERMS[mine.term]
    if mine.value is None:
        return None
    stated = [m for m in market if m.value is not None]
    n = len(stated)
    if n == 0:
        return None
    worse_than = sum(1 for m in stated if _worse(mine.value, m.value, direction))
    pct = 100.0 * worse_than / n
    if direction == "category":
        if not mine.value or worse_than * 2 < n:
            return None
        bad, good = CATEGORY_WORDS[mine.term]
        reason = (f"This policy {bad}. {worse_than} of the {n} policies we have that "
                  f"state this {good}; they do not have this term.")
    else:
        if pct < worse_than_pct:
            return None
        # Floored, never rounded up (docs/TERM_FLAGS.md §1).
        reason = (f"{label}: {mine.display}. That is worse than {int(pct)}% of the {n} "
                  f"policies we have that state this term ({worse_than} of {n}).")
    return Flag(mine.term, label, mine.display, worse_than, n, math.floor(pct * 10) / 10, reason,
                mine.page, mine.quote, mine.clause_id, ground)


def _is_inpatient(path: Path) -> bool:
    return not any(p.lower() in path.name.lower() for p in NOT_INPATIENT)


def population_files(lines_path: Path = PRODUCT_LINES) -> list[str]:
    """Spec file names of the market: the 110 standalone hospitalisation specs.

    Owner decision of 28 Nov 2026 (OWNER_ANSWERS_28NOV.md §5 item 2, restating
    L6): the rows of ``results/spec_product_lines.json`` with ``category ==
    "hospitalisation"``. Until then the market was the 123 in-patient specs
    of the file-name filter (``_is_inpatient``, docs/TERM_FLAGS.md §1); on the
    110 specs the two share, no flag changes (results/a3_market_flags_110.json).
    """
    rows = json.loads(Path(lines_path).read_text(encoding="utf-8"))["rows"]
    return sorted(r["spec"] for r in rows if r.get("category") == "hospitalisation")


@lru_cache(maxsize=1)
def load_population() -> tuple[PolicySpec, ...]:
    """The 110 standalone hospitalisation specs (``population_files``)."""
    return tuple(PolicySpec.model_validate_json((SPECS / name).read_text(encoding="utf-8"))
                 for name in population_files())


def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


class Market:
    """The stated values of every term across the population."""

    def __init__(self, values: dict[str, list[TermValue]], worse_than_pct: float):
        self.values = values
        self.worse_than_pct = worse_than_pct

    @classmethod
    def from_specs(cls, specs, worse_than_pct: float | None = None) -> Market:
        pct = worse_than_pct if worse_than_pct is not None else float(
            config()["market_worse_than_pct"])
        values: dict[str, list[TermValue]] = {t: [] for t in TERMS}
        for spec in specs:
            for term, tv in term_values(spec).items():
                if tv.value is not None:
                    values[term].append(tv)
        return cls(values, pct)

    def flags(self, spec: PolicySpec) -> list[Flag]:
        out = []
        for term, tv in term_values(spec).items():
            f = compare(tv, self.values[term], worse_than_pct=self.worse_than_pct)
            if f is not None:
                out.append(f)
        return out

    def not_stated(self, spec: PolicySpec) -> list[str]:
        return [TERMS[t][0] for t, tv in term_values(spec).items() if tv.value is None]


@lru_cache(maxsize=1)
def default_market() -> Market:
    return Market.from_specs(load_population())
