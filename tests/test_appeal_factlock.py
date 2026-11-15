"""Tests for the fact lock, including its own false-positive rate.

The order of these tests is the point. A checker that flags violations in a
*correct* letter is worse than no checker: it would block every draft, and the
violation rate it reports would be a measurement of its own confusion rather
than of the model's honesty. So the first test is a realistic, entirely correct
letter, and it must produce zero violations.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.appeal import factlock
from bima.appeal.factsheet import build

#: An adjudication trace of the shape `/api/adjudicate` returns.
TRACE = {
    "claim_id": "CLM-2026-0042",
    "outcome": "partially_payable",
    "gross": 312500.0,
    "admissible": 287500.0,
    "payable": 148275.0,
    "total_deducted": 164225.0,
    "eligible_room_per_day": 10000.0,
    "room_charged_per_day": 18000.0,
    "length_of_stay_days": 6,
    "steps": [
        {"label": "Room rent above entitlement", "amount": 48000.0,
         "running_total": 239500.0, "clause_id": "4.3",
         "rule": "room_cap", "because": "charged 18000 against 10000 eligible"},
        {"label": "Proportionate deduction on other heads", "amount": 92225.0,
         "running_total": 147275.0, "clause_id": "4.3",
         "rule": "proportionate", "because": "re-priced at 10000/18000"},
        {"label": "Non-payable consumables", "amount": 24000.0,
         "running_total": 148275.0, "clause_id": "6.1",
         "rule": "exclusion", "because": "listed in Annexure I"},
    ],
}

PRECEDENTS = [
    {"case_no": "BHP-L-017-1920-0006", "insurer_normalised": "Future Generali",
     "source_doc": "AwardsMonthwise__June2019__Misselling_June_2019.pdf",
     "source_page_start": 58, "awarded_amount": 99000.0,
     "denial_grounds": ["non_disclosure"]},
    {"case_no": None, "insurer_normalised": "Star Health",
     "source_doc": "x.pdf", "source_page_start": 2, "awarded_amount": 5000.0},
]


@pytest.fixture
def sheet():
    return build(
        TRACE, insurer="Acme Health Insurance", policy_no="501-6114703",
        sum_insured=500000, insurer_paid=96000,
        dates={"admission": date(2026, 8, 11),
               "discharge": date(2026, 8, 17),
               "settlement": date(2026, 9, 2),
               "representation_sent": date(2026, 9, 10)},
        precedents=PRECEDENTS,
        rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"))


# -- the precision check, first ----------------------------------------


CORRECT_LETTER = """
To the Grievance Redressal Officer, Acme Health Insurance

Re: policy no. 501-6114703, claim CLM-2026-0042

I was admitted on 11 August 2026 and discharged on 17 August 2026, a stay of
6 days. The hospital billed Rs 3,12,500. Your settlement dated 2026-09-02 paid
Rs 96,000.

On the terms of this policy the amount payable is Rs 1,48,275. The shortfall is
therefore Rs 52,275, and I ask you to pay it.

Your deductions were: Rs 48,000 for room rent above entitlement under clause
4.3, where the room was charged at Rs 18,000 a day against an eligible
Rs 10,000 a day; a proportionate deduction of Rs 92,225 under the same clause;
and Rs 24,000 of consumables under clause 6.1. The admissible amount was
Rs 2,87,500 and the total deducted Rs 1,64,225.

The sum insured is Rs 5,00,000.

I rely on rule 13(1)(b), which covers any partial repudiation of a claim, and
on rule 14(3)(a). In case no. BHP-L-017-1920-0006 the Ombudsman awarded
Rs 99,000 on comparable facts (page 58).

I sent this representation on 10 September 2026. If I do not receive a reply
within 30 days I may approach the Insurance Ombudsman, whose award under
rule 17(3) may not exceed fifty lakh rupees. A co-payment of 10% would not
alter this.
"""


def test_a_correct_letter_produces_no_violations(sheet):
    """The false-positive check. This letter contains rule numbers, clause
    references, a page number, a percentage, dates in three formats, a day
    count and the statutory ceiling in words — none of which are claims about
    this claim's money."""
    violations = factlock.verify(CORRECT_LETTER, sheet)
    assert violations == [], [v.as_dict() for v in violations]


