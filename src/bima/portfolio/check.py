"""A6 "My policies": renewals, premiums, overlaps, gaps and underinsurance.

Deterministic. Every rupee comes from the claims engine (through the
advisor's ``simulate``), a cited schedule (the advisor's ``personal_basket``:
CGHS 2020 Delhi/NCR NABH rates × the user's price level), or a figure the user
gave or their schedule printed. A model phrases nothing here.

**Health underinsurance.** Each member gets the advisor's basket of likely
claims (``bima.household.basket``, ADVISOR.md section 2). Each claim is run
through every indemnity policy that covers that member, on the policy's own
rules with the user's sum insured, bonus, deductible, co-pay and room limit
written over it (A2's ``effective_spec``). Two dates:

* **once every waiting period is served** (the headline): admitted on the
  report date, as if cover had run 48 months (the advisor's "fifth year");
  members are their age today. This is underinsurance: what the cover itself
  leaves the household to pay.
* **today**, from the start of continuous cover the schedule states: the same
  claims, so that a waiting period still running shows as a gap with the
  engine's ground.

**Several policies on one member** (Master Circular on Health Insurance
Business, Chapter I, para 18(a), ``bima.portfolio.rules``): the household
claims under one policy, and the insurer coordinates the balance "as per the
policy conditions". The circular does not say how the second policy's
conditions apply to that balance, so what the household gets back is shown as
a range: at least the most any one policy pays alone (claim under that one
first), at most the smaller of the bill and the sum of what each would pay
alone. With one policy the range is a single figure.

**A family floater** shares its sum insured. Besides the per-claim figures
(each claim with the whole sum insured, the advisor's rule), each floater is
run with one claim per covered member in the same policy year (each member's
largest non-maternity basket claim, in member order), drawing the sum
insured down claim by claim through the engine. The difference from the
per-claim figures is what sharing costs.

**Life cover** is the sum assured on each life against the income the user
entered: shown as years of income. A shortfall is computed only against a
multiple the user sets. No rule on disk sets one, so none is cited or
defaulted (``bima.portfolio.rules``).

Decision support only (owner decision L13): policies are listed in the order
the user added them, never ranked; the notice is on every response.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ..advisor.simulate import FIFTH_YEAR_MONTHS, ClaimRun, simulate
from ..household.basket import CGHS_SOURCE, Basket, admission_rates, personal_basket
from ..household.profile import ASSUMED_ROOM_RATE, PRICE_LEVELS, from_payload
from ..personal.estimate import add_months
from ..personal.policy import effective_spec
from . import rules
from .documents import PER_YEAR
from .model import HealthHolding, Household

NOTICE = ("This lists the policies you hold and what they would pay on a stated basket "
          "of claims. It is not a recommendation by a licensed adviser. It does not rank "
          "or recommend any policy, and we take no commission.")
#: A display window for "renews soon". Our choice, not a rule.
RENEWAL_WINDOW_DAYS = 30
MULTIPLE_NOTE = ("The multiple is your own assumption: how many years of your income you "
                 "want the cover to replace. No regulation on file sets one, and we do "
                 "not suggest one.")
SYNTHETIC_NOTE = ("The basket's bills are synthetic: CGHS package rates split across bill "
                  "heads, not real hospital bills.")


def _r(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _rupee(x: Decimal) -> Decimal:
    return x.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


# ------------------------------------------------------------------ the basket

def household_basket(hh: Household, price_level: Decimal) -> tuple[Basket, object]:
    """The advisor's ``personal_basket`` for these members, unchanged."""
    payload = {"members": [{"age": m.age, "sex": m.sex, "relation": m.relation}
                           for m in hh.members]}
    if hh.plans_child.given:
        payload["plans_child"] = bool(hh.plans_child.value)
    profile = from_payload(payload)
    room = hh.room_rate.value if hh.room_rate.given else None
    return personal_basket(profile, price_level=price_level, room_rate=room), profile


def runnable(h: HealthHolding) -> bool:
    return (h.kind == "indemnity" and h.unreadable is None and h.personal is not None
            and h.personal.sum_insured.given)


