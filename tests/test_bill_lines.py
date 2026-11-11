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


# ---- found on the A4 evaluation's development set (cases 1 to 60) ----------


def test_gross_total_is_the_total_not_a_charge():
    p = parse_bill_text("Surgeon fees  55,000.00\nGROSS TOTAL  55,000.00\n")
    assert len(p.lines) == 1 and p.printed_total == Decimal("55000.00")
    assert p.reconciliation()["status"] == "ok"


def test_a_line_ending_in_a_date_is_not_a_charge():
    """'Discharge: 2024-06-03' was read as a charge of 3 rupees."""
    p = parse_bill_text("Admission: 2024-06-01   Discharge: 2024-06-03\n"
                        "Bill date 03/06/2024\nSurgeon fees  55,000.00\nTotal  55,000.00\n")
    assert [ln.description for ln in p.lines] == ["Surgeon fees"]
    assert p.reconciliation()["status"] == "ok"


def test_serial_numbers_are_stripped_with_or_without_a_dot():
    p = parse_bill_text(" 1  Room charges - Twin Sharing (day 1)   4,000.00\n"
                        "12  2D Echocardiography   2,930.00\n3. Gloves  120.00\n")
    assert [ln.description for ln in p.lines] == [
        "Room charges - Twin Sharing (day 1)", "2D Echocardiography", "Gloves"]
    assert [ln.head for ln in p.lines] == ["room", "investigation", "consumables"]


@pytest.mark.parametrize("description,head", [
    ("Inguinal hernia repair (mesh) - surgeon fees", "doctor"),
    ("Coronary angioplasty with stent - surgeon fees", "doctor"),
    ("Anaesthetist charges", "doctor"),
    ("Surgical dressing pack", "consumables"), ("IV cannula 20G", "consumables"),
    ("Urine collection bag", "consumables"), ("Suction catheter", "consumables"),
    ("CBC with ESR", "investigation"), ("Blood culture and sensitivity", "investigation"),
    ("HbA1c", "investigation"), ("Pharmacy - Inj Monocef 1g", "pharmacy"),
    ("Pharmacy - IV fluids RL 500ml", "pharmacy"), ("Implant - prosthesis", "implant"),
])
def test_billing_heads_found_wrong_on_the_development_set(description, head):
    assert classify_head(description) == head


def test_a_charge_that_begins_with_the_word_total_is_a_charge():
    """'Total knee replacement - surgeon fees' was taken for the bill's total
    and a 1,28,925 line vanished."""
    p = parse_bill_text("Total knee replacement - surgeon fees   1,28,925.00\n"
                        "Implant - prosthesis   90,000.00\nTotal   2,18,925.00\n")
    assert [ln.description for ln in p.lines] == [
        "Total knee replacement - surgeon fees", "Implant - prosthesis"]
    assert p.printed_total == Decimal("218925.00")
    assert p.reconciliation()["status"] == "ok"


@pytest.mark.parametrize("label", ["Total", "TOTAL Rs.", "Total payable", "Grand Total",
                                   "Total bill amount", "Total (inclusive of taxes)"])
def test_total_labels_are_still_totals(label):
    p = parse_bill_text(f"Surgeon fees  500\n{label}  500\n")
    assert len(p.lines) == 1 and p.printed_total == Decimal("500")


def test_bed_pan_and_safety_pin_are_charges_but_pan_and_pin_are_labels():
    p = parse_bill_text("Bed pan  1,420.00\nSafety pin  20.00\nPAN  4455\nPIN  411001\n"
                        "Hospital PAN No  9912\n")
    assert [ln.description for ln in p.lines] == ["Bed pan", "Safety pin"]
