"""The figures DEMO_SCRIPT.md reads aloud for "ULIP / endowment true cost" (A7).

The illustration is synthetic (``bima.ulip.synthetic``, ``bima.api.ulip.DEMO_ULIP``):
1,00,000 a year for 10 years, a 15-year term, age 35, sum assured 10,00,000.
The IRRs were checked by code against Excel's IRR (``tests/data/ulip_irr_excel.json``,
cases ``demo_*``), not by hand:

    8%:  paid 10,00,000; fund at year 15 18,11,875  -> IRR 5.70% (Excel 5.6967%)
    4%:  fund at year 15 12,03,349                  -> IRR 1.77% (Excel 1.7663%)
    printed net yield at 8% 5.82%: above the IRR, because Annexure 1's net yield
    leaves out mortality charges
    term premium 10,000 (an example input), 1% expenses: index fund at 7% ends
    at 18,04,596 (Excel, cell by cell: 18,04,595.75), 7,279 short of the policy
    income 8,00,000: premium 12.5% of income, above the 10% judgement threshold
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
_mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mf)


def run(name: str) -> dict:
    path, request = _mf.ulip_requests()[name]
    status, body = dispatch("POST", path, request)
    assert status == 200, body
    return body


def test_the_illustration_reads_back_as_fifteen_years():
    body = run("ulip_parse")
    ill = body["illustration"]
    assert (ill["policy_term"], ill["premium_term"], ill["age"]) == (15, 10, 35)
    assert ill["sum_assured"] == 1000000 and ill["annual_premium"] == 100000
    # A synthetic illustration has no UIN, and the parser says so rather than inventing one.
    assert body["unread"] == ["uin: not found in the text"] and body["warnings"] == []
    assert ill["source"]["kind"] == "parsed" and ill["source"]["synthetic"] is True


def test_the_figures_the_script_reads_aloud():
    body = run("ulip_analyse")
    four, eight = {s["label"]: s for s in body["scenarios"]}.values()
    assert body["premiums_total"] == 1000000
    assert eight["maturity_value"] == 1811875 and eight["irr_pct"] == 5.70
    assert eight["printed_net_yield_pct"] == 5.82
    assert four["maturity_value"] == 1203349 and four["irr_pct"] == 1.77
    assert body["synthetic"] is True


def test_break_even_and_the_alternative():
    eight = run("ulip_analyse")["scenarios"][1]["alternatives"][0]
    assert eight["break_even_term_premium"] == 9729
    alt = run("ulip_analyse_term")["scenarios"][1]["alternatives"][0]
    assert alt["final_value"] == 1804596 and alt["difference"] == -7279
    assert alt["final_value"] == pytest.approx(1804595.7455, abs=1)     # Excel


def test_the_two_flags_the_script_points_at():
    f = {x["id"]: x for x in run("ulip_analyse")["flags"]}
    assert f["premium_vs_income"]["status"] == "raised"
    assert "12.5%" in f["premium_vs_income"]["detail"]
    assert f["guaranteed_wording"]["status"] == "raised"
    assert f["guaranteed_wording"]["w5"]["ratio"] == 2.48
    assert f["cover_multiple"]["status"] == "not_checked"


def test_the_disclaimer_is_in_every_answer():
    for name in ("ulip_analyse", "ulip_analyse_term", "ulip_analyse_endowment"):
        assert run(name)["disclaimer"] == (
            "This compares cash flows under stated assumptions. It is not financial advice.")