def why_not_run(h: HealthHolding) -> str | None:
    if h.kind == "benefit":
        return ("a benefit policy pays its own fixed sum on its own terms; it is listed "
                "but not added to the rupee figures")
    if h.unreadable:
        return h.unreadable
    if h.personal is None:
        return "no policy wording or library match to run"
    if not h.personal.sum_insured.given:
        return ("the sum insured is not known: upload the schedule or type the sum "
                "insured")
    return None


def _exceptions(h: HealthHolding) -> tuple[str, ...]:
    mb = h.personal.maternity_benefit
    return ("Excl18",) if mb.given and mb.value else ()


def _run(h: HealthHolding, basket: Basket, idx: list[int], *, start: date, today: date,
         used: Decimal = Decimal(0)) -> dict[int, ClaimRun]:
    sub = Basket([basket.claims[i] for i in idx], basket.price_level, basket.room_rate)
    run = simulate(effective_spec(h.personal), sub,
                   sum_insured=h.personal.sum_insured.value, start=start,
                   admit_on=today, ages_at=today, sum_insured_already_used=used,
                   exclusion_exceptions=_exceptions(h))
    return dict(zip(idx, run.claims, strict=True))


def steady_start(today: date) -> date:
    """As if cover had run 48 months on the report date: every waiting period
    served (the advisor's fifth year)."""
    return add_months(today, -FIFTH_YEAR_MONTHS)


def claim_runs(hh: Household, basket: Basket, today: date, *, real: bool = False
               ) -> dict[str, dict[int, ClaimRun]]:
    """{holding id: {basket claim index: run}} for every runnable policy, on the
    claims of the members it covers."""
    out: dict[str, dict[int, ClaimRun]] = {}
    for h in hh.health:
        if not runnable(h):
            continue
        idx = [i for i, c in enumerate(basket.claims) if c.member_index in h.covers]
        if not idx:
            continue
        if real:
            inception = h.personal.inception
            if inception is None or inception > today:
                continue
            out[h.id] = _run(h, basket, idx, start=inception, today=today)
        else:
            out[h.id] = _run(h, basket, idx, start=steady_start(today), today=today)
    return out


def combine(bill: Decimal, alone: list[Decimal]) -> tuple[Decimal, Decimal]:
    """What the household gets back on one claim, low and high (para 18(a))."""
    if not alone:
        return Decimal(0), Decimal(0)
    return max(alone), min(bill, sum(alone, Decimal(0)))


def _claim_rows(hh: Household, basket: Basket, runs: dict[str, dict[int, ClaimRun]]
                ) -> list[dict]:
    by_id = {h.id: h for h in hh.health}
    rows = []
    for i, c in enumerate(basket.claims):
        covering = [hid for hid in runs if i in runs[hid]]
        alone = [runs[hid][i].policy_pays for hid in covering]
        lo, hi = combine(c.bill, alone)
        rows.append({
            "member_index": c.member_index, "member": hh.members[c.member_index].label,
            "key": c.rule.key, "name": c.rule.name, "maternity": c.rule.is_maternity,
            "days": c.rule.days, "bill": _r(c.bill), "citation": c.citation,
            "covered_by": covering,
            "policies": [{"id": hid, "name": by_id[hid].name,
                          "pays": _r(runs[hid][i].policy_pays),
                          "you_pay": _r(runs[hid][i].you_pay),
                          "outcome": runs[hid][i].outcome, "grounds": runs[hid][i].grounds,
                          "steps": runs[hid][i].steps, "warnings": runs[hid][i].warnings}
                         for hid in covering],
            "pays_low": _r(lo), "pays_high": _r(hi),
            "you_pay_low": _r(c.bill - hi), "you_pay_high": _r(c.bill - lo),
            "exact": lo == hi,
            "basis": ("no policy covers this member" if not covering else
                      "one policy" if len(covering) == 1 else
                      "several policies: a range (Master Circular on Health Insurance "
                      "Business, Chapter I, para 18(a))")})
    return rows