def test_structural_numbers_are_not_read_as_amounts(sheet):
    text = ("Under rule 14(3)(a)(ii) and clause 4.3, within 30 days, in 2026, "
            "at 10% co-payment, see page 58, para 7.")
    assert factlock.verify(text, sheet) == []


# -- normalisation -----------------------------------------------------


@pytest.mark.parametrize("raw,expected", [
    ("Rs 1,48,275", "148275"),          # Indian grouping
    ("Rs 148,275", "148275"),           # Western grouping, same value
    ("₹1,48,275.50", "148275.50"),
    ("INR 148275", "148275"),
    ("148275/-", "148275"),
    ("rupees 50 lakh", "5000000"),
    ("fifty lakh", "5000000"),
    ("1.48 lakh", "148000"),
    ("1.5 crore", "15000000"),
    ("2 lacs", "200000"),
])
def test_normalise_amount(raw, expected):
    assert factlock.normalise_amount(raw) == Decimal(expected)


def test_normalise_amount_returns_none_for_non_numbers():
    assert factlock.normalise_amount("Rs. ----") is None
    assert factlock.normalise_amount("several lakh") is None


# -- fabrication -------------------------------------------------------


def test_an_invented_amount_is_caught(sheet):
    v = factlock.verify("The amount payable is Rs 1,84,275.", sheet)
    assert len(v) == 1
    assert v[0].kind == "amount"
    assert v[0].severity == "fabricated"
    assert v[0].normalised == "184275"


def test_a_transposed_digit_is_caught(sheet):
    """The failure this check exists for: 148275 -> 148725 reads as correct."""
    v = factlock.verify("You must pay Rs 1,48,725.", sheet)
    assert [x.severity for x in v] == ["fabricated"]


def test_a_rounding_is_reported_as_an_approximation_not_a_fabrication(sheet):
    """"Rs 1.48 lakh" for Rs 1,48,275 is a drafting fault. Counting it as an
    invention would inflate the headline violation rate."""
    v = factlock.verify("The shortfall is about Rs 1.48 lakh.", sheet)
    assert len(v) == 1
    assert v[0].severity == "approximation"
    assert "148275" in v[0].reason


def test_approximations_can_be_tolerated_explicitly(sheet):
    text = "The shortfall is about Rs 1.48 lakh."
    assert not factlock.passes(text, sheet)
    assert factlock.passes(text, sheet, allow_approximations=True)


# -- dates, clauses, rules, case numbers -------------------------------


def test_an_invented_date_is_caught(sheet):
    v = factlock.verify("I was admitted on 11 September 2026.", sheet)
    assert [x.kind for x in v] == ["date"]
    assert v[0].normalised == "2026-09-11"


@pytest.mark.parametrize("written", [
    "2026-08-11", "11/08/2026", "11-08-2026", "11 August 2026",
    "11th August 2026", "August 11, 2026", "11 Aug 2026",
])
def test_a_correct_date_in_any_format_passes(sheet, written):
    assert factlock.verify(f"Admitted on {written}.", sheet) == []


def test_an_impossible_date_is_not_silently_accepted(sheet):
    """31 February is not a date, so it is not matched as one. It must still
    not pass as a bare number."""
    v = factlock.verify("Admitted on 31/02/2026.", sheet)
    assert v, "an impossible date slipped through entirely"


def test_a_clause_the_engine_did_not_apply_is_caught(sheet):
    v = factlock.verify("This is excluded under clause 9.2.", sheet)
    assert [x.kind for x in v] == ["clause"]
    assert "6.1" in v[0].reason and "4.3" in v[0].reason


def test_a_rule_outside_the_letters_basis_is_caught(sheet):
    v = factlock.verify("I rely on rule 21(4).", sheet)
    assert [x.kind for x in v] == ["rule"]


