"""A2 endpoints: library, schedule, hospital estimate, estimate, pre-auth."""
from __future__ import annotations

import base64

from bima.api.router import dispatch

from .test_bill_lines import ESTIMATE
from .test_personal_policy import PAGE_1, PAGE_2

LIBRARY_DOC = "73ff738922e11968"          # Aditya Birla Activ One MAX

REQUEST = {
    "policy": {"doc_id": LIBRARY_DOC},
    "schedule_text": PAGE_1 + "\f" + PAGE_2,
    "personal": {"claims_paid_this_year": 0},
    "admission": {"date": "2026-12-01", "procedure_name": "Hernia repair",
                  "procedure_cost": 150000, "days": 4,
                  "for_declared_condition": False, "member_age": 41},
}


def post(path: str, body: dict) -> tuple[int, dict]:
    return dispatch("POST", path, body)


def test_library_search_by_uin():
    status, body = post("/api/mypolicy/library", {"query": "ADIHLIP27048V022627"})
    assert status == 200 and body["count"] >= 1
    assert body["results"][0]["uin"] == "ADIHLIP27048V022627"
    assert "not every product" in body["note"]


def test_library_search_needs_two_characters():
    status, body = post("/api/mypolicy/library", {"query": "a"})
    assert status == 400 and "query" in body["error"]


def test_schedule_fields_come_back_with_page_and_quote_and_nothing_is_stored():
    status, body = post("/api/mypolicy/schedule", {"text": PAGE_1 + "\f" + PAGE_2})
    assert status == 200 and body["stored"] is False
    got = {f["field"]: f for f in body["fields"]}
    assert got["sum_insured"]["value"] == 750000.0
    assert got["sum_insured"]["page"] == 1
    assert got["sum_insured"]["quote"] == "Sum Insured (Rs.): 7,50,000"
    assert got["declared_conditions"]["page"] == 2
    assert [m["age"] for m in got["members"]["value"]] == [41, 39, 11]
    assert body["conflicts"] == {}


def test_schedule_conflicts_are_reported():
    text = PAGE_1 + "\nSum Insured: Rs. 10,00,000 on renewal\n"
    status, body = post("/api/mypolicy/schedule", {"text": text})
    assert status == 200
    assert body["conflicts"]["sum_insured"] == [750000.0, 1000000.0]
    assert any("sum_insured" in n for n in body["notes"])


def test_schedule_rejects_bad_uploads_with_the_field_named():
    assert post("/api/mypolicy/schedule", {})[0] == 400
    status, body = post("/api/mypolicy/schedule", {"pdf_base64": "not base64!"})
    assert status == 400 and "pdf_base64" in body["error"]
    junk = base64.b64encode(b"this is not a pdf").decode()
    status, body = post("/api/mypolicy/schedule", {"pdf_base64": junk})
    assert status == 400 and "pdf_base64" in body["error"]


def test_hospital_estimate_returns_lines_to_confirm():
    status, body = post("/api/mypolicy/hospital-estimate", {"text": ESTIMATE})
    assert status == 200
    assert body["needs_confirmation"] is True and body["stored"] is False
    assert body["reconciliation"]["status"] == "ok"
    assert len(body["lines"]) == 8
    assert body["room"] == {"rate_per_day": 6000.0, "days": 3}


def test_estimate_on_a_library_policy_with_a_schedule():
    """Schedule: 7,50,000, co-pay 10%, room 7,500 a day. This wording states no
    proportionate deduction, so one category up costs the room excess only.

    At entitlement: 30,000 + 1,50,000 = 1,80,000; co-pay 18,000; pays 1,62,000.
    One category up (15,000 a day): bill 2,10,000; excess 30,000 -> 1,80,000;
    co-pay 18,000; pays 1,62,000; you pay 48,000."""
    status, body = post("/api/mypolicy/estimate", REQUEST)
    assert status == 200, body
    rooms = {o["room"]: o for o in body["options"]}
    at = rooms["At your entitlement"]
    assert (at["bill"], at["policy_pays"], at["you_pay"]) == (180000.0, 162000.0, 18000.0)
    up = rooms["One category up"]
    assert (up["bill"], up["policy_pays"], up["you_pay"]) == (210000.0, 162000.0, 48000.0)
    assert body["assumptions"] == [] and body["still_to_ask"] == []
    assert body["stored"] is False
    sources = {f["field"]: f["source_label"] for f in body["fields"]}
    assert sources["sum_insured"] == "from your schedule, page 1"
    assert sources["claims_paid_this_year"] == "you told us"
    assert body["sum_insured"]["available_before"] == 825000.0


