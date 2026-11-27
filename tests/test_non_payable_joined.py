"""The IRDAI non-payable matcher on words OCR glued together.

Re-scoring B7 after the ``classify_head`` word-join fix showed that heads were
not what cost the OCR reader its payouts on scans: head accuracy rose from
0.87 to 0.98 and payable-exact did not move (52 of 200). The same glued words
hide IRDAI items from this matcher, so a non-payable line is paid: 291 such
lines on the 200 scanned bills. The examples are B7's own OCR readings, so
they are the failures the fallback was written for, not a held-out test.

The fallback is opt-in (``joined=True``). The claim audit uses it, because its
lines may come from a scan; A2's estimate and the adjudication endpoint do
not, so nothing they compute changes.
"""
from __future__ import annotations

import pytest

from bima.reference.non_payable import match
from bima.synth import bills


@pytest.mark.parametrize("description,item", [
    ("Oxygenmaskadult", "Oxygen mask"),
    ("20Oxygenmaskadult", "Oxygen mask"),
    ("Diabeticfootwear", "Diabetic foot wear"),
    ("Eyeletcollar", "Eyelet collar"),
    ("ECGelectrodes", "ECG electrodes"),
    ("Carrybags", "Carry bags"),
    ("Medicalrecords", "Medical records"),
    ("28Hairremovalcream", "Hair removal cream"),
    ("Bedpan", "Bed pan"),
    ("Babyutilitycharges", "Baby utility charges"),
])
def test_glued_irdai_items_are_found_when_asked(description, item):
    hit = match(description, joined=True)
    assert hit is not None and hit.name == item


def test_the_default_is_unchanged():
    assert match("Oxygenmaskadult") is None
    assert match("Oxygen mask adult").name == "Oxygen mask"


def _payable_generator_items() -> list[str]:
    names = [n for n, _, _ in bills.INVESTIGATIONS]
    names += [f"Pharmacy - {p}" for p in bills.PHARMACY_ITEMS]
    names += [c for c in bills.CONSUMABLE_ITEMS if c != "Oxygen mask adult"]
    names += ["Nursing charges", "Anaesthetist charges", "Operation theatre charges",
              "Implant - prosthesis", "ICU charges (day 1)"]
    names += [f"{p} - surgeon fees" for p, *_ in bills.PROCEDURES]
    names += [f"Room charges - {r} (day 1)" for r, _ in bills.ROOM_CATEGORIES]
    return names


@pytest.mark.parametrize("description", _payable_generator_items())
def test_payable_lines_stay_payable_with_or_without_spaces(description):
    assert match(description, joined=True) is None
    assert match(description.replace(" ", ""), joined=True) is None


@pytest.mark.parametrize("description", [
    "Physiotherapy", "Blood transfusion", "Oxygen charges", "Doctor visit charges",
    "Pancreas biopsy", "Diet consultation", "Platelet count",
])
def test_ordinary_lines_do_not_match_across_word_boundaries(description):
    assert match(description, joined=True) is None


def test_the_claim_audit_finds_glued_irdai_items():
    """A4's audit reads lines that may come from a scan, so it asks for the fallback."""
    from datetime import date

    from bima.claims.audit import Bill, _claim_lines
    bill = Bill(lines=({"description": "20Oxygenmaskadult", "head": "consumables", "amount": 450},
                       {"description": "CBCwithESR", "head": "investigation", "amount": 600}),
                admission_date=date(2024, 6, 1), discharge_date=date(2024, 6, 3))
    mask, cbc = _claim_lines(bill)
    assert mask.is_non_payable and "List I" in mask.non_payable_reason
    assert not cbc.is_non_payable
