"""A1: IRDAI standard definitions, read from the circular, looked up by term.

The parser is tested on a hand-written page that has every trap the real
circular has: a numbered sub-list inside a definition, a heading whose
bracketed note wraps onto the next line, and a heading with no colon.
The stored table is then checked against facts read off the PDF by hand.
"""
from __future__ import annotations

import pytest

from bima.assistant import definitions as d

PAGE_A = """Page 5 of 155
Chapter I: Standard Definitions of terminology
1. Accident:
An accident means sudden, unforeseen and involuntary event caused by external,
visible and violent means.
2. Any one illness: (not applicable for Travel and Personal Accident Insurance)
Any one illness means continuous period of illness.
"""
PAGE_B = """Page 8 of 155
3. Illness:
Illness means a sickness. It has one or more of these characteristics:
1. it needs ongoing or long-term monitoring through consultations,
2. it needs ongoing or long-term control or relief of symptoms
4. Medically Necessary Treatment (not applicable for Overseas Travel
Insurance):
Medically necessary treatment means any treatment which is required.
5. Pre-hospitalization Medical Expenses
Medical expenses incurred during a predefined number of days.
"""


def test_headings_follow_the_running_number_not_any_numbered_line():
    defs = d.parse_definitions([(5, PAGE_A), (8, PAGE_B)])
    assert [x.number for x in defs] == [1, 2, 3, 4, 5]
    assert [x.term for x in defs] == [
        "Accident", "Any one illness", "Illness",
        "Medically Necessary Treatment", "Pre-hospitalization Medical Expenses"]


def test_a_numbered_sub_list_stays_inside_its_definition():
    illness = d.parse_definitions([(5, PAGE_A), (8, PAGE_B)])[2]
    assert "1. it needs ongoing" in illness.text
    assert "2. it needs ongoing" in illness.text
    assert illness.page == 8


def test_a_wrapped_applicability_note_is_kept_as_a_note_not_as_text():
    defs = d.parse_definitions([(5, PAGE_A), (8, PAGE_B)])
    mnt = defs[3]
    assert mnt.applicability == "not applicable for Overseas Travel Insurance"
    assert mnt.text.startswith("Medically necessary treatment means")
    assert defs[1].applicability == "not applicable for Travel and Personal Accident Insurance"
    assert defs[0].applicability is None


def test_page_furniture_is_not_part_of_a_definition():
    accident = d.parse_definitions([(5, PAGE_A), (8, PAGE_B)])[0]
    assert "Page 5" not in accident.text
    assert accident.text.endswith("visible and violent means.")


# ---- the stored table, against the PDF read by hand (18 Nov 2026) ----------

def test_the_stored_table_has_all_46_definitions_in_order():
    table = d.load()
    assert [x.number for x in table.definitions] == list(range(1, 47))
    assert table.sha256.startswith("cdde737a8f562db8")
    assert table.url.startswith("https://irdai.gov.in/")


@pytest.mark.parametrize(("term", "page", "phrase"), [
    ("Co-Payment", 6, "A co-payment does not reduce the Sum Insured."),
    ("Accident", 5, "sudden, unforeseen and involuntary event"),
    ("Portability", 13, "from one insurer to another insurer"),
    ("Room Rent", 11, "Room Rent"),
])
def test_known_definitions_match_the_circular(term, page, phrase):
    hit = d.define(term)
    assert hit is not None
    assert hit.page == page
    assert phrase in hit.text


@pytest.mark.parametrize(("query", "term"), [
    ("copay", "Co-Payment"),
    ("what is co-payment", "Co-Payment"),
    ("PED", "Pre-Existing Disease"),
    ("pre existing disease", "Pre-Existing Disease"),
    ("cumulative bonus", "Cumulative Bonus"),
    ("ICU", "Intensive Care Unit"),
    ("day care", "Day Care Treatment"),
    ("cashless", "Cashless facility"),
])
def test_common_ways_of_asking_find_the_term(query, term):
    hit = d.define(query)
    assert hit is not None and hit.term == term


def test_an_undefined_term_returns_nothing_rather_than_a_near_miss():
    assert d.define("restoration benefit") is None
    assert d.define("zzz") is None


def test_the_corrigendum_replaces_the_pre_existing_disease_definition():
    """IRDAI/HLT/REG/CIR/225/08/2020 (28 Aug 2020) rectifies definition 33;
    the circular's own text lacks "or its reinstatement" in clause (a)."""
    ped = d.define("pre-existing disease")
    assert "issued by the insurer or its reinstatement or b)" in ped.text
    assert ped.amended_by is not None
    assert "225/08/2020" in ped.amended_by["reference"]
    assert ped.amended_by["sha256"].startswith("d4727f5bcc58a0ee")
    assert d.define("co-payment").amended_by is None