def _expected(rows: list[dict], rate: Decimal, which: str) -> Decimal:
    """ADVISOR.md 7.8 on the member's rows: NSS admissions a year × the mean
    shortfall over the non-maternity claims, plus one delivery (the mean of
    the delivery claims)."""
    plain = [Decimal(str(r[which])) for r in rows if not r["maternity"]]
    births = [Decimal(str(r[which])) for r in rows if r["maternity"]]
    total = Decimal(0)
    if plain:
        total += rate * sum(plain, Decimal(0)) / len(plain)
    if births:
        total += sum(births, Decimal(0)) / len(births)
    return _rupee(total)


def _members(hh: Household, rows: list[dict], rates: list[dict]) -> list[dict]:
    out = []
    for i, m in enumerate(hh.members):
        mine = [r for r in rows if r["member_index"] == i]
        rate = next(x for x in rates if x["member_index"] == i)
        covered = sorted({hid for r in mine for hid in r["covered_by"]}
                         | {h.id for h in hh.health if i in h.covers})
        worst = max(mine, key=lambda r: (r["you_pay_high"], r["you_pay_low"]), default=None)
        out.append({
            "member_index": i, "member": m.label, "relation": m.relation,
            "policies": covered,
            "claims": [r["key"] for r in mine],
            "basket_bill": _r(sum((Decimal(str(r["bill"])) for r in mine), Decimal(0))),
            "basket_you_pay_low": _r(sum((Decimal(str(r["you_pay_low"])) for r in mine),
                                         Decimal(0))),
            "basket_you_pay_high": _r(sum((Decimal(str(r["you_pay_high"])) for r in mine),
                                          Decimal(0))),
            "worst_claim": ({"key": worst["key"], "name": worst["name"], "bill": worst["bill"],
                             "you_pay_low": worst["you_pay_low"],
                             "you_pay_high": worst["you_pay_high"]} if worst else None),
            "admissions_per_year": float(rate["per_year"]),
            "admission_rate_citation": rate["citation"],
            "expected_you_pay_per_year_low": float(_expected(mine, rate["per_year"],
                                                             "you_pay_low")),
            "expected_you_pay_per_year_high": float(_expected(mine, rate["per_year"],
                                                              "you_pay_high")),
        })
    return out


def _floaters(hh: Household, basket: Basket, steady: dict[str, dict[int, ClaimRun]],
              today: date) -> list[dict]:
    out = []
    for h in hh.health:
        if h.id not in steady or len(set(h.covers)) < 2:
            continue
        if h.floater.given and not h.floater.value:
            continue
        idx = []
        for m in sorted(set(h.covers)):
            cands = [i for i, c in enumerate(basket.claims)
                     if c.member_index == m and not c.rule.is_maternity]
            if cands:
                idx.append(max(cands, key=lambda i: (basket.claims[i].bill, -i)))
        if len(idx) < 2:
            continue
        used = Decimal(0)
        claims = []
        for i in idx:
            r = _run(h, basket, [i], start=steady_start(today), today=today, used=used)[i]
            claims.append({"member_index": basket.claims[i].member_index,
                           "member": hh.members[basket.claims[i].member_index].label,
                           "key": basket.claims[i].rule.key, "bill": _r(r.bill),
                           "sum_insured_used_before": _r(used), "pays": _r(r.policy_pays),
                           "you_pay": _r(r.you_pay)})
            used += r.policy_pays
        together = sum((Decimal(str(c["you_pay"])) for c in claims), Decimal(0))
        separate = sum((steady[h.id][i].you_pay for i in idx), Decimal(0))
        out.append({
            "policy": h.id, "name": h.name,
            "floater_source": (h.floater.label if h.floater.given else
                               "not stated: treated as a floater because it covers "
                               "several members; say if each has their own sum insured"),
            "claims": claims, "bill": _r(sum((Decimal(str(c["bill"])) for c in claims),
                                            Decimal(0))),
            "you_pay_same_year": _r(together), "you_pay_separate_years": _r(separate),
            "extra_from_sharing": _r(together - separate)})
    return out


