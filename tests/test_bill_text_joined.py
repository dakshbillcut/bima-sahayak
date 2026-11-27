"""The line reader on totals and settlement lines whose spaces the OCR lost.

B7's stored OCR readings print the bill's total as "GROSSTOTAL" in 544 of 600
readings. The total pattern needs the space, so the total was read as one
more charge: the bill doubled and could not reconcile. Found while re-scoring
B7 after the ``classify_head`` word-join fix (the failure examples are B7's,
so this is not a held-out test).
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.bills.lines import parse_bill_text

BODY = "Nursing charges  1,000.00\nCBC with ESR  600.00\n"


@pytest.mark.parametrize("label", ["GROSSTOTAL", "GrandTotal", "NETTOTAL", "TotalAmount",
                                   "Totalbillamount", "NetAmount", "BillAmount"])
def test_a_glued_total_is_the_total(label):
    p = parse_bill_text(BODY + f"{label}  1,600.00")
    assert p.printed_total == Decimal("1600.00")
    assert [ln.description for ln in p.lines] == ["Nursing charges", "CBC with ESR"]
    assert p.reconciliation()["status"] == "ok"


@pytest.mark.parametrize("label", ["Amountpaid", "NetPayable", "Paidby insurer", "Roundoff",
                                   "AmountPayable"])
def test_glued_settlement_lines_are_not_charges(label):
    p = parse_bill_text(BODY + f"{label}  500.00\nGROSS TOTAL  1,600.00")
    assert [ln.description for ln in p.lines] == ["Nursing charges", "CBC with ESR"]
    assert p.reconciliation()["status"] == "ok"


@pytest.mark.parametrize("line", ["Totalkneereplacement-surgeonfees  90,000.00",
                                  "Total kneereplacement-surgeon fees  90,000.00"])
def test_a_glued_charge_beginning_with_total_is_still_a_charge(line):
    p = parse_bill_text(line + "\nGROSSTOTAL  90,000.00")
    assert len(p.lines) == 1 and p.lines[0].amount == Decimal("90000.00")
    assert p.printed_total == Decimal("90000.00")


def test_a_glued_subtotal_is_kept_apart():
    p = parse_bill_text(BODY + "SUBTOTAL  1,600.00\nGROSSTOTAL  1,600.00")
    assert len(p.lines) == 2 and p.subtotals
