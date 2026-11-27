"""B6 item 4: the four rule detectors adapted to one clause (reports/B6_dicey_terms.md §2.4)."""
from __future__ import annotations

from bima.models.term_baselines import (
    MAPPING,
    d1_clause,
    d2_clause,
    d3_clause,
    d4_clause,
    doc_terms,
)

DOC = [
    "2.1 Hospital means any institution established for in-patient care.",
    "We pay Reasonable Customary Charges at the Network Hospital.",
    "Reasonable Customary Charges are decided case by case.",
]


def test_mapping_is_the_preregistered_one():
    assert MAPPING == {"D1": "undefined_term", "D2": "discretionary", "D3": "conflicting",
                       "D4": "hidden_limitation"}


def test_d1_flags_a_repeated_undefined_title_case_term():
    terms = doc_terms(DOC)
    assert "hospital" in terms.defined
    assert d1_clause(DOC[1], terms) == 1             # "Reasonable Customary Charges", used twice, undefined
    assert d1_clause(DOC[0], terms) == 0


def test_d1_ignores_a_term_used_once_or_defined():
    doc = ["3.1 Day Care Treatment means treatment taken in a day.",
           "Day Care Treatment is covered.", "Day Care Treatment needs a doctor.",
           "Ambulance Cover Benefit is paid once."]
    terms = doc_terms(doc)
    assert d1_clause(doc[1], terms) == 0             # defined
    assert d1_clause(doc[3], terms) == 0             # used once


def test_d2_matches_discretion_formulations():
    assert d2_clause("Payable at the sole discretion of the Company.") == 1
    assert d2_clause("The Company may waive any document.") == 0


def test_d3_needs_a_reference_to_another_clause():
    assert d3_clause("Subject to Clause 4.2, we pay the claim.") == 1
    assert d3_clause("4.2 Grace Period: thirty days.") == 0


def test_d4_flags_a_standard_exclusion_restated_without_its_code():
    titles = {"Excl03": "30-day waiting period", "Excl01": "Pre-Existing Diseases"}
    assert d4_clause("Claims in the 30-day waiting period are not paid.", titles) == 1
    assert d4_clause("Code Excl03: 30-day waiting period applies.", titles) == 0
    assert d4_clause("Maternity is covered.", titles) == 0
