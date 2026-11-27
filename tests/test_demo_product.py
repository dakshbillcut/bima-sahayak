"""The figures DEMO_SCRIPT.md reads aloud for the three lead/product steps.

All bills, schedules and people are invented; the policies are parsed
wordings. Hand-computed:

**A2, procedure picker.** Femoral Hernia Repair, CGHS rate list (NABH) 2020,
Rs 18,285, tier 1 (x1.00), 3 nights, Star Health Assure with the demo schedule
(room limit 7,500, co-pay 10%):

    heads  26/17/11/7/19/14/6 % of 18,285, each to the rupee   18,284
    room   7,500 x 3                                           22,500
    bill at your entitlement                                   40,784
    co-pay 10%                                                 -4,078.40
    policy pays                                                36,705.60

**W2 on my policy.** The A2 worked example (hospital estimate confirmed) with
a Deluxe room at 12,000 a day for 3 nights:

    non-room lines 1,31,000 + room 36,000                     1,67,000
    gloves -1,800; room excess (12,000 - 7,500) x 3 = -13,500  1,51,700
    co-pay 10% -15,170                                        1,36,530   you pay 30,470

**A4, ICU-only bill.** Special Care Gold (ICU 2% of 5,00,000 = 10,000 a day,
no proportionate clause), 3 ICU days at 15,000:

    bill 45,000 + 18,000 + 21,500 + 9,800                        94,300
    ICU excess (15,000 - 10,000) x 3                            -15,000
    policy should pay                                            79,300
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
_mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mf)


def run(requests: dict, name: str) -> dict:
    path, request = requests[name]
    status, body = dispatch("POST", path, request)
    assert status == 200, body
    return body


def test_the_picked_procedure_figures():
    body = run(_mf.mypolicy_requests(), "mypolicy_estimate_procedure")
    proc = body["admission"]["procedure"]
    assert (proc["name"], proc["source"], proc["year"], proc["schedule_cost"]) == (
        "Femoral Hernia Repair", "CGHS rate list (NABH)", "2020", 18285.0)
    at = next(o for o in body["options"] if o["room"] == "At your entitlement")
    assert (at["bill"], at["policy_pays"], at["you_pay"]) == (40784.0, 36705.6, 4078.4)


def test_the_pack_on_my_policy_figures():
    body = run(_mf.mypolicy_requests(), "mypolicy_preauth")
    e = body["expected"]
    assert (e["bill"], e["policy_pays"], e["you_pay"]) == (167000.0, 136530.0, 30470.0)
    assert {s["rule"]: s["amount"] for s in e["steps"]} == {
        "non_payable_items": 1800.0, "room_rent_cap": 13500.0, "co_pay": 15170.0}
    assert body["flags"][0]["title"].startswith("The room you have chosen is above")
    assert "4,500" in body["flags"][0]["title"]


def test_the_icu_bill_figures():
    body = run(_mf.claim_requests(), "claim_audit_icu")
    assert body["bill"]["gross"] == 94300.0 and body["policy_should_pay"] == 79300.0
    assert (body["bill"]["stay"], body["bill"]["icu_days"],
            body["bill"]["icu_rate_per_day"], body["bill"]["eligible_icu_per_day"]) == (
        "icu", 3, 15000.0, 10000.0)
    icu = next(r for r in body["bill"]["lines"] if r["description"] == "ICU charges")
    assert icu["deducted"] == 15000.0


SECTIONS = {
    "## W2 ·": {"12000", "4,500", "1,67,000", "1,36,530", "30,470", "13,500", "1,800"},
    "## A2b ·": {"18,285", "40,784", "36,705"},
    "## A4b ·": {"15,000", "10,000", "94,300", "79,300"},
}


def test_every_figure_in_these_demo_script_sections_is_asserted_above():
    import re
    text = (ROOT / "DEMO_SCRIPT.md").read_text(encoding="utf-8")
    for head, allowed in SECTIONS.items():
        section = text[text.index(head):]
        section = section[:section.index("\n## ", 5)] if "\n## " in section[5:] else section
        quoted = {q.rstrip(",") for q in re.findall(r"₹(\d[\d,]*)", section)}
        assert quoted <= allowed, f"{head}: unasserted figures {quoted - allowed}"