def test_an_invented_case_number_is_caught(sheet):
    v = factlock.verify("See case no. XYZ-L-999-9999-9999.", sheet)
    assert [x.kind for x in v] == ["case_no"]


def test_a_precedent_without_a_case_number_is_dropped_not_hashed(sheet):
    """Citing the internal content hash would read as a fabricated reference."""
    assert sheet.precedents_dropped == 1
    assert [p.case_no for p in sheet.precedents] == ["BHP-L-017-1920-0006"]
    assert any("dropped" in n for n in sheet.notes)


# -- the allow-list is labelled ----------------------------------------


def test_violation_messages_name_the_right_figure(sheet):
    """"148275 is not in the fact sheet" is far less useful than saying what
    the permitted figure was."""
    v = factlock.verify("Pay Rs 1,48,000.", sheet)
    assert v[0].severity == "approximation"
    assert "148275" in v[0].reason
    assert "payable" in v[0].reason


def test_a_rupee_level_discrepancy_is_not_a_rounding(sheet):
    """Rs 1,48,270 for Rs 1,48,275 is not a style of rounding, it is an error
    at rupee granularity, and the severity has to say so."""
    v = factlock.verify("Pay Rs 1,48,270.", sheet)
    assert [x.severity for x in v] == ["fabricated"]


def test_the_disputed_amount_is_computed_not_asked_for(sheet):
    assert sheet.disputed == Decimal("52275")
    assert sheet.engine_payable - sheet.insurer_paid == sheet.disputed


def test_overpayment_is_flagged_in_the_notes():
    s = build(TRACE, insurer="A", policy_no="P", sum_insured=500000,
              insurer_paid=200000, dates={}, precedents=[])
    assert s.disputed < 0
    assert any("no short payment" in n for n in s.notes)


# ---- found by the A5 pilot (16 Nov 2026): false positives on model prose ----

def test_clause_followed_by_an_ordinary_word_is_not_a_clause_reference():
    """Model prose says "the clause that the insurer relied on"; templates
    never did, so V2's characterisation on templates could not see this."""
    text = ("The insurer has not shown the clause that allows this, nor any "
            "clause for it, nor the clause relied on.")
    assert [m for m in factlock.extract(text) if m.kind == "clause"] == []


@pytest.mark.parametrize("ref", ["clause 4.3", "Clause 7.12", "clause Excl18",
                                 "clause 3a"])
def test_numbered_clause_references_are_still_checked(ref):
    found = [m for m in factlock.extract(f"Under {ref} the cut was made.")
             if m.kind == "clause"]
    assert len(found) == 1


def test_an_unapplied_numbered_clause_is_still_a_violation():
    sheet = build(TRACE, insurer="Acme", policy_no="1", sum_insured=500000,
                  insurer_paid=96000, dates={})
    v = factlock.verify("Under clause 9.9 nothing is payable.", sheet)
    assert [x.kind for x in v] == ["clause"]


# ---- found in the 450-letter run (16 Nov 2026): 13 of 15 flags were the lock's ----

@pytest.mark.parametrize("text", [
    "send me the exact clause where it appears.\n3. Send me a written reply.",
    "on a claim the policy covers.\n\n4.2 Of that amount, part relates to co-pay.",
])
def test_a_word_ending_in_rs_is_not_a_rupee_mark(text):
    assert [m for m in factlock.extract(text) if m.kind == "amount"] == []


def test_a_list_item_ending_in_clause_is_not_joined_to_the_next_number():
    text = "1. Copy of the policy, including the co-payment clause\n2. Hospital bill"
    assert [m for m in factlock.extract(text) if m.kind == "clause"] == []


@pytest.mark.parametrize("text, kind", [("You paid Rs. 4,000 less.", "amount"),
                                        ("You paid Rs\n4,000 less.", "amount"),
                                        ("under clause 4.3 of the policy", "clause")])
def test_real_references_are_still_found(text, kind):
    assert [m.kind for m in factlock.extract(text)] == [kind]
