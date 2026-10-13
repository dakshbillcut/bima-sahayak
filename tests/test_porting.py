"""W4 known-answer tests: waiting-period credit at the boundaries, the window,
and terms read from the two clause versions found in real wordings."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from bima.parsing.wording_spec import Document, build_spec
from bima.porting.credit import porting_window, waiting_credit
from bima.porting.terms import read_terms

STAR_CLAUSE = (
    "6(7) Portability: A. The Policyholder has the choice to port his / her Policy from "
    "one Insurer to another by applying to such Insurer to port the entire Policy along "
    "with all the members of the family, if any, at least 30 days before, but not earlier "
    "than 60 days from the Policy renewal date as per IRDAI guidelines related to "
    "portability. B. The Policyholder is entitled to transfer the credits gained to the "
    "extent of the Sum Insured, No Claim Bonus, Specific Waiting Periods, Waiting period "
    "for Pre-Existing Diseases, Moratorium period etc. from the existing Insurer to the "
    "Acquiring Insurer in the previous policy. 6(8) Change in Sum Insured: Sum Insured can "
    "be changed only at the time of renewal. For any increase in SI, the waiting period "
    "shall start afresh only for the enhanced portion of the Sum Insured. ")
NIVA_CLAUSE = (
    "8.28 Portability The Insured Person will have the option to port the Policy to other "
    "insurers by applying to such insurer to port the entire Policy along with all the "
    "members of the family, if any, at least 45 days before, but not earlier than 60 days "
    "from the premium due date of his / her existing Policy as per extant guidelines related "
    "to portability. If such person is presently covered and has been continuously covered "
    "without any lapses, the proposed insured person will get the accrued continuity "
    "benefits in waiting periods as per extant guidelines on portability. ")
HEALTH = ("In-patient hospitalisation, room rent, pre-hospitalisation and post-hospitalisation "
          "expenses, day care treatment, AYUSH and cashless claims are covered. ") * 2
EXCL = ("Excl01 Expenses related to the treatment of a pre-existing Disease (PED) shall be "
        "excluded until the expiry of 36 months of continuous coverage. Excl02 Expenses "
        "related to the treatment of the listed Conditions, surgeries/treatments shall be "
        "excluded until the expiry of 24 months of continuous coverage. Excl03 Expenses "
        "related to the treatment of any illness within 30 days from the first policy "
        "commencement date shall be excluded. ")


def _doc(text):
    return Document(path=Path("x.pdf"), doc_id="x", pages=[text])


def test_star_style_terms():
    t = read_terms(_doc(STAR_CLAUSE))
    assert t.window.value == {"at_least_days": 30, "not_earlier_than_days": 60,
                              "from": "policy renewal date"}
    assert set(t.credits.value) >= {"sum_insured", "no_claim_bonus",
                                    "specific_waiting_periods", "ped_waiting_period",
                                    "moratorium_period"}
    assert t.enhanced_si_restarts.value is True


def test_niva_style_terms():
    t = read_terms(_doc(NIVA_CLAUSE))
    assert t.window.value["at_least_days"] == 45
    assert t.window.value["from"] == "premium due date"
    assert t.enhanced_si_restarts is None          # this clause is silent on it


def test_no_clause_is_reported_not_guessed():
    t = read_terms(_doc("Nothing about moving to another company here."))
    assert not t.found and t.window is None


@pytest.fixture
def new_spec():
    return build_spec(_doc(HEALTH + EXCL), insurer="t").spec


@pytest.mark.parametrize("served, ped_left, sd_left", [
    (0, 36, 24), (23, 13, 1), (24, 12, 0), (35, 1, 0), (36, 0, 0), (60, 0, 0)])
def test_credit_boundaries(new_spec, served, ped_left, sd_left):
    res = {r.kind: r for r in waiting_credit(new_spec, continuous_months=served,
                                             old_sum_insured=5e5, new_sum_insured=5e5,
                                             enhanced_restarts=True)}
    assert res["ped"].remaining_on_ported_si == ped_left
    assert res["specific_disease"].remaining_on_ported_si == sd_left
    assert res["ped"].remaining_on_enhanced_si is None       # no increase in SI


def test_enhanced_portion_restarts_in_full(new_spec):
    res = {r.kind: r for r in waiting_credit(new_spec, continuous_months=48,
                                             old_sum_insured=5e5, new_sum_insured=1e6,
                                             enhanced_restarts=True)}
    assert res["ped"].remaining_on_ported_si == 0
    assert res["ped"].remaining_on_enhanced_si == 36


def test_lower_sum_insured_has_no_enhanced_portion(new_spec):
    res = waiting_credit(new_spec, continuous_months=10, old_sum_insured=1e6,
                         new_sum_insured=5e5, enhanced_restarts=True)
    assert all(r.remaining_on_enhanced_si is None for r in res)


def test_negative_continuity_is_rejected(new_spec):
    with pytest.raises(ValueError):
        waiting_credit(new_spec, continuous_months=-1, old_sum_insured=1,
                       new_sum_insured=1, enhanced_restarts=False)


def test_window_dates_and_boundaries():
    renewal = date(2026, 12, 31)
    w = porting_window(renewal, at_least_days=30, not_earlier_than_days=60,
                       today=date(2026, 11, 1))
    assert w.opens == date(2026, 11, 1) and w.closes == date(2026, 12, 1)
    assert w.open_today                                    # first day counts
    assert porting_window(renewal, at_least_days=30, not_earlier_than_days=60,
                          today=date(2026, 12, 1)).open_today      # last day counts
    assert not porting_window(renewal, at_least_days=30, not_earlier_than_days=60,
                              today=date(2026, 12, 2)).open_today
    assert not porting_window(renewal, at_least_days=30, not_earlier_than_days=60,
                              today=date(2026, 10, 31)).open_today
    with pytest.raises(ValueError):
        porting_window(renewal, at_least_days=60, not_earlier_than_days=30, today=renewal)


def test_standard_exclusion_form_of_the_enhanced_si_rule():
    text = NIVA_CLAUSE + ("Excl01 ... In case of enhancement of sum insured the exclusion "
                          "shall apply afresh to the extent of sum insured increase. ")
    assert read_terms(_doc(text)).enhanced_si_restarts.value is True


def test_credit_sentence_naming_nothing_is_not_an_empty_list():
    text = STAR_CLAUSE.split("B. The")[0] + (
        "B. The Policyholder is entitled to transfer the credits gained from the existing "
        "Insurer. ")
    t = read_terms(_doc(text))
    assert t.credits is None
    assert any("names no recognised credit" in n for n in t.notes)
