"""A7 — the true-cost check: IRR per scenario, charges, and term plus an index fund.

Input: one :class:`~bima.ulip.illustration.Illustration` and the user's
assumptions. Output: a JSON-ready dict where every number is computed here by
``bima.ulip.finance`` from the illustration's own figures, and every
assumption is listed with its value, its default and where the default came
from (BUILD_PLAN V4 step 5: "Show every assumption").
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from . import finance, flags, products, source
from .illustration import Illustration, Scenario, inr, problems


class Assumptions(BaseModel):
    """What the user may change. Defaults are stated, and none is a regulation."""
    term_premium: float | None = Field(
        None, ge=0, description="yearly premium of a term plan the user was quoted; none is assumed")
    term_cover: float | None = Field(None, ge=0, description="defaults to the sum assured")
    term_years: int | None = Field(None, ge=1, le=100, description="defaults to the policy term")
    expense_ratio_pct: float = Field(1.0, ge=0, le=5)
    income: float | None = Field(None, gt=0, description="yearly income, only if the user gives it")
    # Judgement thresholds for the red flags (labelled as judgement on screen).
    max_age_at_maturity: int = Field(60, ge=18, le=100)
    retirement_age: int = Field(60, ge=18, le=100)
    premium_income_max_pct: float = Field(10.0, gt=0, le=100)
    irr_gap_pp: float = Field(1.0, ge=0, le=20)
    net_yield_gap_pp: float = Field(0.5, ge=0, le=20)
    # What the user says happened at the sale. None means "not asked / not said".
    told_guaranteed: bool | None = None
    told_deposit: bool | None = None
    sold_at_bank: bool | None = None


#: Where each default comes from. Not one of them is a rule; the screen says so.
DEFAULTS_BASIS = {
    "expense_ratio_pct": ("assumption", "Not from a source. Index funds' expense ratios vary; "
                          "1% a year is set high so as not to flatter the alternative. Enter your fund's."),
    "term_premium": ("input", "Your own term quote. None is assumed: without one, the screen "
                     "shows the most a term plan could cost before the policy comes out ahead."),
    "term_cover": ("input", "Defaults to the policy's sum assured, so the cover is like for like."),
    "term_years": ("input", "Defaults to the policy term."),
    "income": ("input", "Only used for the premium-to-income flag; never stored."),
    "max_age_at_maturity": ("judgement", "Not a regulation: the age past which a long policy "
                            "term is worth questioning."),
    "retirement_age": ("judgement", "Not a regulation: used for the lock-in flag."),
    "premium_income_max_pct": ("judgement", "Not a regulation: a premium above this share of "
                               "income is worth questioning."),
    "irr_gap_pp": ("judgement", "Not a regulation: how far below the alternative's return the "
                   "policy's IRR must be to raise a flag."),
    "net_yield_gap_pp": ("judgement", "Not a regulation: how far the printed net yield may sit "
                         "above the computed IRR before it is pointed out."),
}

CONVENTIONS = [
    "Premiums are paid at the start of each policy year; benefits at the end of the year shown.",
    "IRR is the yearly rate at which what you pay and what you get back balance exactly. It "
    "includes every charge, because it uses the fund or benefit the illustration shows.",
    "The alternative spends exactly what the policy costs you each year: a term plan's premium, "
    "and the rest into an index fund at the same gross return less the expense ratio.",
    "Taxes are not modelled on either side, and the index fund's returns are not guaranteed.",
]


def _maturity(ill: Illustration, sc: Scenario) -> tuple[float | None, str]:
    last = sc.row(ill.policy_term)
    if last is None:
        return None, f"the illustration has no row for year {ill.policy_term}"
    if last.maturity_benefit:
        return float(last.maturity_benefit), f"maturity benefit, year {ill.policy_term}"
    if ill.kind == "linked" and last.fund_end is not None:
        return float(last.fund_end), f"fund at end of year {ill.policy_term}"
    return None, f"no maturity benefit or fund value in year {ill.policy_term}"


def _pct(x: float | None, places: int = 2) -> float | None:
    return None if x is None else round(x * 100, places)


def _surrender(ill: Illustration, sc: Scenario, outlays: list[float]) -> list[dict]:
    out = []
    for r in sc.rows:
        if r.surrender is None or r.year >= ill.policy_term:
            continue
        if ill.kind == "linked" and r.year < 5:
            # Linked plans pay nothing out before the end of year 5 (54.2).
            continue
        benefits = {x.year: x.survival_benefit for x in sc.rows
                    if x.survival_benefit and x.year < r.year}
        benefits[r.year] = benefits.get(r.year, 0) + r.surrender
        rate = finance.irr(finance.policy_flows(outlays[:r.year], benefits))
        out.append({"year": r.year, "value": r.surrender, "irr_pct": _pct(rate),
                    "paid_in": sum(outlays[:r.year])})
    return out


def _charges(ill: Illustration, sc: Scenario, outlays: list[float],
             maturity: float | None) -> dict:
    paid = sum(outlays)
    base = {"premiums_total": paid}
    if sc.gross_pct is not None and maturity is not None:
        nc = finance.fv_no_charges(outlays, gross_pct=sc.gross_pct, years=ill.policy_term)
        base.update(no_charge_value=round(nc), cost_at_maturity=round(nc - maturity),
                    cost_note=(f"Your premiums at {sc.gross_pct:g}% a year with nothing taken "
                               f"out would reach ₹{inr(nc)} by year {ill.policy_term}; the "
                               f"illustration shows ₹{inr(maturity)}. The gap is what charges, "
                               "life cover and (for a with-profits plan) the insurer's share "
                               "cost you, with the growth they would have earned."))
    if ill.kind != "linked":
        return {**base, "available": False,
                "reason": ("Non-linked illustrations (Schedule B, Annexures 4 and 6) show "
                           "benefits, not charges, so no breakdown can be read from them.")}
    keys = ("mortality", "other_charges", "gst", "premium_allocation", "policy_admin",
            "guarantee", "fmc")
    totals = {k: sum(getattr(r, k) or 0 for r in sc.rows) for k in keys}
    have = {k: any(getattr(r, k) is not None for r in sc.rows) for k in keys}
    totals = {k: (round(v) if have[k] else None) for k, v in totals.items()}
    total = sum(totals[k] or 0 for k in ("mortality", "other_charges", "gst"))
    return {**base, "available": True, "totals": totals, "total": round(total),
            "total_pct_of_premiums": round(100 * total / paid, 1) if paid else None,
            "part_b": have["premium_allocation"] or have["fmc"],
            "reason": None if (have["premium_allocation"] or have["fmc"]) else
            ("Part A only: 'other charges' is not broken down (Part B gives premium allocation, "
             "administration, guarantee and fund management charges separately).")}


def _alternative(ill: Illustration, sc: Scenario, outlays: list[float], maturity: float | None,
                 a: Assumptions, gross: float) -> dict:
    years = ill.policy_term
    term_years = a.term_years or years
    cover = a.term_cover if a.term_cover is not None else ill.sum_assured
    withdrawals = {r.year: r.survival_benefit for r in sc.rows if r.survival_benefit}
    kw = dict(term_years=term_years, gross_pct=gross, expense_pct=a.expense_ratio_pct,
              years=years, withdrawals=withdrawals)
    out = {"gross_pct": gross, "expense_pct": a.expense_ratio_pct,
           "net_pct": round(gross - a.expense_ratio_pct, 4),
           "term_cover": cover, "term_years": term_years, "term_premium": a.term_premium,
           "policy_value": maturity, "break_even_term_premium": None, "final_value": None,
           "difference": None, "alternative_irr_pct": None, "shortfall_years": [],
           "death_benefits": []}
    if maturity is None:
        return out
    be = finance.break_even_term_premium(outlays, target_final=maturity, **kw)
    out["break_even_term_premium"] = round(be)
    out["break_even_note"] = (
        f"At {gross:g}% gross, a term plan for ₹{inr(cover)} of cover would have to cost more "
        f"than ₹{inr(be)} a year for this policy to come out ahead." if be > 0 else
        f"At {gross:g}% gross, even free term cover would leave the index fund short of this "
        "policy's value, under these assumptions.") if cover else None
    if a.term_premium is None:
        return out
    alt = finance.alternative(outlays, term_premium=a.term_premium, **kw)
    out.update(final_value=round(alt.final_value), difference=round(alt.final_value - maturity),
               shortfall_years=alt.shortfall_years)
    flows = finance.policy_flows(outlays, {**withdrawals,
                                           years: withdrawals.get(years, 0) + alt.final_value})
    out["alternative_irr_pct"] = _pct(finance.irr(flows))
    for r in sc.rows:
        if r.death_benefit is None:
            continue
        fund = alt.fund_by_year[r.year - 1]
        out["death_benefits"].append({
            "year": r.year, "policy": r.death_benefit,
            "alternative": round((cover or 0) * (r.year <= term_years) + max(fund, 0.0))})
    return out


def _scenario(ill: Illustration, sc: Scenario, outlays: list[float], a: Assumptions) -> dict:
    maturity, from_ = _maturity(ill, sc)
    benefits = {r.year: r.survival_benefit for r in sc.rows if r.survival_benefit}
    if maturity is not None:
        benefits[ill.policy_term] = benefits.get(ill.policy_term, 0) + maturity
    rate = finance.irr(finance.policy_flows(outlays, benefits)) if maturity is not None else None
    irr_pct = _pct(rate)
    printed = sc.printed_net_yield_pct
    res = {
        "label": sc.label, "gross_pct": sc.gross_pct, "maturity_value": maturity,
        "maturity_from": from_, "irr_pct": irr_pct,
        "irr_note": None if rate is not None else f"IRR not computed: {from_}",
        "printed_net_yield_pct": printed,
        "net_yield_gap_pp": round(printed - irr_pct, 2) if printed is not None and irr_pct is not None else None,
        "reduction_in_yield_pp": round(sc.gross_pct - irr_pct, 2) if sc.gross_pct is not None and irr_pct is not None else None,
        "printed_reduction_in_yield_pp": round(sc.gross_pct - printed, 2) if printed is not None and sc.gross_pct else None,
        "surrender": _surrender(ill, sc, outlays),
        "charges": _charges(ill, sc, outlays, maturity),
    }
    grosses = [sc.gross_pct] if sc.gross_pct is not None else list(source.GROSS_RATES_PCT)
    res["alternatives"] = [_alternative(ill, sc, outlays, maturity, a, g) for g in grosses]
    return res


def _assumption_rows(ill: Illustration, a: Assumptions) -> list[dict]:
    defaults = Assumptions().model_dump()
    defaults.update(term_cover=ill.sum_assured, term_years=ill.policy_term)
    out = []
    for key, (kind, basis) in DEFAULTS_BASIS.items():
        value = getattr(a, key)
        out.append({"key": key, "kind": kind, "basis": basis,
                    "value": defaults[key] if value is None else value,
                    "default": defaults[key]})
    return out


def analyse(ill: Illustration, a: Assumptions | None = None) -> dict:
    a = a or Assumptions()
    outlays = ill.outlays()
    scenarios = [_scenario(ill, sc, outlays, a) for sc in ill.scenarios]
    product = None
    if ill.uin:
        product = {"uin": ill.uin.upper(), "decoded": products.decode(ill.uin),
                   "listed": products.listed(ill.uin), "lifespec": products.lifespec(ill.uin),
                   "lifespec_note": products.lifespec_note()}
    out = {
        "disclaimer": source.DISCLAIMER,
        "illustrative_only": source.ILLUSTRATIVE_ONLY if ill.kind == "linked" else None,
        "synthetic": ill.synthetic,
        "synthetic_note": ("Synthetic illustration built for the demo: not a real policy's "
                           "figures.") if ill.synthetic else None,
        "illustration": ill.model_dump(),
        "warnings": problems(ill),
        "conventions": CONVENTIONS,
        "premiums_total": sum(outlays),
        "outlays": outlays,
        "scenarios": scenarios,
        "assumptions": _assumption_rows(ill, a),
        "product": product,
        "net_yield_rule": source.cite("annexure_1_net_yield") if ill.kind == "linked" else None,
    }
    out["flags"] = flags.evaluate(ill, out, a)
    return out
