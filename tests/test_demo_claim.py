"""The figures DEMO_SCRIPT.md reads aloud for "My claim" (A4).

Hand-computed from ``prototype/claim_demo.json``. The bill and the insurer's
letter are invented; the policy is the parsed Star Net Plus wording (room 2%
of sum insured a day, proportionate deduction, exempt heads not stated so the
engine's default applies). Sum insured 5,00,000: room limit 10,000 a day.

    bill            50,000 + 60,000 + 30,000 + 20,000 + 8,000 + 500   = 1,68,500
    gloves          -500 (IRDAI Annexure I)                             1,68,000
    room excess     (12,500 - 10,000) x 4 = -10,000                     1,58,000
    proportionate   ratio 0.8; (60,000 + 30,000 + 8,000) x 0.2 = -19,600
    policy should pay                                                   1,38,400

    the insurer:    500 + 10,000 + 23,600 + 3,000 + 13,140 = 50,240; paid 1,18,260
    may be owed     1,38,400 - 1,18,260                                =   20,140
    not supported   proportionate 23,600 - 19,600 = 4,000; co-pay 13,140 (none in the policy)
    unclear         "reasonable and customary" 3,000
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
_mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mf)


def run(name: str) -> dict:
    path, request = _mf.claim_requests()[name]
    status, body = dispatch("POST", path, request)
    assert status == 200, body
    return body


def test_the_bill_reads_and_reconciles():
    body = run("claim_bill")
    assert len(body["lines"]) == 6 and body["confirmed"] is False
    assert body["reconciliation"]["status"] == "ok"
    assert body["reconciliation"]["printed_total"] == 168500.0
    assert body["room"] == {"rate_per_day": 12500.0, "days": 4}


def test_what_the_policy_should_pay_and_why():
    body = run("claim_audit_no_letter")
    assert (body["bill"]["gross"], body["policy_should_pay"]) == (168500.0, 138400.0)
    rows = {r["description"]: r["deducted"] for r in body["bill"]["lines"]}
    assert rows == {"Room rent (Single AC)": 10000.0, "Surgeon fees": 12000.0,
                    "OT charges": 6000.0, "Pharmacy and medicines": 0.0,
                    "Lab investigations": 1600.0, "Gloves": 500.0}
    assert body["claim_level"] == [] and body["comparison"] is None
    assert body["bill"]["eligible_room_per_day"] == 10000.0


def test_the_letter_reads_and_its_figures_agree():
    body = run("claim_settlement")
    assert (body["claimed"], body["paid"], body["total_deducted"]) == (
        168500.0, 118260.0, 50240.0)
    assert body["reconciliation"]["status"] == "ok"


def test_the_three_verdicts_and_the_amount_owed():
    c = run("claim_audit")["comparison"]
    verdicts = {i["description"]: (i["verdict"], i["unsupported_amount"]) for i in c["items"]}
    assert verdicts == {
        "Gloves": ("consistent", 0.0),
        "Room rent excess over eligibility": ("consistent", 0.0),
        "Proportionate deduction": ("not_supported", 4000.0),
        "Reasonable and customary deduction": ("unclear", 0.0),
        "Co-payment 10%": ("not_supported", 13140.0)}
    assert c["amount_you_may_be_owed"] == 20140.0
    assert (c["not_supported_total"], c["unclear_total"]) == (17140.0, 3000.0)
    assert c["owed_range"]["low"] <= 20140.0 <= c["owed_range"]["high"]


def test_the_diagnostics_note_states_what_is_at_stake():
    body = run("claim_audit")
    [note] = [n for n in body["notes"] if "investigation (diagnostic)" in n]
    assert "Rs 1,600" in note
    assert body["regulatory_notes"][0]["reference"] == "IRDAI/HLT/REG/CIR/151/06/2020"
    assert [d["label"] for d in body["disputed_items"]] == [
        "Proportionate deduction", "Co-payment 10%"]


def test_the_claim_pack():
    pack = run("claim_pack")
    form = {f["label"]: f for f in pack["form"]}
    assert form["a) ii. Hospitalization Expenses (Rs)"]["value"] == "1,68,500"
    assert form["a) Policy No"]["value"] == "P/141100/01/2026/004521"
    assert pack["source"]["reference"] == "IRDAI/TPA/REG/CIR/130/06/2020"
    assert "Rs 1,68,500" in pack["cover_letter"]
    assert "Date: 5 September 2026" in pack["cover_letter"]
    assert all(f["blank"] for f in pack["form"] if f["section"].startswith("G."))


def test_every_figure_in_the_demo_script_section_is_one_of_these():
    text = (ROOT / "DEMO_SCRIPT.md").read_text(encoding="utf-8")
    section = text[text.index("## A4 ·"):]
    section = section[:section.index("\n## ", 5)] if "\n## " in section[5:] else section
    allowed = {"1,68,500", "1,38,400", "1,18,260", "20,140", "10,000", "12,500", "19,600",
               "23,600", "4,000", "13,140", "3,000", "500", "1,600", "5,00,000"}
    quoted = {q.rstrip(",") for q in re.findall(r"₹(\d[\d,]*)", section)}
    assert quoted <= allowed, f"unasserted figures in the script: {quoted - allowed}"