def _waiting(hh: Household, basket: Basket, steady: dict, real: dict, today: date
             ) -> tuple[list[dict], list[dict]]:
    """Waiting periods still running, per policy, and the basket claims that
    pay less today than once they are served."""
    periods, claims = [], []
    for h in hh.health:
        if not runnable(h):
            continue
        inception = h.personal.inception
        spec = h.personal.spec
        if inception is None:
            periods.append({"policy": h.id, "name": h.name, "known": False,
                            "note": ("the start of continuous cover is not known (it is "
                                     "on the schedule as the first inception date), so "
                                     "waiting periods cannot be dated")})
            continue
        ev = {e.clause_id: e for e in spec.waiting_periods.evidence}
        for w in spec.waiting_periods.value or []:
            ends = add_months(inception, w.months)
            if ends <= today:
                continue
            e = ev.get(w.exclusion_code) if w.exclusion_code else None
            periods.append({"policy": h.id, "name": h.name, "known": True,
                            "kind": w.kind, "months": w.months, "applies_to": w.applies_to,
                            "from": inception.isoformat(), "ends": ends.isoformat(),
                            "clause_id": w.exclusion_code, "page": e.page if e else None,
                            "quote": e.quote if e else None})
        for i, r in (real.get(h.id) or {}).items():
            s = steady[h.id][i]
            if r.policy_pays < s.policy_pays:
                c = basket.claims[i]
                claims.append({"policy": h.id, "member_index": c.member_index,
                               "member": hh.members[c.member_index].label,
                               "key": c.rule.key, "name": c.rule.name,
                               "pays_today": _r(r.policy_pays),
                               "pays_once_served": _r(s.policy_pays),
                               "grounds": r.grounds,
                               "steps": [x for x in r.steps
                                         if x["rule"] not in {y["rule"] for y in s.steps}]})
    return periods, claims


# ------------------------------------------------------------------- the rest

def _days(d: date, today: date) -> int:
    return (d - today).days


def renewals(hh: Household, today: date) -> list[dict]:
    out = []
    for h in hh.health:
        pp = h.personal
        if pp is None or not pp.policy_end.given:
            out.append({"policy": h.id, "name": h.name, "kind": "health", "date": None,
                        "note": "the policy's end date is not known"})
            continue
        end = pp.policy_end.value
        freq = h.premium_frequency.value if h.premium_frequency.given else None
        grace = rules.GRACE_DAYS.get(freq) if freq else None
        d = _days(end, today)
        out.append({"policy": h.id, "name": h.name, "kind": "health",
                    "what": "policy period ends", "date": end.isoformat(),
                    "source_label": pp.policy_end.label, "days_left": d,
                    "within_window": 0 <= d <= RENEWAL_WINDOW_DAYS, "past": d < 0,
                    "grace_days": grace,
                    "grace_note": (f"Grace period {grace} days for {freq.replace('_', '-')} "
                                   "premiums, on the premium due date" if grace else
                                   "Grace period: 15 days for monthly instalments, 30 for "
                                   "quarterly, half-yearly or annual (premium frequency "
                                   "not stated)"),
                    "rule": rules.cite("grace_period")})
    for p in hh.life:
        if p.next_due.given:
            d = _days(p.next_due.value, today)
            out.append({"policy": p.id, "name": p.name, "kind": "life",
                        "what": "next premium due", "date": p.next_due.value.isoformat(),
                        "source_label": p.next_due.label, "days_left": d,
                        "within_window": 0 <= d <= RENEWAL_WINDOW_DAYS, "past": d < 0,
                        "grace_days": None, "grace_note": None, "rule": None})
        else:
            out.append({"policy": p.id, "name": p.name, "kind": "life", "date": None,
                        "note": "the next premium due date is not known"})
    dated = sorted((r for r in out if r["date"]), key=lambda r: (r["date"], r["policy"]))
    return dated + [r for r in out if not r["date"]]


