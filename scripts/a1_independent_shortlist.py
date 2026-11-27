"""A1 step 5: an independent reimplementation of the advisor's shortlist.

Written from ``docs/ADVISOR.md`` sections 1-4 and 7 only (section 7 overrides
1-6 where they differ), using the claims engine (``bima.engine.claims``), the
PolicySpec schema, the parsed specs, V0's ``BILL_SHAPE``, the CGHS 2020 rate
list and NSS 75 Table A10. None of the advisor's code (``bima.advisor``,
``bima.household``, ``bima.assistant``, ``bima.api.advisor``), its tests or
its results were read, imported or run.

For each synthetic profile in ``data/benchmarks/a1_profiles.json`` it writes
what the fit report should contain: the listed policies in criterion order,
the policies with a "not met" condition, each policy's basket out-of-pocket,
its status and the state of every condition asked about.

Readings of the spec (each ambiguity, and the choice made)
---------------------------------------------------------
 1. Candidates are the 110 rows of ``results/spec_product_lines.json`` with
    category "hospitalisation"; each row's ``spec`` file is loaded from
    ``data/policy_specs/wordings``. "Product name" is the row's ``product``.
    23 names occur more than once (a wording and a CIS of one product), so
    ties are broken by product name and then by doc_id.
 2. CGHS rate: the row is found by the start of its procedure text and its
    page (section 2's table). The NABH rate is the largest of ``rate``,
    ``rate_secondary`` and a number that ends the procedure text (7.1).
    Delhi/NCR as printed, no city tier.
 3. Bill: package = (NABH rate x price level) rounded to a whole rupee, then
    each ``BILL_SHAPE`` head = (package x share) rounded to a whole rupee, as
    V0 builds a schedule bill (Decimal ``quantize`` with the default
    half-even context); zero lines are dropped. One room line of days x room
    rate; ``room_rate_charged`` = the room rate. No line is non-payable.
    Discharge = admission + days (the 1-day cataract stays one day).
    ``BILL_SHAPE`` is read from ``src/bima/api/estimate.py`` as a literal,
    not imported: importing ``bima.api`` loads its router, which imports the
    advisor.
 4. Diagnosis text given to the engine = the claim name of section 2's table
    and the CGHS row, e.g. "Cataract, day care (Phaco with foldable IOL ...)".
    It matters only for name-matched rules (the cataract sub-limits, Excl18,
    the maternity waiting period, specified-disease waiting periods).
 5. Spec: the user's sum insured is written over ``sum_insured`` (every parsed
    spec carries an assumed Rs 5,00,000 at confidence 0), and
    ``cumulative_bonus_pct`` is blanked (7.5: no bonus accrued). Everything
    else is used as parsed, including a deductible or co-pay the wording
    states. The claim carries no zone (a zone-mismatch co-pay never fires),
    is_pre_existing False, is_accident False, nothing already used, no
    asserted exclusions and **no exclusion exceptions**: the engine alone
    decides Excl18. So a policy whose parse says maternity cover "base" or
    "optional" but lists Excl18 with no maternity waiting period in
    ``waiting_periods`` has its delivery claims repudiated by the engine.
 6. Dates: start = the profile's start_date or 2026-11-27. Non-delivery
    claims are admitted at start + 48 months; both delivery claims at the
    planned date when given, else at start + 48 months (7.6, 7.7). Age at a
    claim = age today + whole years from start to admission (7.4).
 7. Basket: by age today, bounds inclusive (18+ is >= 18, under 18 is < 18,
    50+, 45+). Deliveries go to a member whose sex is "female" and aged
    18-45 inclusive, only when plans_child is true; a member with no sex
    given is not treated as a woman.
 8. Out-of-pocket of a claim = engine gross - engine payable (to the paisa;
    a repudiated claim costs its whole bill). Basket total = every claim
    once, both deliveries included (section 2, "each claim once").
 9. Expected cost a year (7.8): NSS A10 per 1,000, finest age band
    (0-4, 5-14, 15-29, 30-44, 45-59, 60-69, 70-74, 75-79, 80+; the
    overlapping "60+" and "70+" rows are not used), sector "rural" when the
    profile says so else "urban", sex "all" when not given; rate / 1000 x
    mean out-of-pocket of that member's non-delivery claims, summed over
    members, plus the mean of the normal and caesarean claims once when the
    household has delivery claims.
10. Conditions (7.9), each "met", "not_met" or "not_stated":
    a. ``maternity_cover`` (asked when plans_child): parse field
       ``maternity_cover`` "excluded" -> not_met; "base" or "optional" ->
       met (optional cover can be chosen). When the field is not stated:
       a maternity waiting period stated -> met; else Excl18 listed ->
       not_met (section 3: Excl18 with no maternity waiting period); else
       not_stated.
    b. ``maternity_waiting`` (asked when plans_child): months =
       ``maternity_waiting_months``, else the longest "maternity" entry of
       ``waiting_periods``; none -> not_stated. It ends at start + months;
       not_met when that is after the delivery date (planned, else the
       fifth-year date), else met.
    c. ``restoration`` (asked when requires_restoration is true):
       ``restoration_available`` True -> met, False -> not_met, absent ->
       not_stated.
    d. ``entry_age_min`` and ``entry_age_max`` (always asked), per member at
       age today. A member with relation "child" uses the child bounds when
       the policy states either child bound, otherwise the general bounds;
       every other member uses the general bounds. A bound stated as "no
       limit" is met. Ages are whole years, so the minimum is compared with
       its whole-year part (a minimum of 91 days is met at age 0); the
       maximum is met when age <= the bound. Over members: not_met if any
       member fails, met if every member is met, else not_stated.
    e. ``sum_insured_offered`` (always asked): a range is met when the sum
       insured lies in [min, max] and on the step; a list when it is one of
       the amounts; absent -> not_stated.
    Status: any not_met -> "not_eligible" (listed apart); all met ->
    "eligible"; otherwise "unconfirmed" (listed).
11. Maternity is asked whenever plans_child is true, whether or not a member
    gets the delivery claims (in these profiles one always does).
12. ``lowest_premium``: no candidate has a printed premium (7.10) and no
    profile carries a quote, so every premium is unknown and the listed
    policies are in product-name order (ties: doc_id).
13. ``total_you_pay`` is given for all 110 candidates, including those not
    eligible, at the profile's price level (1x when skipped) and room rate
    (Rs 5,000 when skipped). An extra key ``expected_you_pay_per_year``
    gives reading 9's figure for every candidate. The 2x/3x and Rs 3,000 /
    Rs 8,000 sensitivity orders are not computed.

Usage: ``python scripts/a1_independent_shortlist.py``
"""
from __future__ import annotations

