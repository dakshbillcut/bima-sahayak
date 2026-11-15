"""A5 step 2: the claim understander's findings become the appeal's facts.

`POST /api/claim/appeal` takes the same request as `/api/claim/audit` (the
user's policy, the confirmed bill and the confirmed settlement letter) plus
the letter kind and the complaint dates. Nothing is typed twice: the amount
payable is the engine's, the amount paid is the settlement letter's, and the
deductions in dispute are exactly the ones the audit called "not supported".
"""
from __future__ import annotations

import base64
import io
import zipfile

from bima.api.router import dispatch

from .test_api_claim import POLICY, confirmed_bill, post
from .test_claim_audit import WRONGFUL


def _settlement() -> dict:
    _, letter = post("/api/claim/settlement", {"text": WRONGFUL})
    letter["confirmed"] = True
    return letter


def _request(**extra) -> dict:
    return {**POLICY, "bill": confirmed_bill(), "settlement": _settlement(),
            **extra}


def test_the_audit_findings_are_the_letters_disputed_items():
    status, audit = post("/api/claim/audit", _request())
    assert status == 200, audit
    status, body = post("/api/claim/appeal", _request())
    assert status == 200, body
    sheet = body["fact_sheet"]
    # Payable from the engine, paid from the insurer's letter.
    assert sheet["engine_payable"] == audit["policy_should_pay"] == 117000.0
    assert sheet["insurer_paid"] == 71775.0
    assert sheet["disputed"] == 45225.0
    assert {d["label"] for d in sheet["deductions_disputed"]} == {
        d["label"] for d in audit["disputed_items"]}
    assert {d["label"] for d in sheet["deductions_disputed"]} == {
        "Proportionate deduction", "OT charges"}


def test_the_engines_own_deductions_are_conceded():
    _, body = post("/api/claim/appeal", _request())
    supported = {d["label"] for d in body["fact_sheet"]["deductions_supported"]}
    disputed = {d["label"] for d in body["fact_sheet"]["deductions_disputed"]}
    assert supported, "room excess, gloves and co-pay are the policy's own"
    assert not supported & disputed


def test_the_drafted_letter_passes_the_fact_lock_offline():
    _, body = post("/api/claim/appeal", _request())
    assert body["offline"] is True
    assert body["letter"]["source"] == "template"
    assert body["letter"]["violations_after"] == []
    text = body["letter"]["text"]
    assert "Proportionate deduction" in text
    assert "45,225" in text


def test_the_policy_number_and_insurer_come_from_what_the_user_gave():
    req = _request()
    req["personal"] = {**req["personal"], "policy_number": "P/2026/778899"}
    _, body = post("/api/claim/appeal", req)
    assert body["fact_sheet"]["policy_no"] == "P/2026/778899"
    assert "P/2026/778899" in body["letter"]["text"]
    _, plain = post("/api/claim/appeal", _request())
    assert plain["fact_sheet"]["policy_no"] == "[policy number]"


def test_the_ombudsman_letter_uses_the_complaint_dates():
    req = _request(kind="ombudsman", representation_sent="2026-09-01",
                   insurer_reply="rejected", reply_received="2026-09-20",
                   filing_on="2026-10-22")
    status, body = post("/api/claim/appeal", req)
    assert status == 200, body
    assert body["kind"] == "ombudsman"
    assert body["eligibility"]["status"] in ("eligible", "eligible_capped")
    assert body["letter"]["violations_after"] == []


def test_an_appeal_needs_the_insurers_settlement():
    req = _request()
    del req["settlement"]
    status, body = post("/api/claim/appeal", req)
    assert status == 400
    assert "settlement" in body["error"]


def test_no_appeal_is_drafted_when_nothing_is_disputed():
    """A settlement that matches the policy leaves nothing to dispute; the
    route says so rather than drafting a letter with an empty dispute."""
    letter = _settlement()
    letter["deductions"] = []
    letter["paid"] = 117000
    letter["claimed"] = 142500
    letter["total_deducted"] = None
    status, body = post("/api/claim/appeal", _request(settlement=letter))
    assert status == 400
    assert "nothing to dispute" in body["error"]


def test_the_claim_appeal_exports_to_word():
    status, body = dispatch("POST", "/api/appeal/export",
                            _request(format="docx"))
    assert status == 200, body
    data = base64.b64decode(body["content_base64"])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    assert "Proportionate deduction" in xml
    assert body["violations"] == []


def test_the_claim_path_templates_pass_their_own_lock():
    """A template letter is not re-checked when it is served, so
    `violations_after == []` says nothing about it. Check the text itself:
    A4's reasons ("no clause allowing ...") are quoted verbatim."""
    from bima.api.appeal import _claim_sheet_and_eligibility
    from bima.appeal import factlock, letters
    from bima.appeal.factsheet import with_dates

    for kind, extra in (("grievance", {}),
                        ("ombudsman", {"representation_sent": "2026-09-01",
                                       "insurer_reply": "rejected",
                                       "reply_received": "2026-09-20",
                                       "filing_on": "2026-10-22"})):
        sheet, elig = _claim_sheet_and_eligibility(_request(**extra))
        sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                           ombudsman_open_from=elig.open_from)
        text = (letters.grievance_template(sheet) if kind == "grievance"
                else letters.ombudsman_template(sheet, elig))
        rules = tuple(f.rule for f in elig.findings) + ("13(1)(b)", "14(3)(a)", "17(7)")
        assert factlock.verify(text, sheet, extra_rules=rules) == [], kind


def test_precedents_are_suggested_not_inserted():
    """BM25 relevance is weak (B1: nDCG@10 about 0.35), so retrieved awards
    are offered, not cited: the letter cites only what the user adds."""
    from bima.api.models import PROVIDER
    _, body = post("/api/claim/appeal", _request())
    sug = body["precedent_suggestions"]
    if not PROVIDER.status()["loaded"]:
        assert sug["available"] is False
        return
    assert sug["available"] is True and "bm25" in sug["method"].lower()
    for p in sug["awards"]:
        assert p["case_no"] and p["outcome"] == "allowed"
    assert body["fact_sheet"]["precedents"] == []


def test_a_precedent_the_user_adds_is_cited_by_case_number():
    _, body = post("/api/claim/appeal", _request())
    awards = body["precedent_suggestions"].get("awards") or []
    if not awards:
        return
    status, cited = post("/api/claim/appeal", _request(precedents=awards[:1]))
    assert status == 200, cited
    assert awards[0]["case_no"] in cited["letter"]["text"]
    assert cited["letter"]["violations_after"] == []
