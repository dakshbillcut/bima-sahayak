"""Known-answer tests for the life policy document parser (B4 step 7)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from bima.parsing.life_spec import build_life_spec
from bima.parsing.wording_spec import Document

TERM = (
    "Future Generali Flexi Online Term Plan UIN : 133N058V04 Page 1 of 35 "
    "Future Generali Flexi Online Term Plan Individual, Non Linked, Non-Participating, Pure Risk "
    "Premium, Life Insurance Plan. Your Free Look Period You have the right to cancel this Policy "
    "within 15 days (30 days if purchased through distance marketing). ")
TERM_2 = (
    "Grace Period: a grace period of 30 days for annual, half-yearly and quarterly modes and 15 "
    "days for monthly mode. Revival: a lapsed policy may be revived within five consecutive years "
    "from the date of first unpaid premium. No loan is available under this policy. ")
ULIP = (
    "Product Name: Wealth Builder | UIN: 116L168V01 Individual, Unit Linked, Non-Participating, "
    "Savings Life Insurance Plan. Free look period of 30 days. Grace period of 30 days. "
    "Surrender value will be payable after completion of five policy years. "
    "Charges: Premium Allocation Charge: nil. Policy Administration Charge: Rs 50 per month. "
    "Fund Management Charge: 1.35% p.a. of the fund value. Mortality Charges are deducted monthly. "
    "Discontinuance Charge as per the table. Policy loans are not allowed. ")


def _doc(*pages: str, name: str = "life.pdf") -> Document:
    return Document(path=Path(name), doc_id="life0000", pages=list(pages))


def test_term_plan_classification_and_periods():
    s = build_life_spec(_doc(TERM, TERM_2, name="fg_flexi_online_term_plan_policy_document_133n058v04.pdf"))
    assert s.uin == "133N058V04" and s.insurer_reg == "133" and not s.is_rider
    assert s.individual.value is True and s.linked.value is False and s.participating.value is False
    assert s.plan_kind.value == "term"
    assert s.free_look_days.value == 15 and s.grace_period_days.value == 30
    assert s.revival_years.value == 5 and s.policy_loan.value is False
    assert s.charges.fund_management_pct_pa.is_missing          # not a linked plan
    assert s.free_look_days.evidence[0].page == 1 and s.revival_years.evidence[0].page == 2


def test_ulip_charges_are_read():
    s = build_life_spec(_doc(ULIP))
    assert s.linked.value is True and s.plan_kind.value == "savings"
    assert s.charges.fund_management_pct_pa.value == Decimal("1.35")
    assert s.charges.premium_allocation.value and s.charges.mortality.value
    assert s.surrender_after_years.value == 5 and s.policy_loan.value is False


def test_a_rider_uin_marks_a_rider_and_missing_fields_say_why():
    s = build_life_spec(_doc("Group Accidental Death Benefit Rider UIN: 116B005V04 some text"))
    assert s.is_rider and s.uin == "116B005V04"
    assert s.free_look_days.is_missing and "not stated" in s.free_look_days.extractor


import pytest  # noqa: E402

PHRASINGS = [
    # (text as printed in a held document, individual, linked, participating, kind)
    ("Type of Insurance Policy A Non-Linked Non-Participating Individual Savings Life Insurance Plan",
     True, False, False, "savings"),
    ("Pension4life Plan An Individual Non Linked Non Par General Annuity Plan UIN- 136N071V08",
     True, False, False, "annuity"),
    ("UIN-142N046V03 Non Linked Non Participating Group Term Insurance Plan Registered Office",
     False, False, False, "term"),
    ("ICICI Pru Signature A Non Participating Linked Individual Savings Life Insurance Plan PART-B",
     True, True, False, "savings"),
    ("Type of Insurance Policy A Participating Non-Linked Life Individual Savings Product Policy",
     True, False, True, "savings"),
]


@pytest.mark.parametrize("text,individual,linked,par,kind", PHRASINGS)
def test_classification_phrases_in_any_order(text, individual, linked, par, kind):
    s = build_life_spec(_doc(text))
    assert (s.individual.value, s.linked.value, s.participating.value, s.plan_kind.value) == (
        individual, linked, par, kind)


def test_surrender_after_premiums_for_two_full_years():
    s = build_life_spec(_doc("Surrender Value: The Policy will acquire a Surrender Value after payment "
                             "of premiums for at least two full consecutive years."))
    assert s.surrender_after_years.value == 2


def test_classification_does_not_backtrack_on_long_runs_of_class_words():
    # 16 Nov 2026: an empty alternative inside the repeat made one document take minutes.
    import time
    text = ("Individual Non Linked Non Par Savings Life Insurance " * 600) + "Rider"
    t = time.perf_counter()
    build_life_spec(_doc(text[:30000]))
    assert time.perf_counter() - t < 5


# Field sample of 16 Nov 2026 (results/life_field_sample.json): four defects,
# each with the text that showed it.
def test_section_45_is_not_a_revival_period():
    s = build_life_spec(_doc(
        "the date of Revival of the Policy or the Date of Commencement of Rider; whichever is later. "
        "2. On the ground of fraud, a Policy of life insurance may be called in question within three (3) "
        "years from the date of issuance. ... A lapsed policy may be revived within five consecutive years "
        "from the date of first unpaid premium."))
    assert s.revival_years.value == 5


def test_free_look_figure_in_brackets_is_read():
    s = build_life_spec(_doc(
        "Free Look Period: You must exercise the option to cancel the Policy within fifteen (15) days "
        "(30 days in case Policy is issued through distance marketing mode) of receipt."))
    assert s.free_look_days.value == 15


def test_policy_loan_not_applicable():
    s = build_life_spec(_doc("12 Revival: Not Applicable 13 Policy Loan Not Applicable Part D (Clause 4.2)"))
    assert s.policy_loan.value is False


def test_grace_period_for_other_modes_when_monthly_comes_first():
    s = build_life_spec(_doc(
        "7. Premium discontinuance A grace period of 15 days from the premium due date applies for monthly "
        "frequency of premium payment, and 30 days applies for other frequencies."))
    assert s.grace_period_days.value == 30
