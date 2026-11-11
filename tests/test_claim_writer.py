"""A4: the claim form, the checklist and the cover letter.

The rule under test: a field is filled from something the user gave, their
schedule or the confirmed bill, or it is blank and says so. Nothing is guessed.
"""
from __future__ import annotations

import re

from bima.api.router import dispatch
from bima.claims.writer import FORM_CHECKLIST, SOURCES

from .test_api_claim import POLICY, confirmed_bill
from .test_claim_audit import WRONGFUL

WHO = {"policyholder": {"name": "Mehta Rohan", "city": "Pune", "other_insurance": False},
       "patient": {"name": "Mehta Rohan", "gender": "Male", "relationship": "Self"},
       "hospital": {"name": "City Care Hospital", "room_category": "Single occupancy",
                    "bill_no": "FB/2026/9912"}}


def pack(**extra) -> dict:
    request = {**POLICY, "bill": confirmed_bill(), "who": WHO,
               "documents_held": ["Hospital Main Bill", "Hospital Discharge Summary"],
               "today": "2026-08-20", **extra}
    request["personal"] = {**POLICY["personal"], "policy_number": "P/141100/01/2026/004521"}
    status, body = dispatch("POST", "/api/claim/pack", request)
    assert status == 200, body
    return body


def by_label(body: dict) -> dict:
    return {f["label"]: f for f in body["form"]}


def test_the_form_cites_the_regulators_document_and_its_cautions():
    src = pack()["source"]
    assert src["reference"] == "IRDAI/TPA/REG/CIR/130/06/2020"
    assert src["annexure"] == "Annexure 30"
    assert src["retrieved"] == "2026-11-11"
    assert src["url"].startswith("https://irdai.gov.in/")
    assert any("scanned" in c for c in src["cautions"])
    assert any("after 2020" in c for c in src["cautions"])


def test_known_fields_are_filled_with_their_source():
    form = by_label(pack())
    assert form["a) Policy No"]["value"] == "P/141100/01/2026/004521"
    assert form["a) Policy No"]["source"] == "you told us"
    assert form["b) Date of commencement of first Insurance without break"]["value"] == "01-01-20"
    assert form["e) Date of Admission"]["value"] == "11-08-26"
    assert form["g) Date of Discharge"]["value"] == "15-08-26"
    assert form["a) ii. Hospitalization Expenses (Rs)"]["value"] == "1,42,500"
    assert form["1. Hospital Main Bill: Amount (Rs)"]["value"] == "1,42,500"
    assert form["a) Name of Hospital where Admitted"]["value"] == "City Care Hospital"
    assert form["c) Age"]["value"] == "45 years"
    assert form["a) Currently covered by any other Mediclaim / Health Insurance"]["value"] == "No"


def test_unknown_fields_are_blank_and_marked_never_guessed():
    form = by_label(pack())
    for label in ("f) Time", "h) Time", "d) Date of Birth", "f) Occupation",
                  "a) i. Pre-hospitalization Expenses (Rs)", "a) Total (Rs)",
                  "c) Company / TPA ID No", "Signature of the Insured"):
        assert form[label]["blank"] and form[label]["value"] == "", label
        assert form[label]["source"], label


def test_bank_details_are_never_filled():
    body = pack(who={**WHO, "policyholder": {**WHO["policyholder"],
                                             "account": "1234567890", "pan": "ABCDE1234F"}})
    for f in body["form"]:
        if f["section"].startswith("G."):
            assert f["blank"] and "do not ask for bank details" in f["source"]
    assert "1234567890" not in str(body) and "ABCDE1234F" not in str(body)


def test_the_total_is_filled_only_when_pre_and_post_are_both_given():
    assert by_label(pack())["a) Total (Rs)"]["blank"]
    who = {**WHO, "pre_hospitalisation": 3500, "post_hospitalisation": 0}
    form = by_label(pack(who=who))
    assert form["a) Total (Rs)"]["value"] == "1,46,000"
    assert form["a) i. Pre-hospitalization Expenses (Rs)"]["value"] == "3,500"