def premiums(hh: Household) -> dict:
    rows, per_year, unknown, single = [], Decimal(0), [], []
    for kind, items in (("health", hh.health), ("life", hh.life)):
        for p in items:
            freq = p.premium_frequency.value if p.premium_frequency.given else None
            amt = p.premium.value if p.premium.given else None
            year = (amt * PER_YEAR[freq]) if amt is not None and freq in PER_YEAR else None
            if amt is None:
                unknown.append(p.id)
            elif freq == "single":
                single.append(p.id)
            elif year is not None:
                per_year += year
            rows.append({"policy": p.id, "name": p.name, "kind": kind,
                         "premium": float(amt) if amt is not None else None,
                         "frequency": freq, "source_label": p.premium.label,
                         "page": p.premium.page, "quote": p.premium.quote,
                         "per_year": float(year) if year is not None else None})
    no_freq = [r["policy"] for r in rows if r["premium"] is not None and r["frequency"] is None]
    return {"policies": rows, "per_year_known": float(per_year),
            "not_stated": unknown, "frequency_not_stated": no_freq, "single_premium": single,
            "note": ("Premiums as your schedules print them or as you typed them; none is "
                     "estimated. The total a year counts only premiums whose frequency is "
                     "known (the instalment × instalments a year).")}


def overlaps(hh: Household, rows: list[dict]) -> list[dict]:
    out = []
    for i, m in enumerate(hh.members):
        ind = [h.id for h in hh.health if i in h.covers and runnable(h)]
        ben = [h.id for h in hh.health if i in h.covers and h.kind == "benefit"]
        if len(ind) >= 2:
            out.append({"member_index": i, "member": m.label, "policies": ind,
                        "risk": "hospitalisation (indemnity)",
                        "claims": [{"key": r["key"], "bill": r["bill"],
                                    "alone": {p["id"]: p["pays"] for p in r["policies"]},
                                    "pays_low": r["pays_low"], "pays_high": r["pays_high"]}
                                   for r in rows if r["member_index"] == i],
                        "rule": rules.cite("multiple_indemnity"),
                        "what_it_means": ("You claim under one policy; that insurer "
                                          "settles the balance with the other as per the "
                                          "policy conditions. You cannot be paid more than "
                                          "the bill.")})
        if ben and (ind or len(ben) >= 2):
            out.append({"member_index": i, "member": m.label, "policies": ind + ben,
                        "risk": "benefit (fixed sum)", "claims": [],
                        "rule": rules.cite("multiple_benefit"),
                        "what_it_means": ("A benefit policy pays its fixed sum whatever the "
                                          "other policies pay.")})
    return out


def life_cover(hh: Household) -> dict:
    mult = hh.life_multiple.value if hh.life_multiple.given else None
    members = []
    for i, m in enumerate(hh.members):
        mine = [p for p in hh.life if p.life_assured == i]
        if m.annual_income is None and not mine:
            continue
        cover = sum((p.sum_assured.value for p in mine if p.sum_assured.given), Decimal(0))
        income = m.annual_income
        years = (cover / income).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) \
            if income else None
        target = income * mult if income and mult is not None else None
        members.append({
            "member_index": i, "member": m.label, "annual_income":
                float(income) if income is not None else None,
            "policies": [{"policy": p.id, "name": p.name,
                          "sum_assured": float(p.sum_assured.value)
                          if p.sum_assured.given else None,
                          "source_label": p.sum_assured.label,
                          "plan_type": p.plan_type.value if p.plan_type.given else None}
                         for p in mine],
            "not_counted": [p.id for p in mine if not p.sum_assured.given],
            "cover": float(cover),
            "cover_years_of_income": float(years) if years is not None else None,
            "multiple": float(mult) if mult is not None else None,
            "target": float(target) if target is not None else None,
            "shortfall": float(max(target - cover, Decimal(0))) if target is not None
            else None})
    unassigned = [p.id for p in hh.life if p.life_assured is None]
    return {"members": members, "multiple": float(mult) if mult is not None else None,
            "multiple_source": hh.life_multiple.label, "multiple_note": MULTIPLE_NOTE,
            "unassigned": unassigned,
            "note": ("Sums assured are added across the policies on each life. Income is "
                     "your own figure.")}


