"""A4 endpoints: read the bill, read the settlement, audit."""
from __future__ import annotations

import base64

from bima.api.router import dispatch

from .test_claim_audit import WRONGFUL

BILL_TEXT = """
CITY CARE HOSPITAL - FINAL BILL
IP No: 44521          Bill No: FB/2026/9912
Admission: 11/08/2026     Discharge: 15/08/2026

1. Room rent (Single AC)   4 days   8,000        32,000
2. Surgeon fee                                    60,000
3. OT charges                                     30,000
4. Pharmacy                                       20,000
5. Gloves                                            500

Grand Total                                     1,42,500
Advance paid                                      40,000
"""

#: A library policy with a 1% room cap and no proportionate clause, plus the
#: user's own values: sum insured 5,00,000, co-pay 10%.
POLICY = {"policy": {"doc_id": "d6b8e0206cd1e4a6"},
          "personal": {"sum_insured": 500000, "cumulative_bonus": 0, "deductible": 0,
                       "co_pay_pct": 10, "claims_paid_this_year": 0,
                       "continuous_since": "2020-01-01", "declared_conditions": []}}


def post(path: str, body: dict) -> tuple[int, dict]:
    return dispatch("POST", path, body)


def confirmed_bill(**extra) -> dict:
    _, read = post("/api/claim/bill", {"text": BILL_TEXT})
    return {"lines": read["lines"], "confirmed": True,
            "admission_date": "2026-08-11", "discharge_date": "2026-08-15",
            "diagnosis": "Hernia repair", "member_age": 45, **extra}


def test_the_bill_is_read_into_unconfirmed_lines():
    status, body = post("/api/claim/bill", {"text": BILL_TEXT})
    assert status == 200
    assert body["confirmed"] is False and body["needs_confirmation"] is True
    assert body["stored"] is False
    assert [(ln["description"], ln["head"], ln["amount"]) for ln in body["lines"]] == [
        ("Room rent (Single AC)", "room", 32000.0), ("Surgeon fee", "doctor", 60000.0),
        ("OT charges", "ot", 30000.0), ("Pharmacy", "pharmacy", 20000.0),
        ("Gloves", "consumables", 500.0)]
    assert body["reconciliation"]["status"] == "ok"
    assert body["room"] == {"rate_per_day": 8000.0, "days": 4}
    assert body["reading"]["method"] == "text"
    assert "synthetic bills only" in body["check"]


def test_a_bill_that_does_not_add_up_is_returned_with_the_mismatch():
    status, body = post("/api/claim/bill", {"text": BILL_TEXT.replace("60,000", "66,000")})
    assert status == 200
    assert body["reconciliation"]["status"] == "mismatch"
    assert body["reconciliation"]["difference"] == 6000.0


def test_reading_errors_name_the_problem():
    assert post("/api/claim/bill", {})[0] == 400
    status, body = post("/api/claim/bill", {"text": "no amounts here\njust words\n"})
    assert status == 400 and "no line ending in an amount" in body["error"]
    status, body = post("/api/claim/bill", {"file_base64": "!!!"})
    assert status == 400 and "base64" in body["error"]
    junk = base64.b64encode(b"plain bytes, not a pdf or image").decode()
    status, body = post("/api/claim/bill", {"file_base64": junk})
    assert status == 400 and "neither a PDF nor an image" in body["error"]


def test_the_settlement_letter_is_read_into_unconfirmed_deductions():
    status, body = post("/api/claim/settlement", {"text": WRONGFUL})
    assert status == 200 and body["confirmed"] is False
    assert body["paid"] == 71775.0 and body["claimed"] == 142500.0
    assert len(body["deductions"]) == 6
    assert body["reconciliation"]["status"] == "ok"


def test_nothing_is_computed_on_an_unconfirmed_bill():
    bill = confirmed_bill()
    bill["confirmed"] = False
    status, body = post("/api/claim/audit", {**POLICY, "bill": bill})
    assert status == 400 and "bill.confirmed" in body["error"]


def test_nothing_is_compared_with_an_unconfirmed_settlement():
    _, letter = post("/api/claim/settlement", {"text": WRONGFUL})
    status, body = post("/api/claim/audit",
                        {**POLICY, "bill": confirmed_bill(), "settlement": letter})
    assert status == 400 and "settlement.confirmed" in body["error"]


def test_audit_on_a_library_policy():
    """Star Special Care Gold as parsed: room 1% of sum insured, no
    proportionate clause. With the user's 10% co-pay:

    gloves -500; room excess (8,000-5,000) x 4 = -12,000; balance 1,30,000;
    co-pay -13,000; policy should pay 1,17,000."""
    status, body = post("/api/claim/audit", {**POLICY, "bill": confirmed_bill()})
    assert status == 200, body
    assert body["bill"]["gross"] == 142500.0
    assert body["policy_should_pay"] == 117000.0
    assert body["comparison"] is None and body["offer_appeal"] is False
    assert body["stored"] is False


def test_audit_with_the_insurers_letter_finds_what_is_not_supported():
    """The insurer took a 41,250 proportionate deduction this wording has no
    clause for, 5,000 off the theatre charge and 4,000 as 'customary'.
    Paid 71,775 against 1,17,000: 45,225 may be owed."""
    _, letter = post("/api/claim/settlement", {"text": WRONGFUL})
    letter["confirmed"] = True
    status, body = post("/api/claim/audit",
                        {**POLICY, "bill": confirmed_bill(), "settlement": letter})
    assert status == 200, body
    c = body["comparison"]
    assert c["amount_you_may_be_owed"] == 45225.0
    by = {i["description"]: i for i in c["items"]}
    assert by["Proportionate deduction"]["verdict"] == "not_supported"
    assert by["Proportionate deduction"]["unsupported_amount"] == 41250.0
    assert "no clause" in by["Proportionate deduction"]["why"]
    assert by["OT charges"]["verdict"] == "not_supported"
    assert by["Reasonable and customary deduction"]["verdict"] == "unclear"
    assert body["offer_appeal"] is True
    assert {d["label"] for d in body["disputed_items"]} == {
        "Proportionate deduction", "OT charges"}


def test_the_category_is_worked_out_from_the_words_not_taken_from_the_request():
    """A caller cannot relabel a co-pay as something the engine will wave through."""
    letter = {"confirmed": True, "paid": 100000, "claimed": 142500, "deductions": [
        {"description": "Co-payment 30%", "amount": 42500, "category": "documents"}]}
    status, body = post("/api/claim/audit",
                        {**POLICY, "bill": confirmed_bill(), "settlement": letter})
    assert status == 200
    [item] = body["comparison"]["items"]
    assert item["category"] == "co_pay" and item["verdict"] == "not_supported"


def test_audit_errors_name_the_field():
    for req, needle in (
            ({**POLICY}, "bill"),
            ({**POLICY, "bill": {**confirmed_bill(), "admission_date": "soon"}},
             "bill.admission_date"),
            ({**POLICY, "bill": confirmed_bill(),
              "settlement": {"confirmed": True, "deductions": []}}, "settlement.paid"),
            ({"bill": confirmed_bill()}, "policy")):
        status, body = post("/api/claim/audit", req)
        assert status == 400 and needle in body["error"], (needle, body)