import ast
import csv
import json
import re
import statistics
import sys
import time
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.runprov import stamp  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine  # noqa: E402
from bima.schemas.policy_spec import AgeBound, Money, PolicySpec  # noqa: E402
from bima.schemas.provenance import Evidence, Sourced  # noqa: E402

TODAY = date(2026, 11, 27)
FIFTH_YEAR_MONTHS = 48
DEFAULT_PRICE_LEVEL = Decimal("1")
DEFAULT_ROOM_RATE = Decimal("5000")

PROFILES = ROOT / "data" / "benchmarks" / "a1_profiles.json"
PRODUCT_LINES = ROOT / "results" / "spec_product_lines.json"
SPEC_DIR = ROOT / "data" / "policy_specs" / "wordings"
CGHS = ROOT / "data" / "reference" / "cghs__New_CGHS_rate_list_2020.csv"
NSS_A10 = ROOT / "data" / "reference" / "nss75_hospitalisation_rates.csv"
OUT = ROOT / "results" / "a1_independent_shortlist.json"

#: Section 2's table: (key, claim name, days, CGHS procedure prefix, page).
CLAIMS = {
    "hernia": ("Hernia repair (hernioplasty)", 3, "Inguinal Hernia - Hernioplasty", 11),
    "appendix": ("Appendix removal", 3, "Appendicectomy", 11),
    "cataract": ("Cataract, day care", 1, "Phaco with foldable IOL", 4),
    "angioplasty": ("Heart attack treated by angioplasty", 4,
                    "Balloon coronary angioplasty/PTCA without VCD", 13),
    "normal_delivery": ("Normal delivery", 3,
                        "Normal delivery with or without Episiotomy & P. repair", 15),
    "caesarean": ("Caesarean delivery", 4, "Cesarean Section", 15),
}
DELIVERIES = ("normal_delivery", "caesarean")
BASKET_ORDER = ("hernia", "appendix", "cataract", "angioplasty", *DELIVERIES)