def gaps(hh: Household, rows: list[dict], waiting_claims: list[dict]) -> list[dict]:
    out = []
    for i, m in enumerate(hh.members):
        held = [h for h in hh.health if i in h.covers]
        if not any(runnable(h) or h.kind == "benefit" for h in held):
            out.append({"kind": "no_health_cover", "member_index": i, "member": m.label,
                        "policies": [h.id for h in held],
                        "detail": (f"No health policy we could read covers {m.label}"
                                   + (": " + "; ".join(f"{h.id}: {why_not_run(h)}"
                                                       for h in held) if held else ".")
                                   )})
    for r in rows:
        if r["covered_by"] and r["pays_high"] == 0:
            grounds = sorted({g for p in r["policies"] for g in p["grounds"]})
            out.append({"kind": "claim_not_paid", "member_index": r["member_index"],
                        "member": r["member"], "policies": r["covered_by"], "claim": r["key"],
                        "detail": (f"{r['name']} for {r['member']}: no policy pays, even with "
                                   "every waiting period served" + (": " + " ".join(grounds)
                                                                    if grounds else ""))})
    for w in waiting_claims:
        out.append({"kind": "waiting_period", "member_index": w["member_index"],
                    "member": w["member"], "policies": [w["policy"]], "claim": w["key"],
                    "detail": (f"{w['name']} for {w['member']} under {w['policy']}: pays "
                               f"Rs {w['pays_today']:,.0f} today, Rs "
                               f"{w['pays_once_served']:,.0f} once its waiting periods are "
                               "served" + (": " + " ".join(w["grounds"]) if w["grounds"]
                                           else ""))})
    earners = [i for i, m in enumerate(hh.members) if m.annual_income]
    for i in earners:
        if not any(p.life_assured == i for p in hh.life):
            m = hh.members[i]
            out.append({"kind": "no_life_cover", "member_index": i, "member": m.label,
                        "policies": [],
                        "detail": f"No life policy on {m.label}, who has an income you entered."})
    deps = [m.label for m in hh.members if m.is_dependant]
    if deps and earners and not any(p.life_assured in earners for p in hh.life):
        out.append({"kind": "dependants_without_life_cover", "member_index": None,
                    "member": None, "policies": [],
                    "detail": ("Dependants (" + ", ".join(deps) + ") and no life policy on "
                               "any member with an income.")})
    return out


def _policy_rows(hh: Household) -> list[dict]:
    rows = []
    for h in hh.health:
        pp = h.personal
        s = pp.spec if pp else None
        rows.append({
            "policy": h.id, "kind": "health", "name": h.name, "source": h.source,
            "cover_kind": h.kind,
            "insurer": s.insurer if s else None, "product_name": s.product_name if s else None,
            "uin": s.uin if s else None, "doc_id": s.doc_id if s else None,
            "covers": [hh.members[i].label for i in h.covers],
            "covers_index": list(h.covers),
            "floater": h.floater.value if h.floater.given else None,
            "floater_source": h.floater.label,
            "sum_insured": float(pp.sum_insured.value) if pp and pp.sum_insured.given else None,
            "sum_insured_source": pp.sum_insured.label if pp else "not provided",
            "fields": pp.field_table() if pp else [],
            "run": runnable(h), "not_run_because": why_not_run(h), "notes": h.notes})
    for p in hh.life:
        rows.append({
            "policy": p.id, "kind": "life", "name": p.name, "source": "schedule or typed",
            "insurer": p.insurer.value, "product_name": p.product_name.value,
            "uin": p.uin.value, "plan_type": p.plan_type.value,
            "plan_type_source": p.plan_type.label,
            "life_assured": (hh.members[p.life_assured].label
                             if p.life_assured is not None else None),
            "sum_assured": float(p.sum_assured.value) if p.sum_assured.given else None,
            "sum_assured_source": p.sum_assured.label,
            "start": p.start.value.isoformat() if p.start.given else None,
            "end": p.end.value.isoformat() if p.end.given else None,
            "see_also": ("ULIP / endowment true cost" if p.plan_type.value in
                         ("ulip", "endowment") else None),
            "notes": p.notes})
    return rows


