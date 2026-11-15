"""A5 step 2: what a letter disputes, and what it concedes.

Until November 2026 the fact sheet stored the *engine's* deductions (the ones
the policy supports) as `deductions_disputed`, and both letters printed them
under "The deductions I dispute are". The user was made to dispute exactly
what the policy allows, in a letter whose "amount payable" had already taken
those deductions off. These tests pin the corrected split:

* the engine's deductions are conceded (`deductions_supported`);
* the insurer's deductions that the policy does not support are disputed
  (`deductions_disputed`), and they come from the claim understander (A4) or
  from the user, never from the engine.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.appeal import factlock, letters
from bima.appeal.eligibility import AppealFacts, check
from bima.appeal.factsheet import FactSheetError, build

from .test_appeal_factlock import PRECEDENTS, TRACE

DATES = {"admission": date(2026, 8, 11), "discharge": date(2026, 8, 17),
         "settlement": date(2026, 9, 2),
         "representation_sent": date(2026, 9, 10),
         "reply_received": date(2026, 9, 20)}

ITEMS = [
    {"label": "Pharmacy - consumables", "amount": 4200,
     "because": "the policy lists no consumables exclusion"},
    {"label": "Room rent difference", "amount": 3100, "clause_id": "3.1.2",
     "because": "the room charged was within the eligible category"},
]


def _sheet(**kw):
    args = dict(insurer="Acme Health Insurance", policy_no="501-6114703",
                sum_insured=500000, insurer_paid=96000, dates=DATES,
                precedents=PRECEDENTS, rules_cited=("13(1)(b)", "14(3)(a)"))
    args.update(kw)
    return build(TRACE, **args)


def _elig(sheet):
    return check(AppealFacts(
        ground="repudiation", policy_capacity="personal",
        disputed_amount_inr=sheet.disputed, filing_on=date(2026, 10, 22),
        representation_sent_on=date(2026, 9, 10), insurer_reply="rejected",
        reply_received_on=date(2026, 9, 20)))


def test_engine_deductions_are_conceded_not_disputed():
    sheet = _sheet()
    engine_steps = [s for s in TRACE["steps"] if s.get("amount")]
    assert engine_steps, "the fixture trace must carry engine deductions"
    assert len(sheet.deductions_supported) >= 1
    assert sheet.deductions_disputed == ()


def test_without_itemised_insurer_deductions_the_letter_asks_for_them():
    text = letters.grievance_template(_sheet())
    head, _, tail = text.partition("The deductions I dispute are:")
    assert tail, "the dispute section must still be present"
    assert letters.NOT_ITEMISED.strip().splitlines()[0].strip() in tail
    # Every engine deduction appears in the conceded block, before the
    # dispute heading, and not after it.
    for d in _sheet().deductions_supported:
        assert d.label in head


def test_insurer_items_are_disputed_and_printed_in_the_dispute_section():
    sheet = _sheet(disputed_items=ITEMS)
    assert [d.label for d in sheet.deductions_disputed] == [
        "Pharmacy - consumables", "Room rent difference"]
    assert sheet.deductions_disputed[1].clause_id == "3.1.2"
    text = letters.grievance_template(sheet)
    _, _, tail = text.partition("The deductions I dispute are:")
    assert "Pharmacy - consumables" in tail
    assert "Rs 4,200" in tail and "clause 3.1.2" in tail
    assert "3.1.2" in sheet.clauses_cited


@pytest.mark.parametrize("kind", ["grievance", "ombudsman"])
def test_both_templates_still_pass_the_fact_lock_with_insurer_items(kind):
    from bima.appeal import factsheet
    sheet = _sheet(disputed_items=ITEMS)
    elig = _elig(sheet)
    sheet = factsheet.with_dates(sheet, filing_deadline=elig.filing_deadline,
                                 ombudsman_open_from=elig.open_from)
    text = (letters.grievance_template(sheet) if kind == "grievance"
            else letters.ombudsman_template(sheet, elig))
    extra = tuple(f.rule for f in elig.findings) + ("13(1)(b)", "14(3)(a)",
                                                    "17(7)")
    v = factlock.verify(text, sheet, extra_rules=extra)
    assert v == [], [x.as_dict() for x in v]


def test_the_total_of_disputed_items_is_an_allowed_figure():
    sheet = _sheet(disputed_items=ITEMS)
    assert Decimal("7300") in sheet.allowed_amounts
    assert Decimal("4200") in sheet.allowed_amounts


def test_an_itemisation_that_does_not_explain_the_shortfall_is_noted():
    sheet = _sheet(disputed_items=ITEMS)
    assert sheet.disputed != Decimal("7300")
    assert any("not explained by an itemised deduction" in n
               for n in sheet.notes)


def test_an_itemisation_that_explains_the_shortfall_adds_no_note():
    shortfall = _sheet().disputed
    sheet = _sheet(disputed_items=[{"label": "Everything", "amount":
                                    str(shortfall), "because": "x"}])
    assert not any("not explained" in n for n in sheet.notes)


@pytest.mark.parametrize("bad, message", [
    (["not an object"], "expected an object"),
    ([{"amount": 10}], "label is required"),
    ([{"label": "x", "amount": 0}], "more than zero"),
    ([{"label": "x", "amount": -5}], "more than zero"),
    ([{"label": "x", "amount": "ten"}], "amount"),
])
def test_bad_items_are_refused_with_the_field_named(bad, message):
    with pytest.raises(FactSheetError, match=message):
        _sheet(disputed_items=bad)


def test_the_unexplained_difference_in_the_notes_is_an_allowed_figure():
    """The sheet's own note prints the gap between the itemised deductions
    and the shortfall; a letter that repeats it must not fail the lock
    (found by the A5 pilot, 16 Nov 2026)."""
    sheet = _sheet(disputed_items=ITEMS)
    gap = abs(sheet.disputed - Decimal("7300"))
    assert gap in sheet.allowed_amounts
