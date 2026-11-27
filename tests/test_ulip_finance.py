"""A7: the deterministic finance. Known answers first, then relations that must hold.

Closed forms used below (worked by the A7 agent, then confirmed by Excel's IRR
in ``tests/data/ulip_irr_excel.json``):

* 100 paid now, 200 back after 10 years: r = 2 ** (1/10) - 1 = 0.0717734625...
* 1,000 now and 1,000 in a year, 2,100 back at year 2:
  1000 x^2 + 1000 x = 2100 with x = 1 + r, so x = (-1 + sqrt(9.4)) / 2 and
  r = 0.0329709716...
* 1,000 at the start of each of 10 years at 6% grows to
  1000 * ((1.06 ** 10 - 1) / 0.06) * 1.06 = 13,971.64 (to the paisa), so the
  IRR of that maturity is 6% (Excel gives 0.05999997, the paisa rounding).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from bima.ulip import finance as f

EXCEL = json.loads((Path(__file__).parent / "data" / "ulip_irr_excel.json")
                   .read_text(encoding="utf-8"))


def yearly(amounts):
    return [(float(t), float(a)) for t, a in enumerate(amounts)]


# --- IRR: known answers -----------------------------------------------------

def test_single_premium_doubling_in_ten_years():
    assert f.irr(yearly([-100] + [0] * 9 + [200])) == pytest.approx(2 ** 0.1 - 1, abs=1e-10)


def test_two_premiums_solve_the_quadratic():
    want = (-1 + math.sqrt(9.4)) / 2 - 1
    assert f.irr(yearly([-1000, -1000, 2100])) == pytest.approx(want, abs=1e-10)


def test_annuity_due_at_six_percent():
    maturity = 1000 * ((1.06 ** 10 - 1) / 0.06) * 1.06
    assert f.irr(yearly([-1000] * 10 + [maturity])) == pytest.approx(0.06, abs=1e-10)


@pytest.mark.parametrize("case", EXCEL["cases"], ids=lambda c: c["id"])
def test_irr_agrees_with_excel(case):
    # Excel stops when its answer is within 0.00001 per cent.
    assert f.irr(yearly(case["flows"])) == pytest.approx(case["excel_irr"], abs=1e-7)


def test_no_irr_when_money_only_goes_one_way():
    assert f.irr(yearly([-100, -100])) is None
    assert f.irr(yearly([100, 100])) is None
    assert f.irr([]) is None


def test_npv_at_the_irr_is_zero():
    flows = yearly([-50000] * 20 + [1500000])
    assert f.npv(f.irr(flows), flows) == pytest.approx(0, abs=1e-4)


def test_sign_changes():
    assert f.sign_changes(yearly([-1, -1, 0, 3])) == 1
    assert f.sign_changes(yearly([-1, 2, -1])) == 2


# --- IRR: relations that must hold -------------------------------------------

def test_higher_premium_for_the_same_benefits_lowers_the_irr():
    base = f.irr(f.policy_flows([100000] * 10, {15: 2200000}))
    dearer = f.irr(f.policy_flows([110000] * 10, {15: 2200000}))
    assert dearer < base


def test_a_bigger_maturity_raises_the_irr_and_a_later_one_lowers_it():
    base = f.irr(f.policy_flows([100000] * 10, {15: 2200000}))
    assert f.irr(f.policy_flows([100000] * 10, {15: 2300000})) > base
    assert f.irr(f.policy_flows([100000] * 10, {16: 2200000})) < base


def test_policy_flows_put_premiums_at_the_start_and_benefits_at_the_end():
    flows = f.policy_flows([10, 20], {2: 5, 1: 1})
    assert flows == [(0.0, -10.0), (1.0, -20.0), (1.0, 1.0), (2.0, 5.0)]


# --- the alternative: term cover plus an index fund ---------------------------

def test_premiums_at_gross_with_no_charges():
    # 1000 * 1.1^2 + 1000 * 1.1
    assert f.fv_no_charges([1000, 1000], gross_pct=10, years=2) == pytest.approx(2310)
    # carried on to year 3 with nothing added
    assert f.fv_no_charges([1000, 1000], gross_pct=10, years=3) == pytest.approx(2541)


def test_alternative_with_free_cover_and_no_fee_is_the_premiums_at_gross():
    alt = f.alternative([1000, 1000], term_premium=0, term_years=2, gross_pct=10,
                        expense_pct=0, years=2)
    assert alt.final_value == pytest.approx(2310)


def test_alternative_pays_the_term_premium_out_of_each_year_s_outlay():
    alt = f.alternative([1000, 1000], term_premium=100, term_years=2, gross_pct=10,
                        expense_pct=0, years=2)
    assert alt.final_value == pytest.approx(900 * 1.21 + 900 * 1.1)
    assert alt.fund_by_year == pytest.approx([990.0, 2079.0])


def test_expense_ratio_comes_off_the_gross_return():
    alt = f.alternative([1000], term_premium=0, term_years=1, gross_pct=8,
                        expense_pct=1, years=1)
    assert alt.final_value == pytest.approx(1070)


def test_cover_after_the_premium_term_is_paid_from_the_fund():
    # Pay 1000 once; cover costs 100 a year for 3 years.
    alt = f.alternative([1000], term_premium=100, term_years=3, gross_pct=0,
                        expense_pct=0, years=3)
    assert alt.final_value == pytest.approx(700)
    assert alt.shortfall_years == []


def test_a_fund_that_runs_out_is_reported_not_hidden():
    alt = f.alternative([100], term_premium=100, term_years=3, gross_pct=0,
                        expense_pct=0, years=3)
    assert alt.shortfall_years == [2, 3]


def test_survival_benefits_are_matched_by_withdrawals():
    alt = f.alternative([1000, 1000], term_premium=0, term_years=2, gross_pct=0,
                        expense_pct=0, years=2, withdrawals={1: 300})
    assert alt.final_value == pytest.approx(1700)


def test_relations_on_the_alternative():
    kw = dict(term_years=15, gross_pct=8, years=15)
    outlays = [100000] * 10
    base = f.alternative(outlays, term_premium=8000, expense_pct=1, **kw).final_value
    assert f.alternative(outlays, term_premium=9000, expense_pct=1, **kw).final_value < base
    assert f.alternative(outlays, term_premium=8000, expense_pct=1.5, **kw).final_value < base


def test_break_even_term_premium_makes_the_two_equal():
    kw = dict(term_years=15, gross_pct=8, expense_pct=1, years=15)
    outlays = [100000] * 10
    t = f.break_even_term_premium(outlays, target_final=2000000, **kw)
    assert f.alternative(outlays, term_premium=t, **kw).final_value == pytest.approx(2000000)


def test_break_even_is_negative_when_even_free_cover_cannot_match():
    t = f.break_even_term_premium([1000], target_final=5000, term_years=1, gross_pct=8,
                                  expense_pct=1, years=1)
    assert t < 0


def test_break_even_is_zero_when_the_policy_equals_the_fund_alone():
    kw = dict(term_years=2, gross_pct=10, expense_pct=0, years=2)
    t = f.break_even_term_premium([1000, 1000], target_final=2310, **kw)
    assert t == pytest.approx(0, abs=1e-9)
