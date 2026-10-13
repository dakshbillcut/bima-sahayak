"""The four dispute-proneness detectors.

Every number in Phase 6 comes out of this module and none of it had a test.
The detectors are regex-and-graph heuristics over policy prose, so the risk is
not that they crash -- it is that they return a plausible count for the wrong
reason: a Definitions section that was never found, a reference graph with no
edges, a standard exclusion matched on a word too common to mean anything.

Each test below states a document whose correct answer is known by
construction, including the negatives: a detector that fires on everything is
as useless as one that fires on nothing.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.parsing.dispute_signals import (  # noqa: E402
    analyse,
    detect_d1,
    detect_d2,
    detect_d3,
    detect_d4,
)

STANDARD = {
    "Excl01": "Pre-Existing Diseases",
    "Excl02": "Specified disease/procedure waiting period",
    "Excl03": "30-day waiting period",
    "Excl04": "Investigation and Evaluation",
    "Excl05": "Rest Cure, rehabilitation and respite care",
}


# ------------------------------------------------------------------ D1

DEFS_DOC = """
DEFINITIONS
2.1 Hospital means any institution established for in-patient care.
2.2 Cashless Facility means a facility where the payment is made directly.

BENEFITS
The Company shall indemnify Reasonable and Customary Charges incurred at a
Hospital. Reasonable and Customary Charges are payable under Cashless Facility
arrangements. Reasonable and Customary Charges exclude any Network Provider
surcharge. The Network Provider shall bill the Company directly.
"""


def test_d1_finds_a_definitions_section_when_there_is_one():
    d1 = detect_d1(DEFS_DOC)
    assert d1["has_definitions_section"] is True
    assert d1["defined"] >= 2, d1


def test_d1_reports_no_section_rather_than_zero_undefined_terms():
    """The distinction matters: 'no section' and 'nothing undefined' are
    opposite findings, and a detector that conflates them reads a wording
    with no definitions at all as perfectly drafted."""
    d1 = detect_d1("SECTION C. BENEFITS\nThe Company shall indemnify charges.")
    assert d1["has_definitions_section"] is False
    assert d1["undefined"] == 0


def test_d1_counts_a_repeated_undefined_term():
    d1 = detect_d1(DEFS_DOC)
    assert any("customary charges" in e.lower() for e in d1["examples"]), \
        d1["examples"]


def test_d1_phrases_stop_at_a_lowercase_connective():
    """A known limit, pinned so it is a decision and not a surprise.

    ``USED_TERM`` matches runs of Title-Case words, so "Reasonable and
    Customary Charges" surfaces as "Customary Charges": the lowercase "and"
    breaks the run. The term is still detected, and the count is still one
    term, but the reported phrase is truncated. Anyone reading the examples
    column should know that.
    """
    d1 = detect_d1(DEFS_DOC)
    assert not any(e.lower().startswith("reasonable") for e in d1["examples"])
    assert d1["undefined"] >= 1


def test_d1_does_not_count_a_defined_term_as_undefined():
    d1 = detect_d1(DEFS_DOC)
    joined = " ".join(d1["examples"]).lower()
    assert "cashless facility" not in joined
    assert "hospital" not in joined.split(",")


def test_d1_tolerates_hyphen_and_space_variants_of_a_defined_term():
    """'Pre Existing Disease' used, 'Pre-existing Disease' defined: one term."""
    doc = (
        "DEFINITIONS\n"
        "3.1 Pre-existing Disease means any condition diagnosed before inception.\n"
        "BENEFITS\n"
        "No claim for Pre Existing Disease is payable. Pre Existing Disease is\n"
        "excluded for 36 months.\n"
    )
    d1 = detect_d1(doc)
    assert d1["defined"] >= 1, d1
    assert not any("pre existing" in e.lower() for e in d1["examples"]), d1


# ------------------------------------------------------------------ bug 20

def test_definitions_numbered_multi_level_are_read():
    """`2.1 Hospital means ...` is the commonest numbering in these documents.

    Only single-level numbering was accepted, so 17 of 93 wordings extracted
    zero defined terms -- and with nothing defined, every repeated Title-Case
    phrase in the body was counted as undefined. One wording was scored at
    0 defined and 153 undefined; it actually defines 54 (silent bug 20).
    """
    from bima.parsing.dispute_signals import DEFINED_TERM
    for probe, expected in [
        ("2.1 Hospital means an institution.", "Hospital"),
        ("3.1.4 Cashless Facility means a facility.", "Cashless Facility"),
        ("12.10 Reasonable and Customary Charges means charges.",
         "Reasonable and Customary Charges"),
        ("1. Hospital means an institution.", "Hospital"),
        ("(a) Hospital means an institution.", "Hospital"),
        ("Hospital means an institution.", "Hospital"),
    ]:
        m = DEFINED_TERM.search("\n" + probe)
        assert m is not None, f"no defined term found in {probe!r}"
        assert m.group("term").strip() == expected, (probe, m.group("term"))


def test_multi_level_numbering_lowers_the_undefined_count():
    """The consequence, not just the pattern: nothing defined means
    everything undefined."""
    doc = (
        "DEFINITIONS\n"
        "2.1 Network Provider means a hospital enlisted by the Company.\n"
        "2.2 Cashless Facility means direct settlement with the Network Provider.\n"
        "BENEFITS\n"
        "Claims at a Network Provider are settled under Cashless Facility terms.\n"
        "The Network Provider bills the Company. Cashless Facility is subject to\n"
        "pre-authorisation.\n"
    )
    d1 = detect_d1(doc)
    assert d1["defined"] >= 2, d1
    joined = " ".join(d1["examples"]).lower()
    assert "network provider" not in joined, d1["examples"]
    assert "cashless facility" not in joined, d1["examples"]


def test_d1_ignores_a_term_used_only_once():
    doc = """
    DEFINITIONS
    1.1 Hospital means an institution.
    BENEFITS
    The Company pays for Ambulance Charges once only.
    """
    assert detect_d1(doc)["undefined"] == 0


# ------------------------------------------------------------------ D2

def test_d2_finds_each_discretionary_form():
    doc = ("The Company may settle the claim in the opinion of the Company. "
           "Documents must be produced to the satisfaction of the Company. "
           "Benefits are payable at the sole discretion of the Company.")
    d2 = detect_d2(doc)
    assert d2["total"] >= 3
    assert len(d2["by_kind"]) >= 3, d2["by_kind"]


def test_d2_is_silent_on_ordinary_prose():
    doc = ("The Company shall indemnify the Insured Person for Reasonable and "
           "Customary Charges incurred during Hospitalisation, subject to the "
           "Sum Insured and the sub-limits in the Schedule.")
    assert detect_d2(doc)["total"] == 0


def test_d2_counts_repeats_rather_than_kinds():
    one = detect_d2("in the opinion of the Company")["total"]
    three = detect_d2("in the opinion of the Company " * 3)["total"]
    assert one == 1 and three == 3


def test_d2_examples_carry_surrounding_context():
    """An example with no context cannot be checked by a human reader."""
    d2 = detect_d2("Claims are admitted at the sole discretion of the Company "
                   "after review of all documents submitted.")
    assert d2["examples"]
    assert len(d2["examples"][0]) > len("at the sole discretion of the Company")


# ------------------------------------------------------------------ D3

CHAIN_DOC = """
1. Coverage
This section is subject to Clause 2 below.
2. Conditions
The Insured shall comply with Clause 3.
3. Exclusions
No benefit is payable as set out in Clause 4.
4. Definitions
Terms are as defined herein.
"""


def test_d3_builds_the_clause_graph():
    d3 = detect_d3(CHAIN_DOC)
    assert d3["clauses"] >= 4, d3
    assert d3["references"] >= 3, d3


def test_d3_finds_a_chain_of_depth_three():
    d3 = detect_d3(CHAIN_DOC)
    assert d3["max_depth"] >= 3, d3
    assert d3["deep_chains"] >= 1, d3


def test_d3_flags_a_reference_to_a_clause_that_does_not_exist():
    doc = "1. Coverage\nThis is subject to Clause 97 below.\n2. Conditions\nNone."
    assert detect_d3(doc)["dangling"] >= 1


def test_d3_does_not_invent_depth_in_a_flat_document():
    doc = ("1. Coverage\nThe Company indemnifies the Insured.\n"
           "2. Conditions\nPremium is payable annually.\n"
           "3. Exclusions\nWar is excluded.\n")
    d3 = detect_d3(doc)
    assert d3["clauses"] >= 3
    assert d3["deep_chains"] == 0, d3


def test_d3_terminates_on_a_reference_cycle():
    """Clause 1 -> 2 -> 1 must not recurse forever."""
    doc = ("1. One\nSubject to Clause 2.\n"
           "2. Two\nSubject to Clause 1.\n")
    d3 = detect_d3(doc)
    assert d3["max_depth"] <= 8


def test_d3_on_empty_text_is_zero_not_an_error():
    d3 = detect_d3("")
    assert d3["clauses"] == 0 and d3["deep_chains"] == 0


# ------------------------------------------------------------------ D4

def test_d4_counts_cited_codes():
    doc = "Excl01 applies. Excl 02 applies. excl03 applies."
    d4 = detect_d4(doc, STANDARD)
    assert d4["cited"] == 3, d4
    assert d4["missing"] == 18 - 3


def test_d4_flags_a_standard_subject_restated_without_its_code():
    doc = ("EXCLUSIONS\nWe shall not be liable for Pre-Existing Diseases "
           "until 48 months have elapsed.")
    d4 = detect_d4(doc, STANDARD)
    assert any("Excl01" in d for d in d4["duplicated"]), d4["duplicated"]


def test_d4_does_not_flag_a_subject_whose_code_is_cited():
    doc = ("EXCLUSIONS\nExcl01 Pre-Existing Diseases are excluded for "
           "48 months as prescribed.")
    d4 = detect_d4(doc, STANDARD)
    assert not any("Excl01" in d for d in d4["duplicated"]), d4["duplicated"]


def test_d4_missing_never_goes_negative():
    """18 standard exclusions; citing a code twice must not over-count."""
    doc = " ".join(f"Excl{i:02d}" for i in range(1, 19)) * 2
    d4 = detect_d4(doc, STANDARD)
    assert d4["cited"] == 18
    assert d4["missing"] == 0


def test_d4_ignores_a_key_too_short_to_be_distinctive():
    """A two-word title that is also ordinary prose would match everything."""
    d4 = detect_d4("The Company pays for rest and care.", {"Excl05": "Rest"})
    assert d4["duplicated"] == []


# -------------------------------------------------------------- analyse

def test_analyse_fills_every_section():
    doc = DEFS_DOC + CHAIN_DOC + "\nExcl01 applies. In the opinion of the Company."
    sig = analyse(doc, "p.pdf", STANDARD, pages=12)
    assert sig.error is None
    assert sig.path == "p.pdf" and sig.pages == 12
    assert sig.chars == len(doc)
    assert sig.has_definitions_section is True
    assert sig.discretion_total >= 1
    assert sig.clauses >= 4
    assert sig.standard_codes_cited == 1


def test_analyse_rate_is_a_fraction_of_terms_used():
    sig = analyse(DEFS_DOC, "p.pdf", STANDARD)
    assert sig.undefined_rate is None or 0.0 <= sig.undefined_rate <= 1.0


def test_analyse_of_empty_text_does_not_raise():
    sig = analyse("", "empty.pdf", STANDARD)
    assert sig.chars == 0
    assert sig.discretion_total == 0