#: NSS A10 age bands used (reading 9).
AGE_BANDS = ((0, 4, "0-4"), (5, 14, "5-14"), (15, 29, "15-29"), (30, 44, "30-44"),
             (45, 59, "45-59"), (60, 69, "60-69"), (70, 74, "70-74"),
             (75, 79, "75-79"), (80, 500, "80+"))

HEADS = {h.value: h for h in ChargeHead}
V0_ESTIMATE = ROOT / "src" / "bima" / "api" / "estimate.py"
CRITERIA = ("lowest_out_of_pocket", "lowest_premium", "lowest_expected_out_of_pocket")


# ---- reference data ------------------------------------------------------

def _read_bill_shape() -> list[tuple[str, Decimal, str]]:
    """V0's ``BILL_SHAPE``, read from its source without importing it.

    Importing ``bima.api.estimate`` runs ``bima.api/__init__``, which loads the
    router and with it the advisor's code; reading the literal keeps this
    script independent (reading 3).
    """
    tree = ast.parse(V0_ESTIMATE.read_text(encoding="utf-8"))
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and getattr(node.targets[0], "id", None) == "BILL_SHAPE"):
            shape = []
            for elt in node.value.elts:
                head, share, label = elt.elts
                assert isinstance(share, ast.Call) and share.func.id == "Decimal"
                shape.append((head.value, Decimal(share.args[0].value), label.value))
            assert sum(s for _, s, _ in shape) == 1, shape
            return shape
    raise SystemExit(f"BILL_SHAPE not found in {V0_ESTIMATE}")


BILL_SHAPE = _read_bill_shape()


def _row_figures(row: dict) -> list[Decimal]:
    figs = [Decimal(row[k]) for k in ("rate", "rate_secondary") if (row.get(k) or "").strip()]
    tail = re.search(r"(\d+(?:\.\d+)?)\s*$", row["procedure"])
    if tail:
        figs.append(Decimal(tail.group(1)))
    return figs


@lru_cache(maxsize=1)
def cghs_rates() -> dict[str, dict]:
    """NABH rate and citation for each basket claim (reading 2)."""
    with CGHS.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for key, (_, _, prefix, page) in CLAIMS.items():
        hits = [r for r in rows
                if r["procedure"].strip().startswith(prefix) and int(r["page"]) == page]
        if len(hits) != 1:
            raise SystemExit(f"CGHS row for {key!r}: {len(hits)} matches")
        r = hits[0]
        out[key] = {"rate": max(_row_figures(r)), "serial": r["serial"],
                    "procedure": r["procedure"].strip(), "page": page}
    return out


@lru_cache(maxsize=1)
def nss_rates() -> dict[tuple[str, str, str], Decimal]:
    with NSS_A10.open(encoding="utf-8") as fh:
        return {(r["age_group"], r["sector"], r["sex"]):
                Decimal(r["hospitalisations_per_1000_per_year"]) for r in csv.DictReader(fh)}


def nss_rate(age: int, sex: str | None, sector: str) -> Decimal:
    band = next(label for lo, hi, label in AGE_BANDS if lo <= age <= hi)
    return nss_rates()[(band, sector, sex if sex in ("male", "female") else "all")]


