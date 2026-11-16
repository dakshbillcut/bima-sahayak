"""The insurer-name mapping: one entity per name, life and general kept apart."""
from __future__ import annotations

import pytest

from bima.scorecard.names import all_matches, match, rules


@pytest.mark.parametrize("raw, entity", [
    ("RESPONDENT: Reliance Nippon Life Insurance Co. Ltd.", "Reliance Nippon Life"),
    ("Reliance General Insurance Company Limited", "Reliance General"),
    ("Birla Sun Life Insurance Co. Ltd.", "Aditya Birla Sun Life"),
    ("Aditya Birla Health Insurance Co. Ltd.", "Aditya Birla Health"),
    ("SBI Life Ins. Co. Ltd.", "SBI Life"),
    ("SBI General Insurance Co. Ltd.", "SBI General"),
    ("Bajaj Allianz Life Insurance Co. Ltd.", "Bajaj Allianz Life"),
    ("Bajaj Allianz General Insurance Co. Ltd.", "Bajaj Allianz General"),
    ("Apollo Munich Health Insurance Co. Ltd.", "Apollo Munich"),
    ("Max Bupa Health Insurance Co. Ltd.", "Niva Bupa"),
    ("M/s Bharati Axa Life Insurance Company Ltd.", "Bharti AXA Life"),
    ("P.N.B.MET Life Insurance Company Limited", "PNB MetLife"),
    ("L.I.C. of India, Divisional Office Kadapa", "LIC"),
    ("Tata AIG Life Insurance Co.Ltd.", "Tata AIA Life"),
    ("Tata AIG General Insurance Co. Ltd.", "Tata AIG"),
])
def test_known_names(raw, entity):
    assert match(raw).name == entity


def test_successors_are_noted_not_merged():
    apollo = match("Apollo Munich Health Insurance")
    assert apollo.name == "Apollo Munich" and "HDFC ERGO" in apollo.successor_note
    assert apollo.successor_verified == "no"


def test_a_name_naming_life_never_maps_to_a_non_life_entity():
    # Wherever two patterns match (brand shared by a life and a general
    # company), the file order must pick the life company for a life name.
    for raw in ["Bajaj Allianz Life Insurance Co.", "Future Generali India Life Ins. Co.",
                "Tata AIG Life Insurance Co.", "Kotak Mahindra Life Insurance"]:
        assert len(all_matches(raw)) >= 1
        assert match(raw).sector == "life"


def test_every_rule_names_a_known_sector():
    assert {e.sector for _, e in rules()} <= {"life", "general", "health"}


def test_not_an_insurer_is_unmatched():
    assert match("Mis-sale") is None


@pytest.mark.parametrize("name,entity", [
    ("Acko Life Insurance Limited", "Acko Life"),
    ("Go Digit Life Insurance Limited.", "Go Digit Life"),
    ("Bajaj Life Insurance Limited", "Bajaj Allianz Life"),
    ("ICICI Life Insurance Company Limited", "ICICI Prudential Life"),
    ("IndusInd Nippon Life Insurance Company Limited", "Reliance Nippon Life"),
    ("Generali Central Life Insurance Company Limited", "Future Generali Life"),
    ("Bharti Life Ins Co Ltd", "Bharti AXA Life"),
    ("CignaTTK Health Insurance Company Limited", "ManipalCigna"),
    ("Royal Sundram General Insurance Co Ltd", "Royal Sundaram"),
    ("Acko General Insurance Co. Ltd.", "Acko General"),
    ("Go Digit General Insurance Ltd", "Go Digit"),
])
def test_names_in_irdai_2026_lists(name, entity):
    # 16 Nov 2026: census names; renames merged only where the registration number matches.
    assert match(name).name == entity
