"""The fit report (A1 step 2): eligible policies in the order of the user's criterion.

Decision support, not advice (plan Part 1 rule 3; owner decision L13). The
report filters by what can be checked (``eligibility``), runs the engine on
the household's basket (``simulate``), and orders by the criterion the user
picks. It never ranks by judgement: every position follows from one number
the user chose to sort by, ties broken by product name (case-insensitive),
and the criterion only reorders the listed set (ADVISOR.md section 4).

Each listed policy carries: out-of-pocket per basket claim and in total (with
each deduction's clause), the expected cost a year (NSS-weighted), the premium
or "premium not available", the eligibility conditions, the three terms to
watch (A3 market flags), the PED waiting period and its end date, the
insurer's scorecard (W1, not ranked), porting from the user's current policy
(W4) when one is given, and the trade-off against the next policy.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from ..household.basket import CGHS_SOURCE, Basket, admission_rates, personal_basket
from ..household.profile import (
    ASSUMED_ROOM_RATE,
    CRITERION_LABEL,
    PRICE_LEVELS,
    ROOM_SENSITIVITY,
    NeedsProfile,
)
from ..personal.estimate import add_months
from ..schemas.policy_spec import PolicySpec
from . import candidates as cand
from .eligibility import filter_eligible
from .premium import premium
from .simulate import PolicyRun, simulate

ROOT = Path(__file__).resolve().parents[3]
SCORECARD = ROOT / "results" / "w1_scorecard.json"
PORTING_TERMS = ROOT / "data" / "policy_specs" / "portability_terms.json"

NOTICE = ("This compares policies on your answers. It is not a recommendation by a licensed "
          "adviser. We take no commission and link only to insurers' own pages.")
NOTICE_HI = ("यह आपके जवाबों के आधार पर पॉलिसियों की तुलना है। यह किसी लाइसेंसधारी सलाहकार की "
             "सलाह नहीं है। हम कोई कमीशन नहीं लेते और केवल बीमा कंपनियों के अपने पेज से लिंक करते हैं।")
PRICE_NOTE = (f"Claims are priced from the {CGHS_SOURCE} (government package rates for "
              "Delhi/NCR, below what private hospitals charge) times your price level. No "
              "city-tier adjustment is made: no rule for one is on file, so your price level is "
              "the adjustment.")
TERMS_SHOWN = 3


# ----------------------------------------------------------------- the parts

def terms_to_watch(spec: PolicySpec) -> list[dict]:
    """A3's market flags, worst first (ADVISOR.md 7.11)."""
    from ..terms import market as mk
    flags = sorted(mk.default_market().flags(spec), key=lambda f: (-f.worse_than_pct, f.term))
    return [{"term": f.term, "label": f.label, "display": f.display, "reason": f.reason,
             "worse_than_pct": f.worse_than_pct, "n": f.n, "page": f.page, "quote": f.quote,
             "clause_id": f.clause_id} for f in flags[:TERMS_SHOWN]]


def ped_wait(spec: PolicySpec, start: date) -> dict:
    waits = [w for w in (spec.waiting_periods.value or []) if w.kind == "ped"]
    if not waits:
        return {"months": None, "ends": None, "citation": None,
                "note": "no pre-existing-disease waiting period was read from this policy"}
    w = waits[0]
    ev = next((e for e in spec.waiting_periods.evidence
               if e.clause_id == (w.exclusion_code or "Excl01")), None)
    return {"months": w.months, "ends": add_months(start, w.months).isoformat(),
            "citation": {"page": ev.page, "quote": ev.quote, "clause_id": ev.clause_id}
            if ev else None, "note": None}


@lru_cache(maxsize=1)
def _scorecard() -> dict:
    if not SCORECARD.exists():
        return {}
    return json.loads(SCORECARD.read_text(encoding="utf-8"))


