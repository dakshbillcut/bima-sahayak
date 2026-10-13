"""Tests for the hand-keyed IRDAI reference tables.

These tables are transcribed by hand from circular PDFs, so the tests here are
mostly guards against transcription drift: right count, right codes, no
duplicates, and a matcher that does not fire on the wrong bill lines.
"""
from __future__ import annotations

import pytest

from bima.reference.exclusions import BY_CODE, STANDARD_EXCLUSIONS
from bima.reference.non_payable import (
    EXPECTED_COUNTS,
    EXPECTED_TOTAL,
    NON_PAYABLE_ITEMS,
    NonPayableList,
    coverage,
    match,
)

# ------------------------------------------------------- standard exclusions


def test_there_are_exactly_eighteen_standard_exclusions():
    """Excl01 to Excl18. Earlier project documents said Excl30; that is wrong."""
    assert len(STANDARD_EXCLUSIONS) == 18


def test_exclusion_codes_are_contiguous_and_well_formed():
    codes = [e.code for e in STANDARD_EXCLUSIONS]
    assert codes == [f"Excl{i:02d}" for i in range(1, 19)]
    assert len(set(codes)) == 18


def test_the_three_waiting_period_exclusions_carry_durations():
    """Excl01 PED, Excl02 specified disease, Excl03 initial 30 days.

    The claims engine reads default_months off these, so a None here would
    silently disable a waiting-period gate.
    """
    waiting = {e.code for e in STANDARD_EXCLUSIONS if e.kind == "waiting_period"}
    assert waiting == {"Excl01", "Excl02", "Excl03"}
    for code in waiting:
        assert BY_CODE[code].default_months is not None


def test_maternity_is_excl18_not_excl17():
    """Excl17 is sterility and infertility; Excl18 is maternity. They are
    adjacent and easy to transpose, and the engine gates on Excl18."""
    assert "Maternity" in BY_CODE["Excl18"].title
    assert "Infertility" in BY_CODE["Excl17"].title


# ---------------------------------------------------------- non-payable list


def test_all_145_items_are_present_with_the_right_split():
    assert len(NON_PAYABLE_ITEMS) == EXPECTED_TOTAL
    for list_id, expected in EXPECTED_COUNTS.items():
        have, want = coverage()[list_id.value]
        assert (have, want) == (expected, expected)


def test_no_duplicate_item_names_within_the_table():
    names = [i.name.lower() for i in NON_PAYABLE_ITEMS]
    assert len(names) == len(set(names))


@pytest.mark.parametrize(
    "description,expected_list",
    [
        ("Gloves", NonPayableList.NOT_PAYABLE),
        ("STERILE GLOVES - 5 PAIR", NonPayableList.NOT_PAYABLE),
        ("Telephone charges", NonPayableList.NOT_PAYABLE),
        ("Admission kit", NonPayableList.PART_OF_ROOM_CHARGE),
        ("House keeping charges", NonPayableList.PART_OF_ROOM_CHARGE),
        ("Surgical blades, harmonic scalpel, shaver", NonPayableList.PART_OF_PROCEDURE),
        ("Urine bag", NonPayableList.PART_OF_TREATMENT),
        ("Registration charges", NonPayableList.PART_OF_TREATMENT),
    ],
)
def test_matcher_finds_items_and_attributes_the_right_list(description, expected_list):
    item = match(description)
    assert item is not None, f"{description!r} should have matched"
    assert item.list_id is expected_list


def test_the_reason_explains_why_not_merely_that_it_is_excluded():
    """A deduction for gloves is 'already inside the room charge you billed',
    not a bare exclusion. The explanation is the product here."""
    room_item = match("Admission kit")
    assert room_item is not None
    assert "room charge" in room_item.reason


@pytest.mark.parametrize(
    "description",
    [
        "Surgeon fees",
        "Room rent - Single Private AC",
        "ICU charges",
        "Nursing charges",          # must NOT match "Private nurses charges"
        "MRI Brain with contrast",
        "",
    ],
)
def test_matcher_does_not_fire_on_payable_lines(description):
    assert match(description) is None


def test_longest_match_wins_over_a_contained_shorter_one():
    item = match("Knee immobilizer / shoulder immobilizer")
    assert item is not None
    assert "immobilizer" in item.name.lower()
