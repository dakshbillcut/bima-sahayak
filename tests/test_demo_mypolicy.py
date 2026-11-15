"""The figures DEMO_SCRIPT.md reads aloud for "My policy" (A2).

Hand-computed, from ``prototype/mypolicy_demo.json``. The schedule is
invented; the policy is the parsed Star Health Assure wording.

    non-room lines   55,000 + 15,000 + 22,000 + 18,500 + 12,400 + 6,300 + 1,800 = 1,31,000
    room             7,500 x 3 = 22,500           bill 1,53,500
    gloves           -1,800 (IRDAI Annexure I)         1,51,700
    co-pay 10%       -15,170                           1,36,530   you pay 16,970

    one category up  15,000 x 3 = 45,000          bill 1,76,000
    gloves -1,800; room excess 7,500 x 3 = -22,500;    1,51,700
    co-pay -15,170                                     1,36,530   you pay 39,470
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
_mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mf)


def run(name: str) -> dict:
    path, request = _mf.mypolicy_requests()[name]
    status, body = dispatch("POST", path, request)
    assert status == 200, body
    return body


def test_the_schedule_is_read_with_pages():
    body = run("mypolicy_schedule")
    got = {f["field"]: (f["value"], f["page"]) for f in body["fields"]}
    assert got["sum_insured"] == (750000.0, 1)
    assert got["room_limit_per_day"] == (7500.0, 1)
    assert got["continuous_since"] == ("2024-03-15", 1)
    assert got["declared_conditions"] == (["Hypertension"], 2)


def test_the_hospital_estimate_reconciles_to_its_printed_total():
    body = run("mypolicy_hospital_estimate")
    assert body["reconciliation"]["status"] == "ok"
    assert body["reconciliation"]["printed_total"] == 149000.0


def test_the_two_figures_the_script_reads_aloud():
    rooms = {o["room"]: o for o in run("mypolicy_estimate")["options"]}
    at = rooms["At your entitlement"]
    assert (at["bill"], at["policy_pays"], at["you_pay"]) == (153500.0, 136530.0, 16970.0)
    up = rooms["One category up"]
    assert (up["bill"], up["policy_pays"], up["you_pay"]) == (176000.0, 136530.0, 39470.0)
    assert [s["rule"] for s in up["steps"]] == [
        "non_payable_items", "room_rent_cap", "co_pay"]


def test_the_dated_flag_the_script_points_at():
    """The worked example's first inception is 15 March 2024 (moved from
    2025 on 16 Nov 2026, so the 24-month specified-disease wait, which
    includes hernia, is served before the 1 December 2026 admission once
    Track B attaches the Excl02 lists)."""
    flags = run("mypolicy_estimate")["flags"]
    dated = [f for f in flags if f["date"] == "2024-04-15"]
    assert len(dated) == 1 and dated[0]["severity"] == "info"
    assert "served on 15 April 2024" in dated[0]["title"]
    assert not any(f["date"] and f["date"] > "2026-12-01" for f in flags)


def test_with_a_complete_schedule_nothing_is_assumed():
    body = run("mypolicy_estimate")
    assert body["assumptions"] == []
    assert body["sum_insured"]["available_before"] == 825000.0
    assert body["sum_insured"]["available_after"] == 688470.0


def test_without_the_schedule_the_assumptions_are_listed():
    body = run("mypolicy_estimate_no_schedule")
    rows = {r["field"]: r for r in body["assumptions"]}
    assert "sum_insured" in rows and "member_age" in rows
    # the wording's own co-pay: 10% above age 60, of 1,44,200
    assert rows["member_age"]["moves_by"] == 14420.0
    assert rows["deductible"]["moves_by"] == 25000.0


def test_the_preauth_pack_for_a_deluxe_room():
    """12,000 a day: bill 36,000 + 1,31,000 = 1,67,000; gloves -1,800; excess
    4,500 x 3 = -13,500; co-pay 10% of 1,51,700 = -15,170; pays 1,36,530."""
    exp = run("mypolicy_preauth")["expected"]
    assert (exp["bill"], exp["policy_pays"], exp["you_pay"]) == (167000.0, 136530.0, 30470.0)


def test_every_figure_in_the_demo_script_section_is_one_of_these():
    """The script's A2 section may only quote figures this file asserts."""
    text = (ROOT / "DEMO_SCRIPT.md").read_text(encoding="utf-8")
    section = text[text.index("## A2 ·"):]
    section = section[:section.index("\n## ", 5)] if "\n## " in section[5:] else section
    allowed = {"7,50,000", "75,000", "7,500", "1,49,000", "1,53,500", "1,36,530",
               "16,970", "1,76,000", "39,470", "22,500", "15,000", "8,25,000",
               "6,88,470", "1,800", "15,170"}
    quoted = {q.rstrip(",") for q in re.findall(r"₹(\d[\d,]*)", section)}
    assert quoted <= allowed, f"unasserted figures in the script: {quoted - allowed}"
    assert json.loads((ROOT / "prototype" / "mypolicy_demo.json").read_text(
        encoding="utf-8"))["policy"]["doc_id"] == "9b577e1226bbfde5"