def scorecard(insurer: str) -> dict:
    """The insurer's W1 card, as published: never a rank."""
    from ..scorecard.names import match
    data = _scorecard()
    if not data:
        return {"available": False, "reason": "results/w1_scorecard.json is not on this machine"}
    words = insurer.replace("_", " ")
    entity = match(words) or match(f"{words} insurance")
    card = data["insurers"].get(entity.name) if entity else None
    if card is None:
        return {"available": False, "reason": f"no scorecard entry matches {insurer!r}"}
    return {"available": True, "entity": card["entity"],
            "published": [{k: p.get(k) for k in ("figure", "display", "definition", "period",
                                                  "form", "page", "source_url")}
                          for p in card.get("published") or []],
            "ombudsman_awards": card.get("ombudsman_awards") or {},
            "not_published": {k: v.get("status") for k, v in
                              (card.get("not_published") or {}).items()},
            "warning": data.get("warning"), "order": "not ranked"}


@lru_cache(maxsize=1)
def _porting_terms() -> dict:
    if not PORTING_TERMS.exists():
        return {}
    return json.loads(PORTING_TERMS.read_text(encoding="utf-8"))["terms"]


def _terms_for(doc_id: str) -> dict:
    for key, t in _porting_terms().items():
        if key.endswith(f"__{doc_id}.json"):
            return t
    return {}


def porting(target: PolicySpec, profile: NeedsProfile, today: date) -> dict | None:
    """W4 on this policy as the one ported to, from the user's current policy."""
    if not profile.current_policy.given:
        return None
    from ..porting.credit import porting_window, waiting_credit
    cur = profile.current_policy.value
    if cur.doc_id == target.doc_id:
        return {"same_policy": True}
    new_si = profile.sum_insured.value
    old_si = cur.sum_insured if cur.sum_insured is not None else new_si
    tgt, src = _terms_for(target.doc_id), _terms_for(cur.doc_id)
    enhanced = tgt.get("enhanced_si_restarts")
    out: dict = {"same_policy": False, "waiting_periods": None, "window": None,
                 "increase_restarts_waits": enhanced or {
                     "status": "the new policy's wording does not say; ask the insurer"},
                 "credits": src.get("credits") or {
                     "status": "your current policy's clause does not list them"}}
    if cur.continuous_months is not None:
        waits = waiting_credit(target, continuous_months=cur.continuous_months,
                               old_sum_insured=float(old_si), new_sum_insured=float(new_si),
                               enhanced_restarts=bool(enhanced))
        out["waiting_periods"] = [
            {"kind": w.kind, "exclusion_code": w.exclusion_code,
             "new_policy_months": w.new_policy_months, "served_months": w.served_months,
             "remaining_months": w.remaining_on_ported_si,
             "remaining_on_increase_months": w.remaining_on_enhanced_si} for w in waits]
    else:
        out["waiting_periods_note"] = "tell us how many months of continuous cover you have"
    window_src = src.get("window") or tgt.get("window")
    if window_src and cur.renewal_date is not None:
        w = window_src["value"]
        win = porting_window(cur.renewal_date, at_least_days=w["at_least_days"],
                             not_earlier_than_days=w["not_earlier_than_days"], today=today)
        out["window"] = {"opens": win.opens.isoformat(), "closes": win.closes.isoformat(),
                         "open_today": win.open_today, "page": window_src["page"],
                         "quote": window_src["quote"]}
    return out


def expected_per_year(run: PolicyRun, rates: list[dict]) -> Decimal:
    """ADVISOR.md 2 and 7.8: NSS-weighted out-of-pocket a year, plus one delivery."""
    total = Decimal(0)
    for r in rates:
        own = [c.you_pay for c in run.claims
               if c.claim.member_index == r["member_index"] and not c.claim.rule.is_maternity]
        if own:
            total += r["per_year"] * sum(own, Decimal(0)) / len(own)
    births = [c.you_pay for c in run.claims if c.claim.rule.is_maternity]
    if births:
        total += sum(births, Decimal(0)) / len(births)
    return total.quantize(Decimal("1"))


def _sort_key(criterion: str, entry: dict) -> tuple:
    name = (entry["product"].lower(), entry["doc_id"])
    if criterion == "lowest_premium":
        p = entry["premium"]
        return (0, p["amount"], *name) if p["known"] else (1, 0, *name)
    if criterion == "lowest_expected_out_of_pocket":
        return (entry["expected_you_pay_per_year"], *name)
    return (entry["total_you_pay"], *name)