def test_what_the_user_types_overrides_the_schedule_reading():
    req = {**REQUEST, "personal": {"claims_paid_this_year": 0, "sum_insured": 100000}}
    status, body = post("/api/mypolicy/estimate", req)
    assert status == 200
    sources = {f["field"]: f for f in body["fields"]}
    assert sources["sum_insured"]["value"] == 100000.0
    assert sources["sum_insured"]["source_label"] == "you told us"


def test_estimate_without_a_schedule_lists_what_it_assumed():
    req = {"policy": {"doc_id": LIBRARY_DOC},
           "admission": {"date": "2026-12-01", "procedure_cost": 150000}}
    status, body = post("/api/mypolicy/estimate", req)
    assert status == 200
    asked = {q["field"] for q in body["still_to_ask"]}
    assert {"sum_insured", "cumulative_bonus", "claims_paid_this_year",
            "continuous_since"} <= asked
    for row in body["assumptions"]:
        assert row["moves_by"] == round(
            row["you_pay_alternative"] - row["you_pay_assumed"], 2)


def test_estimate_with_the_hospitals_confirmed_lines():
    _, parsed = post("/api/mypolicy/hospital-estimate", {"text": ESTIMATE})
    req = {**REQUEST, "admission": {**REQUEST["admission"], "procedure_cost": None,
                                    "lines": parsed["lines"], "days": 3}}
    status, body = post("/api/mypolicy/estimate", req)
    assert status == 200, body
    at = next(o for o in body["options"] if o["room"] == "At your entitlement")
    # room 7,500 x 3 = 22,500 plus the 1,31,000 of non-room lines
    assert at["bill"] == 153500.0


def test_estimate_errors_name_the_field():
    for req, needle in (
            ({"admission": {"date": "2026-12-01"}}, "policy"),
            ({"policy": {"doc_id": "nope"}, "admission": {"date": "2026-12-01"}}, "library"),
            ({"policy": {"doc_id": LIBRARY_DOC}}, "admission.date"),
            ({"policy": {"doc_id": LIBRARY_DOC}, "admission": {"date": "2026-12-01"}},
             "procedure_cost"),
            ({**REQUEST, "personal": {"sum_insured": "lots"}}, "personal.sum_insured"),
            ({**REQUEST, "personal": {"co_pay_pct": 140}}, "co_pay_pct"),
            ({**REQUEST, "admission": {**REQUEST["admission"], "date": "2020-01-01"}},
             "before the policy started")):
        status, body = post("/api/mypolicy/estimate", req)
        assert status == 400 and needle in body["error"], (req, body)


def test_preauth_pack_uses_the_personal_estimate():
    """Deluxe at 12,000 against 7,500: excess 4,500 x 4 = 18,000.
    Bill 48,000 + 1,50,000 = 1,98,000; less 18,000 = 1,80,000; co-pay 18,000.
    Policy pays 1,62,000; you pay 36,000."""
    req = {**REQUEST, "patient": {"name": "Rohan Mehta"},
           "admission": {**REQUEST["admission"], "room_rate_per_day": 12000,
                         "room_type": "Deluxe"}}
    status, body = post("/api/mypolicy/preauth", req)
    assert status == 200, body
    exp = body["expected"]
    assert (exp["bill"], exp["policy_pays"], exp["you_pay"]) == (198000.0, 162000.0, 36000.0)
    assert exp["eligible_room_per_day"] == 7500.0
    stop = body["flags"][0]
    assert stop["severity"] == "stop" and "4,500 per day" in stop["title"]
    assert "proportionate" not in stop["detail"], "this wording has no such clause"
    filled = {f["label"]: f["value"] for f in body["fields"] if f["value"]}
    assert filled["Policy number / name of corporate"] == "P/141100/01/2026/004521"
    assert filled["Name of the patient"] == "Rohan Mehta"
    assert body["source"]["circular"] == "IRDA/HLT/REG/CIR/86/05/2019"
    assert body["flags"][-1]["title"].startswith("Ask for your copy")


def test_preauth_needs_the_room_rate():
    status, body = post("/api/mypolicy/preauth", REQUEST)
    assert status == 400 and "room_rate_per_day" in body["error"]


def test_wording_upload_needs_a_pdf():
    status, body = post("/api/mypolicy/wording", {})
    assert status == 400 and "pdf_base64" in body["error"]
