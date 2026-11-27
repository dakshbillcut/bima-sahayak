"""The head classifier on words that OCR glued together (B7's finding).

On scanned bills RapidOCR drops spaces ("CBCwithESR", "Oxygenmaskadult") and
glues the serial number to the first word ("1Room charges"). Every keyword
then misses its word boundary and the line is filed as "other": on B7's 200
scanned images, 260 investigation lines, 99 consumables and 95 room lines
(``reports/B7_readers.md``). These examples are copied from B7's stored OCR
readings (``runs/b7/ocr_rules.rows.jsonl``), so they are the failures the fix
was written for, not a held-out test.

The fix only ever runs on a line the ordinary rules call "other", so no line
that had a head before changes head.
"""
from __future__ import annotations

import pytest

from bima.bills.lines import HEAD_RULES, classify_head


@pytest.mark.parametrize("description,head", [
    # spaces dropped inside the item name
    ("Oxygenmaskadult", "consumables"),
    ("Oxygen maskadult", "consumables"),
    ("20Oxygenmaskadult", "consumables"),
    ("Urine collectionbag", "consumables"),
    ("Urinecollectionbag", "consumables"),
    ("CBCwithESR", "investigation"),
    ("2DEchocardiography", "investigation"),
    ("MRIbrainwithcontrast", "investigation"),
    ("USGabdomenandpelvis", "investigation"),
    ("UsGabdomen andpelvis", "investigation"),
    ("Liverfunctiontest", "investigation"),
    ("Kidney functiontest", "investigation"),
    ("CTscanabdomen", "investigation"),
    ("Roomcharges-SinglePrivateACRoom(day3", "room"),
    ("Roomcharges-GeneralWard(day 1)", "room"),
    ("Roomcharges-DeluxeRoom(day2)", "room"),
    ("ICUcharges(day5)", "icu"),
    # the serial number glued to the first word
    ("1Room charges-Twin Sharing(day 1)", "room"),
    ("3ICU charges(day 3)", "icu"),
    ("4ICUcharges(day4)", "icu"),
    ("7ECG", "investigation"),
    # full-width brackets from the OCR's character set
    ("ICUcharges（day3)", "icu"),
    ("2Room charges-Twin Sharing（day 2)", "room"),
])
def test_glued_words_from_b7_scans_get_their_head(description, head):
    assert classify_head(description) == head


@pytest.mark.parametrize("description", [
    # Ordinary lines with no head keyword must stay "other": the fallback
    # matches inside words, and these are the words it could trip on.
    "Intestinal obstruction care",
    "Platelet count",
    "Registration charges",
    "Admission charges",
    "Attendant charges",
    "Documentation charges",
    "Mortuary charges",
    "Telephone charges",
    "Oxygen charges",
    "Blood transfusion",
    "Physiotherapy",
    "Diet charges",
    "Stationery",
])
def test_lines_without_a_head_keyword_stay_other(description):
    assert classify_head(description) == "other"


@pytest.mark.parametrize("description,head", [
    # Spaced lines that already had a head keep it (the fallback never runs).
    ("Pharmacy - Tab Dolo 650", "pharmacy"),
    ("ICU nursing", "icu"),
    ("OT consumables", "consumables"),
    ("Hernia repair (mesh) - surgeon fees", "doctor"),
])
def test_a_line_that_had_a_head_keeps_it(description, head):
    assert classify_head(description) == head


SPACED = [
    "Room charges - General Ward (day 1)", "ICU charges (day 2)", "Nursing charges",
    "Anaesthetist charges", "Operation theatre charges", "CBC with ESR",
    "Liver function test", "Kidney function test", "Chest X-ray PA view",
    "2D Echocardiography", "USG abdomen and pelvis", "CT scan abdomen",
    "MRI brain with contrast", "Blood culture and sensitivity",
    "Disposable syringe 5ml", "IV cannula 20G", "Surgical dressing pack",
    "Urine collection bag", "Suction catheter", "Oxygen mask adult",
    "Pharmacy - Inj Monocef 1g", "Implant - prosthesis",
]


@pytest.mark.parametrize("description", SPACED)
def test_removing_every_space_does_not_change_the_head(description):
    """Metamorphic: the same line with its spaces lost is the same charge."""
    assert classify_head(description) != "other"
    assert classify_head(description.replace(" ", "")) == classify_head(description)


def test_the_ordinary_rules_are_unchanged():
    """The fallback is a second table; the first one is what A2 and A4 were built on."""
    heads = [h for h, _ in HEAD_RULES]
    assert heads[:3] == ["ambulance", "icu", "doctor"] and heads[-1] == "procedure"