@lru_cache(maxsize=1)
def candidates() -> list[dict]:
    rows = json.loads(PRODUCT_LINES.read_text(encoding="utf-8"))["rows"]
    out = []
    for r in rows:
        if r["category"] != "hospitalisation":
            continue
        spec = PolicySpec.model_validate_json((SPEC_DIR / r["spec"]).read_text(encoding="utf-8"))
        out.append({"doc_id": r["doc_id"], "product": r["product"], "spec": spec})
    return out


# ---- dates ---------------------------------------------------------------

def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError(d)


def whole_years(start: date, end: date) -> int:
    years = end.year - start.year
    if (end.month, end.day) < (start.month, start.day):
        years -= 1
    return max(years, 0)


# ---- basket --------------------------------------------------------------

def basket_keys(member: dict, plans_child: bool) -> list[str]:
    """Which of section 2's claims a member gets, by age today (reading 7)."""
    age = int(member["age"])
    keys = ["hernia" if age >= 18 else "appendix"]
    if age >= 50:
        keys.append("cataract")
    if age >= 45:
        keys.append("angioplasty")
    if plans_child and member.get("sex") == "female" and 18 <= age <= 45:
        keys.extend(DELIVERIES)
    return keys


def bill_lines(key: str, price_level: Decimal, room_rate: Decimal) -> list[ClaimLine]:
    """V0's schedule bill: package split by BILL_SHAPE, plus days x room (reading 3)."""
    days = CLAIMS[key][1]
    package = (cghs_rates()[key]["rate"] * price_level).quantize(Decimal("1"))
    lines = [ClaimLine(description=f"Room rent ({days} day(s))", head=ChargeHead.ROOM,
                       amount=room_rate * days)]
    for head, share, label in BILL_SHAPE:
        amount = (package * share).quantize(Decimal("1"))
        if amount > 0:
            lines.append(ClaimLine(description=label, head=HEADS[head], amount=amount))
    return lines


def diagnosis(key: str) -> str:
    return f"{CLAIMS[key][0]} ({cghs_rates()[key]['procedure']})"


def user_spec(spec: PolicySpec, sum_insured: Decimal) -> PolicySpec:
    """The parsed spec with the user's sum insured and no bonus (reading 5)."""
    ev = Evidence(doc_id=spec.doc_id, page=1, clause_id="user",
                  quote=f"sum insured given by the user: {sum_insured}")
    return spec.model_copy(update={
        "sum_insured": Sourced(value=Money(amount=sum_insured), evidence=[ev],
                               confidence=1.0, extractor="user"),
        "cumulative_bonus_pct": Sourced(value=None, evidence=[], confidence=1.0,
                                        extractor="no bonus accrued (ADVISOR.md 7.5)"),
    })


def claim_input(key: str, start: date, admitted: date, age_today: int,
                price_level: Decimal, room_rate: Decimal) -> ClaimInput:
    days = CLAIMS[key][1]
    return ClaimInput(
        claim_id=key, policy_inception=start, admission_date=admitted,
        discharge_date=date.fromordinal(admitted.toordinal() + days),
        lines=bill_lines(key, price_level, room_rate), room_rate_charged=room_rate,
        insured_age=age_today + whole_years(start, admitted), diagnosis=diagnosis(key),
        is_pre_existing=False, is_accident=False)