def order(entries: list[dict], criterion: str) -> list[dict]:
    """Sort by the user's criterion; ties by product name (case-insensitive), then
    document id (ADVISOR.md section 4)."""
    return sorted(entries, key=lambda e: _sort_key(criterion, e))


def _tradeoff(a: dict, b: dict, criterion: str) -> dict:
    diffs = [(abs(x["you_pay"] - y["you_pay"]), i, x, y)
             for i, (x, y) in enumerate(zip(a["claims"], b["claims"], strict=True))]
    biggest = max(diffs, key=lambda d: (d[0], -d[1])) if diffs else None
    prem = None
    if a["premium"]["known"] and b["premium"]["known"]:
        prem = round(a["premium"]["amount"] - b["premium"]["amount"], 2)
    tied = _sort_key(criterion, a)[:-2] == _sort_key(criterion, b)[:-2]
    return {"next_doc_id": b["doc_id"], "next_product": b["product"],
            # Equal on the criterion: the two are in name order, nothing more.
            "tied_on_criterion": tied,
            "difference_you_pay": round(a["total_you_pay"] - b["total_you_pay"], 2),
            "difference_premium": prem,
            "driven_by": None if not biggest or biggest[0] == 0 else {
                "claim": biggest[2]["name"], "member_index": biggest[2]["member_index"],
                "you_pay": biggest[2]["you_pay"], "next_you_pay": biggest[3]["you_pay"]}}


# --------------------------------------------------------------- the report

def _runs(specs: dict[str, PolicySpec], basket: Basket, profile: NeedsProfile, start: date
          ) -> dict[str, PolicyRun]:
    planned = profile.planned_delivery.value if profile.planned_delivery.given else None
    si = profile.sum_insured.value
    return {d: simulate(s, basket, sum_insured=si, start=start, planned_delivery=planned)
            for d, s in specs.items()}


def fit_report(profile: NeedsProfile, *, today: date | None = None,
               doc_ids: list[str] | None = None) -> dict:
    """The fit report for this profile. ``doc_ids`` restricts the candidates
    (tests use it to check a policy's numbers do not depend on the others)."""
    today = today or date.today()
    missing = profile.missing()
    if missing:
        return {"ready": False, "missing": missing, "notice": NOTICE, "notice_hi": NOTICE_HI}
    start = profile.start_date.value if profile.start_date.given else today
    criterion = profile.criterion_value()
    levels = [profile.price_level.value] if profile.price_level.given else list(PRICE_LEVELS)
    rooms = ([profile.room_rate.value] if profile.room_rate.given
             else [ASSUMED_ROOM_RATE, *ROOM_SENSITIVITY])
    pool = [c for c in cand.candidates() if doc_ids is None or c.doc_id in doc_ids]
    specs = {c.doc_id: cand.load(c.doc_id) for c in pool}
    rates = admission_rates(profile)

    basket = personal_basket(profile, price_level=levels[0], room_rate=rooms[0])
    runs = _runs(specs, basket, profile, start)
    entries, excluded = [], []
    for c in pool:
        spec, run = specs[c.doc_id], runs[c.doc_id]
        elig = filter_eligible(spec, profile, start)
        entry = {
            **c.as_dict(), "source_kind": spec.source_kind,
            "eligibility": elig.as_dict(),
            "claims": [r.as_dict() for r in run.claims],
            "total_bill": float(run.total_bill), "total_you_pay": float(run.total_you_pay),
            "expected_you_pay_per_year": float(expected_per_year(run, rates)),
            "premium": premium(spec, profile),
            "terms_to_watch": terms_to_watch(spec),
            "ped_waiting_period": ped_wait(spec, start),
            "scorecard": scorecard(c.insurer),
            "porting": porting(spec, profile, today),
        }
        (excluded if elig.status == "not_eligible" else entries).append(entry)
    listed = order(entries, criterion)
    for a, b in zip(listed, listed[1:], strict=False):
        a["tradeoff"] = _tradeoff(a, b, criterion)
    if listed:
        listed[-1]["tradeoff"] = None
    for i, e in enumerate(listed, start=1):
        e["position"] = i

    sensitivity = _sensitivity(profile, specs, rates, start, criterion, levels, rooms,
                               [e["doc_id"] for e in listed])
    counts = {"candidates": len(pool), "listed": len(listed),
              "eligible": sum(1 for e in listed if e["eligibility"]["status"] == "eligible"),
              "unconfirmed": sum(1 for e in listed
                                 if e["eligibility"]["status"] == "unconfirmed"),
              "not_eligible": len(excluded)}
    return {
        "ready": True, "missing": [], "criterion": criterion,
        "criterion_label": CRITERION_LABEL[criterion],
        "start_date": start.isoformat(), "computed_on": today.isoformat(),
        "price_level": float(levels[0]), "room_rate_per_day": float(rooms[0]),
        "assumptions": _assumptions(profile, levels, rooms, start, today),
        "basket": {"claims": [c.as_dict() for c in basket.claims],
                   "total_bill": float(basket.total), "notes": basket.notes,
                   "price_note": PRICE_NOTE,
                   "admission_rates": [{"member_index": r["member_index"],
                                        "per_year": float(r["per_year"]),
                                        "citation": r["citation"]} for r in rates]},
        "policies": listed,
        "not_eligible": sorted(excluded, key=lambda e: (e["product"].lower(), e["doc_id"])),
        "sensitivity": sensitivity, "counts": counts,
        "candidates_source": cand.provenance(),
        "premium_note": ("Premiums are shown only where you typed your quote or an insurer's "
                         "printed table matches your household exactly."),
        "notice": NOTICE, "notice_hi": NOTICE_HI,
        "not_shown": ["a recommendation", "a ranking by our judgement", "commission"],
    }