def test_no_paise_on_the_form():
    """The form's guidance: 'In rupees (Do not enter paise values)'."""
    for f in pack()["form"]:
        if "(Rs)" in f["label"] and f["value"]:
            assert re.fullmatch(r"[\d,]+", f["value"]), f


def test_the_checklist_starts_with_the_forms_own_thirteen_items():
    rows = pack()["checklist"]
    assert tuple(r["item"] for r in rows[:13]) == FORM_CHECKLIST
    assert all(r["from_form"] for r in rows[:13])
    held = {r["item"] for r in rows if r["you_have_it"]}
    assert held == {"Hospital Main Bill", "Hospital Discharge Summary"}


def test_the_checklist_follows_the_bill():
    body = pack()
    rows = {r["item"]: r for r in body["checklist"]}
    assert rows["Pharmacy Bill"]["needed"] is True
    assert rows["Operation Theatre Notes"]["needed"] is True
    assert rows["Investigation Reports (Including CT / MRI / USG / HPE)"]["needed"] is False
    assert "Implant invoice and sticker (the label from the implant's box)" not in rows
    assert "Hospital Break-up Bill" in body["missing_documents"]
    assert "Hospital Main Bill" not in body["missing_documents"]


def test_an_accident_claim_adds_the_police_papers():
    body = pack(bill=confirmed_bill(is_accident=True))
    assert any(r["item"] == "MLC report and police FIR" for r in body["checklist"])
    assert by_label(body)["c) Hospitalization due to (Injury / Illness / Maternity)"][
        "value"] == "Injury"


def test_the_cover_letter_quotes_only_audit_figures_and_the_sourced_rule():
    body = pack()
    letter = body["cover_letter"]
    assert "Date: 20 August 2026" in letter
    assert "policy P/141100/01/2026/004521" in letter
    assert "from 11 August 2026 to 15 August 2026" in letter
    assert "Rs 1,42,500" in letter
    assert SOURCES["settlement_time"]["quote"] in letter
    assert "IRDAI/PP&GR/CIR/MISC/117/9/2024" in letter
    assert "1. Hospital Main Bill" in letter and "2. Hospital Discharge Summary" in letter
    # every rupee figure in the letter is the bill total
    assert set(re.findall(r"Rs ([\d,]+)", letter)) == {"1,42,500"}
    assert body["written_by"].startswith("a template")
    assert body["cover_letter_source"]["dated"] == "2024-09-05"


def test_missing_names_leave_visible_placeholders():
    letter = pack(who={})["cover_letter"]
    assert "[patient's name]" in letter and "[hospital's name]" in letter
    assert "Enclosed: [list the documents you are sending]" not in letter


def test_the_pack_needs_a_confirmed_bill_too():
    bill = confirmed_bill()
    bill["confirmed"] = False
    status, body = dispatch("POST", "/api/claim/pack", {**POLICY, "bill": bill})
    assert status == 400 and "bill.confirmed" in body["error"]


def test_a_proportionate_deduction_brings_up_the_regulators_norm_with_its_status():
    _, letter = dispatch("POST", "/api/claim/settlement", {"text": WRONGFUL})
    letter["confirmed"] = True
    _, body = dispatch("POST", "/api/claim/audit",
                       {**POLICY, "bill": confirmed_bill(), "settlement": letter})
    [note] = body["regulatory_notes"]
    assert note["reference"] == "IRDAI/HLT/REG/CIR/151/06/2020"
    assert "Cost of diagnostics" in note["quote"]
    assert "superseded" in note["status"]
    # and none when the insurer made no such deduction
    _, plain = dispatch("POST", "/api/claim/audit", {**POLICY, "bill": confirmed_bill()})
    assert plain["regulatory_notes"] == []
