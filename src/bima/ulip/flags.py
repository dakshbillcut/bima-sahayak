"""A7 / W5 — mis-selling red flags, each with the rule or the evidence behind it.

Every flag says which of three kinds of support it has, and shows it:

* **regulation**: a clause quoted from an IRDAI document (``bima.ulip.source``,
  each quote checked on its page by ``tests/test_ulip_source.py``);
* **W5 evidence**: how often the flag's phrases appear in Ombudsman life
  awards registered as mis-selling, against other life awards
  (``results/w5_misselling_flags.json``, Track B; mentions, not findings);
* **judgement**: a threshold that is nobody's rule. These are labelled as
  such and the user can change them on screen (BUILD_PLAN W5 step 2).

A flag is ``raised``, ``clear``, or ``not_checked`` with the reason (usually
an input the user has not given). Nothing is guessed to fill a gap.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import source
from .illustration import inr

ROOT = Path(__file__).resolve().parents[3]
W5 = ROOT / "results" / "w5_misselling_flags.json"
W5_REPORT = "reports/W5_misselling_research.md"


@lru_cache(maxsize=1)
def _w5() -> dict:
    return json.loads(W5.read_text(encoding="utf-8")) if W5.exists() else {}


def w5(name: str) -> dict | None:
    d = _w5()
    row = d.get("red_flags", {}).get(name)
    if not row:
        return None
    ms, other = row["mis_selling"], row["other_life"]
    return {"phrase_family": name, "pattern": d.get("patterns", {}).get(name),
            "mis_selling": {"mentions": ms["mentions"], "of": ms["of"],
                            "share_pct": round(100 * ms["share"], 1),
                            "wilson95_pct": [round(100 * x, 1) for x in ms["wilson95"]]},
            "other_life": {"mentions": other["mentions"], "of": other["of"],
                           "share_pct": round(100 * other["share"], 1),
                           "wilson95_pct": [round(100 * x, 1) for x in other["wilson95"]]},
            "ratio": row["ratio"], "source": "results/w5_misselling_flags.json",
            "report": W5_REPORT,
            "caveat": ("A mention is the phrase anywhere in the award, by either party or the "
                       "Ombudsman; it is not a finding that the flag applied. 'Mis-selling' is "
                       "how the complaint was registered, not what was decided.")}


def _flag(fid: str, title: str, status: str, detail: str, *, rules=(), w5_name=None,
          threshold=None) -> dict:
    basis = (["regulation"] if rules else []) + (["W5 evidence"] if w5_name else []) + \
            (["judgement"] if threshold else [])
    return {"id": fid, "title": title, "status": status, "detail": detail, "basis": basis,
            "rules": [source.cite(r) for r in rules], "w5": w5(w5_name) if w5_name else None,
            "threshold": threshold}


def _judgement(key: str, value, label: str) -> dict:
    return {"key": key, "value": value, "kind": "judgement", "label": label}


def evaluate(ill, res: dict, a) -> list[dict]:
    out = []
    by = {s["label"]: s for s in res["scenarios"]}
    paid_per_year = max(res["outlays"]) if res["outlays"] else 0.0

    # 1. Term running past a stated age.
    th = _judgement("max_age_at_maturity", a.max_age_at_maturity, "age at maturity")
    if ill.age is None:
        out.append(_flag("term_past_age", "Policy runs past a stated age", "not_checked",
                         "The illustration does not give the life assured's age.",
                         rules=["suitability_assessment"], w5_name="buyer elderly or retired",
                         threshold=th))
    else:
        end = ill.age + ill.policy_term
        raised = end > a.max_age_at_maturity
        out.append(_flag(
            "term_past_age", "Policy runs past a stated age", "raised" if raised else "clear",
            f"Age {ill.age} plus a {ill.policy_term}-year term ends at age {end}"
            + (f", past {a.max_age_at_maturity}." if raised else
               f", within {a.max_age_at_maturity}."),
            rules=["suitability_assessment"], w5_name="buyer elderly or retired", threshold=th))

    # 2. Five-year lock-in for a buyer near retirement.
    th = _judgement("retirement_age", a.retirement_age, "retirement age")
    if ill.kind != "linked":
        out.append(_flag("lock_in_near_retirement", "Five-year lock-in close to retirement",
                         "clear", "Not a linked plan: the five-year lock-in does not apply.",
                         rules=["lock_in"], threshold=th))
    elif ill.age is None:
        out.append(_flag("lock_in_near_retirement", "Five-year lock-in close to retirement",
                         "not_checked", "The illustration does not give the age.",
                         rules=["lock_in", "54.2"], w5_name="long premium term or lock-in",
                         threshold=th))
    else:
        raised = ill.age + 5 >= a.retirement_age
        out.append(_flag(
            "lock_in_near_retirement", "Five-year lock-in close to retirement",
            "raised" if raised else "clear",
            f"Nothing can be withdrawn until age {ill.age + 5}"
            + (f", at or after the retirement age of {a.retirement_age}." if raised
               else f", before the retirement age of {a.retirement_age}."),
            rules=["lock_in", "54.2"], w5_name="long premium term or lock-in", threshold=th))

    # 3. Premium as a share of income (only if the user gives income).
    th = _judgement("premium_income_max_pct", a.premium_income_max_pct, "% of income")
    if not a.income:
        out.append(_flag("premium_vs_income", "Premium is a large share of income",
                         "not_checked", "Enter a yearly income to check this. It is not stored.",
                         rules=["affordability", "financial_underwriting"],
                         w5_name="premium unaffordable for income", threshold=th))
    else:
        share = 100 * paid_per_year / a.income
        raised = share > a.premium_income_max_pct
        out.append(_flag(
            "premium_vs_income", "Premium is a large share of income",
            "raised" if raised else "clear",
            f"₹{inr(paid_per_year)} a year is {share:.1f}% of an income of ₹{inr(a.income)}"
            f" ({'above' if raised else 'within'} {a.premium_income_max_pct:g}%), every year "
            f"for {ill.premium_term} years.",
            rules=["affordability", "financial_underwriting"],
            w5_name="premium unaffordable for income", threshold=th))

    # 4. Life cover against the regulatory minimum: the rule is not in the supplied files.
    multiple = (ill.sum_assured / ill.annual_premium) if ill.sum_assured else None
    out.append(_flag(
        "cover_multiple", "Life cover against the regulatory minimum", "not_checked",
        ("The minimum sum assured is set in clause 3 of Schedule I of the IRDAI (Insurance "
         "Products) Regulations, 2024 (the Life Products master circular, clause 36, refers to "
         "it). That regulation is not among the documents the project holds, so the minimum is "
         "not checked here."
         + (f" This policy's sum assured is {multiple:.1f} times its annualised premium."
            if multiple else " The sum assured is not stated.")),
        rules=["36"], w5_name="life cover far below premium paid"))

    # 5. IRR far below term plus index fund.
    th = _judgement("irr_gap_pp", a.irr_gap_pp, "percentage points")
    pairs = []
    for s in res["scenarios"]:
        for alt in s["alternatives"]:
            if s["irr_pct"] is not None and alt["alternative_irr_pct"] is not None:
                pairs.append((s["label"], alt["gross_pct"], s["irr_pct"],
                              alt["alternative_irr_pct"]))
    if not pairs:
        be = [f"{alt['gross_pct']:g}%: ₹{inr(alt['break_even_term_premium'])}"
              for s in res["scenarios"] for alt in s["alternatives"]
              if alt.get("break_even_term_premium") is not None]
        out.append(_flag("irr_below_alternative", "Return far below term cover plus an index fund",
                         "not_checked",
                         "Enter the yearly premium of a term plan you were quoted to compare. "
                         + ("Break-even term premium " + "; ".join(be) + "." if be else ""),
                         threshold=th))
    else:
        worst = max(pairs, key=lambda p: p[3] - p[2])
        gap = worst[3] - worst[2]
        raised = gap > a.irr_gap_pp
        out.append(_flag(
            "irr_below_alternative", "Return far below term cover plus an index fund",
            "raised" if raised else "clear",
            f"At {worst[1]:g}% gross ({worst[0]} scenario) the policy returns {worst[2]:.2f}% a "
            f"year and the alternative {worst[3]:.2f}%: {gap:+.2f} points"
            f" ({'more' if raised else 'not more'} than {a.irr_gap_pp:g}).", threshold=th))

    # 6. "Guaranteed" said at the sale, but the illustration's benefits are not guaranteed.
    nonguaranteed = ill.kind == "linked" or any(s.label in ("4%", "8%") for s in ill.scenarios)
    if a.told_guaranteed is None:
        out.append(_flag("guaranteed_wording", "Told returns were guaranteed", "not_checked",
                         "Were you told the returns or maturity amount were guaranteed? Answer "
                         "on screen to check this against the illustration.",
                         rules=["schedule_b_5", "mis_selling_b"],
                         w5_name="guaranteed returns promised"))
    else:
        raised = bool(a.told_guaranteed) and nonguaranteed
        out.append(_flag(
            "guaranteed_wording", "Told returns were guaranteed", "raised" if raised else "clear",
            ("You were told the returns were guaranteed, but this illustration shows them only "
             "at assumed rates of 4% and 8%, which are not guaranteed.") if raised else
            ("The illustration's benefits are stated as guaranteed." if a.told_guaranteed else
             "You were not told the returns were guaranteed."),
            rules=["schedule_b_5", "mis_selling_b"], w5_name="guaranteed returns promised"))

    # 7. Presented as a deposit or a one-time payment, but premiums run for years.
    if a.told_deposit is None:
        out.append(_flag("deposit_framing", "Presented as a deposit or a one-time payment",
                         "not_checked", "Was it presented as a fixed deposit or a one-time "
                         "payment? Answer on screen to check.", rules=["mis_selling_b"],
                         w5_name="sold as a deposit or a one-time payment"))
    else:
        raised = bool(a.told_deposit) and (ill.premium_term > 1 or ill.kind == "linked")
        out.append(_flag(
            "deposit_framing", "Presented as a deposit or a one-time payment",
            "raised" if raised else "clear",
            (f"It is an insurance policy with premiums for {ill.premium_term} years"
             + (" and a five-year lock-in" if ill.kind == "linked" else "")
             + ", not a deposit.") if raised else "Not presented as a deposit.",
            rules=["mis_selling_b"], w5_name="sold as a deposit or a one-time payment"))

    # 8. Sold at a bank: W5 context only.
    if a.sold_at_bank is not None:
        out.append(_flag("sold_at_bank", "Sold at a bank branch",
                         "raised" if a.sold_at_bank else "clear",
                         "Context, not a fault: bank-sold policies appear somewhat more often in "
                         "mis-selling complaints." if a.sold_at_bank else "Not sold at a bank.",
                         w5_name="sold by a bank official"))

    # 9. The printed net yield leaves out mortality: point out a gap.
    eight = by.get("8%")
    if eight and eight["net_yield_gap_pp"] is not None:
        gap = eight["net_yield_gap_pp"]
        th = _judgement("net_yield_gap_pp", a.net_yield_gap_pp, "percentage points")
        raised = gap > a.net_yield_gap_pp
        out.append(_flag(
            "net_yield_gap", "Printed net yield above the real return",
            "raised" if raised else "clear",
            f"The illustration prints a net yield of {eight['printed_net_yield_pct']:.2f}% at 8%; "
            f"over your actual cash flows the return is {eight['irr_pct']:.2f}% ({gap:+.2f} "
            "points). The printed figure leaves out mortality and some other charges by IRDAI's "
            "own definition.", rules=["annexure_1_net_yield"], threshold=th))

    # 10-11. The UIN against IRDAI's list, and LifeSpec's free look.
    p = res.get("product")
    if p:
        if p["decoded"] is None:
            out.append(_flag("uin", "UIN is not in IRDAI's format", "raised",
                             f"'{p['uin']}' does not follow the ten-character UIN format.",
                             rules=["84_C2"]))
        else:
            mismatch = p["decoded"]["linked"] != (ill.kind == "linked")
            listed = p["listed"]
            msg = (f"The UIN marks a {p['decoded']['nature']}, but the illustration is "
                   f"{'linked' if ill.kind == 'linked' else 'non-linked'}. " if mismatch else "")
            msg += (f"IRDAI's list shows '{listed['product_name']}' ({listed['insurer']}), "
                    f"status {listed['status']}." if listed else
                    "This UIN is not on IRDAI's list of life products as downloaded on "
                    "15 Nov 2026.")
            out.append(_flag("uin", "UIN checked against IRDAI's list",
                             "raised" if mismatch or not listed else "clear", msg,
                             rules=["84_C2"]))
        looks = [d["free_look_days"] for d in p.get("lifespec") or []
                 if d["free_look_days"]["value"] is not None]
        if looks:
            days = looks[0]["value"]
            out.append(_flag(
                # Under 30 is not raised: 389 of 721 held documents give 15 days, most
                # written before the 2024 circular, and the sale date is not asked.
                "free_look", "Free-look period", "clear" if days >= 30 else "not_checked",
                f"The policy document gives {days:g} days (page {looks[0]['page']}: "
                f"\"{looks[0]['quote']}\"). The 2024 master circular gives 30 days"
                + ("." if days >= 30 else "; whether the shorter period applied depends on when "
                   "the policy was sold, which is not asked here.")
                + " Read by LifeSpec, not checked by a person.",
                rules=["free_look"]))
    return out