def _assumptions(profile, levels, rooms, start, today) -> list[str]:
    out = []
    if not profile.price_level.given:
        out.append("Price level not given: figures are at 1x the CGHS rate; the order at 2x "
                   "and 3x is shown below.")
    if not profile.room_rate.given:
        out.append("Room rate not given: Rs 5,000 a day is assumed; the order at Rs 3,000 and "
                   "Rs 8,000 is shown below.")
    if not profile.sector.given:
        out.append("Admission rates are NSS 75 urban rates (you did not say rural).")
    if not profile.start_date.given:
        out.append(f"The new policy is taken to start on {start.isoformat()}, the day this was "
                   "computed.")
    if any(m.sex is None for m in profile.members.value or []):
        out.append("For members whose sex is not given, NSS rates for all persons are used.")
    out.append("Each claim is priced in the policy's fifth year, with every waiting period "
               "served, unless a planned date is given.")
    return out


def _sensitivity(profile, specs, rates, start, criterion, levels, rooms, headline) -> dict:
    """Whether the order of the listed policies changes at the other price
    levels and room rates (ADVISOR.md section 2)."""
    listed = set(headline)
    sub = {d: specs[d] for d in headline}
    products = {c.doc_id: c.product for c in cand.candidates()}
    variants = [(lvl, rooms[0]) for lvl in levels[1:]] + [(levels[0], r) for r in rooms[1:]]
    out = []
    for lvl, room in variants:
        basket = personal_basket(profile, price_level=lvl, room_rate=room)
        runs = _runs(sub, basket, profile, start)
        rows = [{"doc_id": d, "product": products[d],
                 "total_you_pay": float(runs[d].total_you_pay),
                 "expected_you_pay_per_year": float(expected_per_year(runs[d], rates)),
                 "premium": premium(specs[d], profile)} for d in listed]
        o = [e["doc_id"] for e in order(rows, criterion)]
        moved = sum(1 for a, b in zip(o, headline, strict=True) if a != b)
        out.append({"price_level": float(lvl), "room_rate_per_day": float(room),
                    "order": o, "positions_changed": moved, "same_order": moved == 0})
    return {"headline": {"price_level": float(levels[0]),
                         "room_rate_per_day": float(rooms[0])},
            "variants": out}
