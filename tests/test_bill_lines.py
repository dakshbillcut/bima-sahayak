"""Line items from bill text, and reconciliation that reports and never repairs."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.bills.lines import classify_head, parse_bill_text

ESTIMATE = """
CITY CARE HOSPITAL - ESTIMATE FOR PLANNED ADMISSION
Patient: R. Mehta            Procedure: Laparoscopic hernia repair

1. Room rent (Single AC)   3 days   6,000        18,000
2. Surgeon fees                                   55,000
3. Anaesthetist fees                              15,000
4. OT charges                                     22,000
5. Hernia mesh (implant)                          18,500
6. Pharmacy and medicines                         12,400
7. Lab investigations                              6,300
8. Surgical gloves and disposables                 1,800

Estimated total                                 1,49,000
Advance payable                                   50,000
"""


def test_the_lines_of_an_estimate_are_read_and_add_up():
    p = parse_bill_text(ESTIMATE)
    assert [(ln.description, ln.head, ln.amount) for ln in p.lines] == [
        ("Room rent (Single AC)", "room", Decimal("18000")),
        ("Surgeon fees", "doctor", Decimal("55000")),
        ("Anaesthetist fees", "doctor", Decimal("15000")),
        ("OT charges", "ot", Decimal("22000")),
        ("Hernia mesh (implant)", "implant", Decimal("18500")),
        ("Pharmacy and medicines", "pharmacy", Decimal("12400")),
        ("Lab investigations", "investigation", Decimal("6300")),
        ("Surgical gloves and disposables", "consumables", Decimal("1800")),
    ]
    assert p.printed_total == Decimal("149000")
    rec = p.reconciliation()
    assert rec["status"] == "ok" and rec["difference"] == 0.0
    assert p.room() == {"rate_per_day": 6000.0, "days": 3}
    assert p.skipped == ["Advance payable 50,000"]
    assert p.as_dict()["needs_confirmation"] is True


def test_a_mismatch_is_shown_with_its_size_and_never_fixed():
    """One line dropped: the lines say 1,30,500 and the paper says 1,49,000."""
    text = ESTIMATE.replace("5. Hernia mesh (implant)                          18,500\n", "")
    p = parse_bill_text(text)
    rec = p.reconciliation()
    assert rec["status"] == "mismatch"
    assert rec["sum_of_lines"] == 130500.0 and rec["printed_total"] == 149000.0
    assert rec["difference"] == -18500.0
    assert "-18,500.00" in rec["message"]
    assert len(p.lines) == 7, "no line is invented to close the gap"


def test_a_misread_digit_is_a_mismatch_too():
    p = parse_bill_text(ESTIMATE.replace("55,000", "56,000"))
    assert p.reconciliation()["status"] == "mismatch"
    assert p.reconciliation()["difference"] == 1000.0


def test_no_printed_total_is_said_not_assumed():
    p = parse_bill_text("Surgeon fees  55,000\nPharmacy  12,000\n")
    rec = p.reconciliation()
    assert rec["status"] == "no_total" and rec["printed_total"] is None
    assert rec["sum_of_lines"] == 67000.0


def test_a_rounding_difference_of_a_rupee_reconciles():
    p = parse_bill_text("Pharmacy  1,200.40\nLab tests  799.90\nTotal  2,000\n")
    assert p.reconciliation()["status"] == "ok"


def test_subtotals_are_kept_apart_from_charges():
    text = ("Room rent 2 days 4,000  8,000\nNursing  2,000\nSub Total  10,000\n"
            "Medicines  5,000\nSub-total  5,000\nGrand Total  15,000\n")
    p = parse_bill_text(text)
    assert [s[1] for s in p.subtotals] == [Decimal("10000"), Decimal("5000")]
    assert p.sum_of_lines == Decimal("15000")
    assert p.reconciliation()["status"] == "ok"


def test_numbers_inside_a_description_are_not_taken_for_quantity_and_rate():
    """'CT scan 64 slice 8,500' is not 64 units at some rate."""
    p = parse_bill_text("CT scan 64 slice        8,500\n")
    [ln] = p.lines
    assert (ln.description, ln.amount, ln.qty, ln.rate) == (
        "CT scan 64 slice", Decimal("8500"), None, None)


def test_lines_without_an_amount_are_ignored():
    p = parse_bill_text("Patient name: A Kumar\nIP No: 4521\nDr. Rao, MS (Ortho)\n")
    assert p.lines == []


@pytest.mark.parametrize("description,head", [
    ("ICU charges", "icu"), ("ICU nursing care", "icu"),
    ("Room rent - twin sharing", "room"), ("General ward bed charges", "room"),
    ("Consultant visit charges", "doctor"), ("Dr. Rao professional fee", "doctor"),
    ("Operation theatre charges", "ot"), ("OT consumables", "consumables"),
    ("Coronary stent (DES)", "implant"), ("Intraocular lens", "implant"),
    ("MRI brain", "investigation"), ("X-Ray chest", "investigation"),
    ("Inj. Ceftriaxone", "pharmacy"), ("Ambulance charges", "ambulance"),
    ("Nursing charges", "nursing"), ("Angioplasty package", "procedure"),
    ("Registration fee", "other"),
])
def test_billing_heads_by_keyword(description, head):
    assert classify_head(description) == head