def _totals(rows: list[dict]) -> dict:
    def add(k):
        return _r(sum((Decimal(str(r[k])) for r in rows), Decimal(0)))
    worst = max(rows, key=lambda r: (r["you_pay_high"], r["you_pay_low"]), default=None)
    return {"basket_bill": add("bill"), "basket_you_pay_low": add("you_pay_low"),
            "basket_you_pay_high": add("you_pay_high"), "claims": len(rows),
            "worst_claim": ({"member": worst["member"], "key": worst["key"],
                             "name": worst["name"], "bill": worst["bill"],
                             "you_pay_low": worst["you_pay_low"],
                             "you_pay_high": worst["you_pay_high"]} if worst else None)}


def underinsurance(hh: Household, today: date, price_level: Decimal) -> dict:
    basket, profile = household_basket(hh, price_level)
    steady = claim_runs(hh, basket, today)
    rows = _claim_rows(hh, basket, steady)
    rates = admission_rates(profile)
    members = _members(hh, rows, rates)
    real = claim_runs(hh, basket, today, real=True)
    periods, waiting = _waiting(hh, basket, steady, real, today)
    expected_lo = sum((Decimal(str(m["expected_you_pay_per_year_low"])) for m in members),
                      Decimal(0))
    expected_hi = sum((Decimal(str(m["expected_you_pay_per_year_high"])) for m in members),
                      Decimal(0))
    return {"price_level": float(price_level), "room_rate_per_day": float(basket.room_rate),
            "claims": rows, "members": members, "floaters": _floaters(hh, basket, steady,
                                                                       today),
            "waiting_periods": periods, "waiting_claims": waiting,
            "totals": {**_totals(rows), "expected_you_pay_per_year_low": float(expected_lo),
                       "expected_you_pay_per_year_high": float(expected_hi)},
            "basket_notes": basket.notes}


def portfolio(hh: Household, today: date) -> dict:
    if not hh.members:
        raise ValueError("household.members: at least one member is required")
    for h in hh.health:
        bad = [i for i in h.covers if not 0 <= i < len(hh.members)]
        if bad:
            raise ValueError(f"health {h.id}: covers {bad} are not members of the household")
    for p in hh.life:
        if p.life_assured is not None and not 0 <= p.life_assured < len(hh.members):
            raise ValueError(f"life {p.id}: life_assured {p.life_assured} is not a member")
    given = hh.price_level.given
    level = hh.price_level.value if given else PRICE_LEVELS[0]
    under = underinsurance(hh, today, level)
    sensitivity = []
    if not given:
        for pl in PRICE_LEVELS:
            t = under["totals"] if pl == level else underinsurance(hh, today, pl)["totals"]
            sensitivity.append({"price_level": float(pl), "basket_bill": t["basket_bill"],
                                "basket_you_pay_low": t["basket_you_pay_low"],
                                "basket_you_pay_high": t["basket_you_pay_high"]})
    assumptions = []
    if not given:
        assumptions.append(f"Price level not given: the figures are at {level}× the CGHS rate "
                           "(the schedule as printed), with 2× and 3× shown below.")
    if not hh.room_rate.given:
        assumptions.append(f"Room rate not given: Rs {ASSUMED_ROOM_RATE:,.0f} a day "
                           "(assumed, as in the advisor).")
    if not hh.plans_child.given:
        assumptions.append("Planning a child not stated: no delivery is in the basket.")
    return {
        "today": today.isoformat(), "policies": _policy_rows(hh),
        "renewals": renewals(hh, today), "premiums": premiums(hh),
        "overlaps": overlaps(hh, under["claims"]),
        "gaps": gaps(hh, under["claims"], under["waiting_claims"]),
        "underinsurance": under, "sensitivity": sensitivity,
        "life_cover": life_cover(hh), "assumptions": assumptions,
        "method": {
            "basket": ("The advisor's basket (docs/ADVISOR.md section 2): each member's likely "
                       f"claims priced from the {CGHS_SOURCE} × your price level."),
            "when": ("Each claim admitted on the report date, ages as today, as if cover had "
                     "run 48 months (every waiting period served); the waiting-period check "
                     "uses the start of continuous cover from your schedule."),
            "several_policies": rules.cite("multiple_indemnity"),
            "engine": "bima.engine.claims.adjudicate through bima.advisor.simulate.simulate"},
        "synthetic_note": SYNTHETIC_NOTE, "notice": NOTICE}
