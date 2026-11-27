"""A6: reading uploaded health and life schedules (synthetic text only)."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from bima.portfolio import documents as d

ROOT = Path(__file__).resolve().parents[1]
DEMO = json.loads((ROOT / "prototype" / "portfolio_demo.json").read_text(encoding="utf-8"))


def values(res, name):
    return [r.value for r in res.readings.get(name, [])]


def test_health_schedule_premium_frequency_floater_and_uin():
    res = d.read_health(DEMO["documents"]["health_schedule"].split("\f"))
    assert values(res, "sum_insured") == [Decimal(500000)]
    assert values(res, "premium") == [Decimal(24310)]          # not the GST line
    assert values(res, "premium_before_tax") == [Decimal(20602)]
    assert values(res, "premium_frequency") == ["annual"]
    assert values(res, "floater") == [True]
    assert values(res, "uin") == ["SHAHLIP26048V032526"]
    assert res.conflicts == {}
    r = res.readings["premium"][0]
    assert r.page == 1 and "24,310" in r.quote
    assert [m["doc_id"] for m in d.library_matches(res)] == ["9b577e1226bbfde5"]


def test_two_different_totals_are_a_conflict_not_a_pick():
    res = d.read_health(["Sum Insured: 3,00,000\nTotal Premium: Rs 12,000\n",
                         "Renewal Premium: Rs 13,500\n"])
    assert res.conflicts["premium"] == [Decimal(12000), Decimal(13500)]
    assert res.one("premium") is None


def test_individual_cover_reads_as_not_floater():
    res = d.read_health(["Policy Type: Individual\nSum Insured: Rs 5,00,000\n"])
    assert values(res, "floater") == [False]


def test_life_schedule_fields():
    res = d.read_life([DEMO["documents"]["life_schedule"]])
    assert values(res, "sum_assured") == [Decimal(10000000)]
    assert values(res, "premium") == [Decimal(18000)]
    assert values(res, "premium_frequency") == ["annual"]
    assert values(res, "start") == [date(2024, 12, 15)]
    assert values(res, "end") == [date(2054, 12, 14)]
    assert values(res, "next_due") == [date(2026, 12, 15)]
    assert values(res, "policy_term_years") == [30]
    assert values(res, "premium_term_years") == [30]
    assert values(res, "life_assured") == ["Rohan Mehta"]
    assert values(res, "product_name") == ["Example Term Protect"]
    assert values(res, "uin") == ["999N999V01"]
    assert res.conflicts == {}


def test_plan_type_from_the_uin_letter_then_the_name():
    assert d.life_plan_type("999L999V01", "Anything")["value"] == "ulip"
    assert d.life_plan_type("999N999V01", "Example Term Protect")["value"] == "term"
    assert d.life_plan_type("999N999V01", "Example Endowment Plan")["value"] == "endowment"
    got = d.life_plan_type("999N999V01", "Example Savings Plan")
    assert got["value"] is None and "not stated" in got["from"]


def test_detect_kind():
    assert d.detect_kind(DEMO["documents"]["health_schedule"].split("\f")) == "health"
    assert d.detect_kind([DEMO["documents"]["life_schedule"]]) == "life"
    assert d.detect_kind(["Hello"]) == "unknown"


def test_frequency_words():
    for raw, want in (("Mode of Payment: Half-Yearly", "half_yearly"),
                      ("Premium Payment Mode: Monthly", "monthly"),
                      ("Payment Frequency: Quarterly", "quarterly"),
                      ("Mode of payment: Single", "single")):
        res = d.read_life([raw])
        assert values(res, "premium_frequency") == [want], raw
