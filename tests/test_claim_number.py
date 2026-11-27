"""A5: the insurer's claim number, read from the settlement letter.

Deterministic: a value counts only when it follows a claim label and has a
digit. Two different numbers are not resolved by guessing; none is "not
found", and the letter keeps its blank for the user to fill.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bima.claims.settlement import parse_settlement_text, read_claim_number

from .test_api_claim import POLICY, confirmed_bill, post
from .test_claim_audit import CORRECT, WRONGFUL

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("line,value", [
    ("Claim No: CL/2026/118822", "CL/2026/118822"),
    ("Claim No.: CL/2026/118822.", "CL/2026/118822"),
    ("CLAIM NUMBER - 9876543", "9876543"),
    ("Claim ID: ABC-123", "ABC-123"),
    ("Our Claim Ref No. MA/24/77812", "MA/24/77812"),
    ("CCN: 12345678", "12345678"),
    ("Claim Intimation No: 2024-HLT-0091", "2024-HLT-0091"),
    ("Claim Control No 556677", "556677"),
    ("Claim No:\tcl-9a", "cl-9a"),
    ("Your claim no. 4455, regarding claim no. 4455", "4455"),
])
def test_a_labelled_claim_number_is_read_as_printed(line, value):
    got = read_claim_number(f"SETTLEMENT ADVICE\n{line}\nAmount claimed 1,000\n")
    assert (got.status, got.value, got.source_line) == ("found", value, 2)


@pytest.mark.parametrize("line", [
    "Claim Amount 1,42,500",          # an amount, not a number label
    "Amount claimed 1,42,500",
    "Claimed amount 2,000",
    "Policy No: P/123/2024",           # other numbers have their own labels
    "IPD No: C061-202608-1234",
    "AL No: 99881",
    "UHID: 778812",
    "Claim No: Not applicable",        # no digit: not a number
    "Claim noted on 12-08-2026",
    "Claims # 77-1",
])
def test_other_numbers_and_unlabelled_values_are_not_read(line):
    assert read_claim_number(line).status == "not_found"


def test_two_different_claim_numbers_are_not_resolved_by_guessing():
    got = read_claim_number("Claim No: CL/1\nRef: claim no CL/2")
    assert got.status == "ambiguous"
    assert got.value is None
    assert got.candidates == ("CL/1", "CL/2")


def test_the_test_suites_settlement_letters():
    assert read_claim_number(CORRECT).value == "CL/2026/118822"
    nothing = read_claim_number(WRONGFUL)
    assert (nothing.status, nothing.value) == ("not_found", None)
    assert nothing.as_dict()["message"].startswith("not found")


def test_the_demo_settlement_letter():
    demo = json.loads((ROOT / "prototype" / "claim_demo.json").read_text(encoding="utf-8"))
    assert read_claim_number(demo["settlement_text"]).value == "CL/2026/118822"


def test_the_reader_leaves_the_deductions_unchanged():
    """Adding the claim number to the parse must not move any figure."""
    parsed = parse_settlement_text(CORRECT).as_dict()
    assert parsed["claim_number"]["value"] == "CL/2026/118822"
    assert parsed["paid"] == 86625.0
    assert len(parsed["deductions"]) == 4


# ------------------------------------------------------------ the endpoints


def test_the_settlement_endpoint_returns_the_claim_number_to_confirm():
    status, body = post("/api/claim/settlement", {"text": CORRECT})
    assert status == 200, body
    assert body["claim_number"]["status"] == "found"
    assert body["claim_number"]["value"] == "CL/2026/118822"
    _, none = post("/api/claim/settlement", {"text": WRONGFUL})
    assert none["claim_number"]["status"] == "not_found"


def _appeal(letter_text: str, **settlement_edits):
    _, letter = post("/api/claim/settlement", {"text": letter_text})
    letter.update(settlement_edits, confirmed=True)
    return post("/api/claim/appeal", {**POLICY, "bill": confirmed_bill(),
                                      "settlement": letter})


def test_the_appeal_letter_carries_the_confirmed_claim_number():
    letter_text = WRONGFUL.replace("CLAIM SETTLEMENT ADVICE",
                                   "CLAIM SETTLEMENT ADVICE\nClaim No: CL/2026/118822")
    status, body = _appeal(letter_text)
    assert status == 200, body
    assert body["fact_sheet"]["claim_id"] == "CL/2026/118822"
    assert "claim CL/2026/118822" in body["letter"]["text"]
    assert "[claim number]" not in body["letter"]["text"]
    assert body["letter"]["violations_after"] == []


def test_a_typed_claim_number_is_used_and_a_missing_one_stays_blank():
    status, body = _appeal(WRONGFUL, claim_number="ACME/77/1")
    assert status == 200, body
    assert body["fact_sheet"]["claim_id"] == "ACME/77/1"
    status, body = _appeal(WRONGFUL)          # not found, nothing typed
    assert status == 200, body
    assert body["fact_sheet"]["claim_id"] == "[claim number]"


def test_a_claim_number_with_strange_characters_is_refused():
    status, body = _appeal(WRONGFUL, claim_number="12; DROP <b>")
    assert status == 400
    assert "claim_number" in body["error"]


def test_the_claim_number_moves_no_rupee_figure():
    with_no = WRONGFUL.replace("CLAIM SETTLEMENT ADVICE",
                               "CLAIM SETTLEMENT ADVICE\nClaim No: CL/2026/118822")
    _, a = _appeal(with_no)
    _, b = _appeal(WRONGFUL)
    for key in ("gross_billed", "engine_payable", "insurer_paid", "disputed",
                "deductions_disputed", "deductions_supported"):
        assert a["fact_sheet"][key] == b["fact_sheet"][key]