def out_of_pocket(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    adj = adjudicate(spec, claim)
    return adj.gross_amount - adj.payable_amount


# ---- eligibility ---------------------------------------------------------

def _stated(field) -> bool:
    return field is not None and not field.is_missing


def _maternity_months(spec: PolicySpec) -> int | None:
    if _stated(spec.maternity_waiting_months):
        return int(spec.maternity_waiting_months.value)
    months = [w.months for w in spec.waiting_periods.value if w.kind == "maternity"]
    return max(months) if months else None


def _min_ok(age: int, bound: AgeBound) -> bool:
    if bound.no_limit:
        return True
    return Decimal(age) >= int(bound.years)       # whole-year part (reading 10d)


def _max_ok(age: int, bound: AgeBound) -> bool:
    if bound.no_limit:
        return True
    return Decimal(age) <= bound.years


def _combine(states: list[str]) -> str:
    if "not_met" in states:
        return "not_met"
    if states and all(s == "met" for s in states):
        return "met"
    return "not_stated"


def _entry_age(spec: PolicySpec, members: list[dict], which: str) -> str:
    general = spec.entry_age_min if which == "min" else spec.entry_age_max
    child = spec.child_entry_age_min if which == "min" else spec.child_entry_age_max
    child_split = _stated(spec.child_entry_age_min) or _stated(spec.child_entry_age_max)
    check = _min_ok if which == "min" else _max_ok
    states = []
    for m in members:
        field = child if (m.get("relation") == "child" and child_split) else general
        if not _stated(field):
            states.append("not_stated")
        else:
            states.append("met" if check(int(m["age"]), field.value) else "not_met")
    return _combine(states)


def _si_offered(spec: PolicySpec, si: Decimal) -> str:
    if not _stated(spec.sum_insured_options):
        return "not_stated"
    opt = spec.sum_insured_options.value
    if opt.is_range:
        ok = opt.min_amount <= si <= opt.max_amount and (
            not opt.step or (si - opt.min_amount) % opt.step == 0)
    else:
        ok = si in set(opt.amounts)
    return "met" if ok else "not_met"


def conditions(spec: PolicySpec, profile: dict, start: date, delivery_date: date) -> dict:
    """Every condition asked about, three-state (reading 10)."""
    out: dict[str, str] = {}
    if profile.get("plans_child"):
        cover = spec.maternity_cover.value if _stated(spec.maternity_cover) else None
        months = _maternity_months(spec)
        if cover == "excluded":
            out["maternity_cover"] = "not_met"
        elif cover in ("base", "optional") or months is not None:
            out["maternity_cover"] = "met"
        elif "Excl18" in spec.standard_exclusion_codes():
            out["maternity_cover"] = "not_met"
        else:
            out["maternity_cover"] = "not_stated"
        if months is None:
            out["maternity_waiting"] = "not_stated"
        else:
            out["maternity_waiting"] = ("not_met" if add_months(start, months) > delivery_date
                                        else "met")
    if profile.get("requires_restoration"):
        r = spec.restoration_available
        out["restoration"] = ("not_stated" if not _stated(r)
                              else "met" if r.value else "not_met")
    out["entry_age_min"] = _entry_age(spec, profile["members"], "min")
    out["entry_age_max"] = _entry_age(spec, profile["members"], "max")
    out["sum_insured_offered"] = _si_offered(spec, Decimal(str(profile["sum_insured"])))
    return out


def status_of(conds: dict) -> str:
    states = list(conds.values())
    if "not_met" in states:
        return "not_eligible"
    if all(s == "met" for s in states):
        return "eligible"
    return "unconfirmed"


# ---- one profile ---------------------------------------------------------

def _rupees(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01")))


def fit(profile: dict) -> dict:
    missing = [k for k in ("members", "sum_insured") if not profile.get(k)]
    if missing:
        return {"ready": False, "missing": missing}

    criterion = profile.get("criterion") or "lowest_out_of_pocket"
    if criterion not in CRITERIA:
        raise ValueError(f"unknown criterion {criterion!r}")
    si = Decimal(str(profile["sum_insured"]))
    level = Decimal(str(profile["price_level"])) if profile.get("price_level") else DEFAULT_PRICE_LEVEL
    room = Decimal(str(profile["room_rate"])) if profile.get("room_rate") else DEFAULT_ROOM_RATE
    start = date.fromisoformat(profile["start_date"]) if profile.get("start_date") else TODAY
    fifth = add_months(start, FIFTH_YEAR_MONTHS)
    planned = profile.get("planned_delivery")
    delivery_date = date.fromisoformat(planned) if planned else fifth
    sector = "rural" if profile.get("sector") == "rural" else "urban"
    plans_child = bool(profile.get("plans_child"))

    # (member index, claim key, admission date, age today)
    basket = []
    for i, m in enumerate(profile["members"]):
        for key in basket_keys(m, plans_child):
            basket.append((i, key, delivery_date if key in DELIVERIES else fifth, int(m["age"])))
    claims = {(i, key): claim_input(key, start, adm, age, level, room)
              for i, key, adm, age in basket}

    total, expected, status, conds_all = {}, {}, {}, {}
    for cand in candidates():
        doc = cand["doc_id"]
        spec = user_spec(cand["spec"], si)
        oop = {k: out_of_pocket(spec, c) for k, c in claims.items()}
        total[doc] = sum(oop.values(), Decimal(0))
        exp = Decimal(0)
        for i, m in enumerate(profile["members"]):
            own = [v for (j, key), v in oop.items() if j == i and key not in DELIVERIES]
            if own:
                exp += (nss_rate(int(m["age"]), m.get("sex"), sector) / 1000
                        * sum(own, Decimal(0)) / len(own))
        deliveries = [v for (_, key), v in oop.items() if key in DELIVERIES]
        if deliveries:
            exp += sum(deliveries, Decimal(0)) / len(deliveries)
        expected[doc] = exp
        conds_all[doc] = conditions(cand["spec"], profile, start, delivery_date)
        status[doc] = status_of(conds_all[doc])

    name = {c["doc_id"]: c["product"] for c in candidates()}
    listed = [d for d in name if status[d] != "not_eligible"]
    if criterion == "lowest_out_of_pocket":
        order = sorted(listed, key=lambda d: (total[d], name[d], d))
    elif criterion == "lowest_expected_out_of_pocket":
        order = sorted(listed, key=lambda d: (expected[d], name[d], d))
    else:   # lowest_premium: every premium unknown (reading 12)
        order = sorted(listed, key=lambda d: (name[d], d))

    return {
        "ready": True,
        "criterion": criterion,
        "order": order,
        "not_eligible": sorted(d for d in name if status[d] == "not_eligible"),
        "total_you_pay": {d: _rupees(total[d]) for d in sorted(name)},
        "expected_you_pay_per_year": {d: _rupees(expected[d]) for d in sorted(name)},
        "status": {d: status[d] for d in sorted(name)},
        "conditions": {d: conds_all[d] for d in sorted(name)},
    }


def main() -> None:
    t0 = time.perf_counter()
    profiles = json.loads(PROFILES.read_text(encoding="utf-8"))["profiles"]
    results = {p["_id"]: fit(p) for p in profiles}
    ready = [r for r in results.values() if r["ready"]]
    statuses: dict[str, int] = {}
    for r in ready:
        for s in r["status"].values():
            statuses[s] = statuses.get(s, 0) + 1
    summary = {
        "profiles": len(results),
        "ready": len(ready),
        "median_listed": statistics.median(len(r["order"]) for r in ready) if ready else None,
        "not_eligible_pairs": sum(len(r["not_eligible"]) for r in ready),
        "statuses": statuses,
        "seconds": round(time.perf_counter() - t0, 1),
    }
    body = {
        "synthetic": True,
        "method": ("Independent reimplementation of docs/ADVISOR.md sections 1-4 and 7 "
                   "(today 2026-11-27): basket of CGHS 2020 NABH package rates split by V0's "
                   "BILL_SHAPE plus days x room, each claim adjudicated alone by "
                   "bima.engine.claims at the user's sum insured; three-state eligibility; "
                   "order by the profile's criterion, ties by product name then doc_id. "
                   "Readings of the spec are numbered in the script's docstring. No advisor "
                   "code was read or run."),
        "_today": TODAY.isoformat(),
        "_cghs_rates": {k: {**v, "rate": float(v["rate"])} for k, v in cghs_rates().items()},
        "_summary": summary,
        **results,
    }
    body["_provenance"] = stamp(script=__file__, seed=None,
                                inputs=[PROFILES, PRODUCT_LINES, CGHS, NSS_A10])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes((json.dumps(body, indent=2, default=str) + "\n").encode("utf-8"))
    print(json.dumps(summary, indent=2))
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
