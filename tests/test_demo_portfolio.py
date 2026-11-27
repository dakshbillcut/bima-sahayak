"""The figures DEMO_SCRIPT.md reads aloud for "A6 · My policies".

The household is synthetic (``prototype/portfolio_demo.json``): Rohan 47 and
Anita 40 (incomes Rs 18,00,000 and Rs 9,00,000), Kabir 11, Suresh 68 (a
dependant). H1 is Star Health Assure (a real parsed wording) on an invented
schedule: Rs 5,00,000 floater, cover since 15 Mar 2025. H2 is an employer
group cover typed in: Rs 3,00,000, room 1% of the sum insured a day,
proportionate deduction. L1 a term plan on Rohan (Rs 1 crore, invented
schedule), L2 an endowment on Anita (Rs 5,00,000, typed). Room Rs 8,000 a day,
price level not given (1x shown, 2x and 3x as sensitivity), multiple 8 (the
example user's own number).

Hand check of one figure: Rohan's hernia at 1x is room 8,000 x 3 = 24,000
plus the package 18,974 = 42,974. H1's room limit is 1% of 5,00,000 = 5,000 a
day, so the excess is (8,000 - 5,000) x 3 = 9,000 and H1 pays 33,974. Rohan
pays at most 9,000 (claim under H1 alone) and at least 0 (H2 pays more than
the 9,000 balance on its own), hence "0 to 9,000".
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_fixtures",
                                               ROOT / "scripts" / "make_fixtures.py")
_mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mf)


def body() -> dict:
    path, request = _mf.portfolio_requests()["portfolio_check"]
    status, out = dispatch("POST", path, request)
    assert status == 200, out
    return out


def test_household_totals_and_sensitivity():
    b = body()
    t = b["underinsurance"]["totals"]
    assert (t["basket_bill"], t["basket_you_pay_low"], t["basket_you_pay_high"]) == (
        430645, 187373, 226373)
    assert [(s["price_level"], s["basket_you_pay_low"], s["basket_you_pay_high"])
            for s in b["sensitivity"]] == [(1, 187373, 226373), (2, 310745, 349745),
                                           (3, 434120, 473120)]


def test_rohans_hernia_is_the_hand_checked_range():
    c = next(x for x in body()["underinsurance"]["claims"]
             if x["member_index"] == 0 and x["key"] == "hernia")
    assert c["bill"] == 42974
    alone = {p["id"]: p["pays"] for p in c["policies"]}
    assert alone["H1"] == 33974
    assert (c["you_pay_low"], c["you_pay_high"]) == (0, 9000)


def test_members_gaps_and_waiting_period():
    b = body()
    m = {x["member_index"]: x for x in b["underinsurance"]["members"]}
    assert (m[0]["basket_you_pay_low"], m[0]["basket_you_pay_high"]) == (0, 21000)
    assert m[3]["basket_you_pay_low"] == m[3]["basket_you_pay_high"] == 187373
    assert [(g["kind"], g["member_index"]) for g in b["gaps"]] == [
        ("no_health_cover", 3), ("waiting_period", 0), ("waiting_period", 1)]
    spec = next(w for w in b["underinsurance"]["waiting_periods"]
                if w.get("kind") == "specific_disease")
    assert spec["ends"] == "2027-03-15" and spec["clause_id"] == "Excl02"


def test_renewals_premiums_and_life_cover():
    b = body()
    soon = [(r["policy"], r["days_left"]) for r in b["renewals"] if r.get("within_window")]
    assert soon == [("L1", 17), ("H2", 22)]
    assert b["premiums"]["per_year_known"] == 82310
    assert b["premiums"]["not_stated"] == ["H2"]
    life = {x["member_index"]: x for x in b["life_cover"]["members"]}
    assert (life[0]["cover_years_of_income"], life[0]["shortfall"]) == (5.56, 4400000)
    assert (life[1]["cover_years_of_income"], life[1]["shortfall"]) == (0.56, 6700000)
    assert len(b["overlaps"]) == 3
    assert "not a recommendation by a licensed adviser" in b["notice"]
