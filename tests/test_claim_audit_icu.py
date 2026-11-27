"""A4's audit on a bill with ICU charges (LIMITATIONS, claims list, item 6).

Until 27 Nov the bill path never set ``icu_days``, so ICU charges were paid
as billed. Now the ICU days and rate are read from the ICU lines (quantity x
rate, as printed), or given by the user, and an **ICU-only** stay goes through
the engine's existing ICU branch: the policy's ICU limit replaces the room
limit (``tests/test_engine_icu.py``). A stay with both ward and ICU days is
left as it was: no primary-source rule says how the two ratios combine
(``docs/REGULATORY_FINDINGS.md`` section 6), so the ICU part is not checked
and a note says so.

Policy: sum insured 5,00,000; room 1% (5,000 a day); ICU 2% (10,000 a day);
proportionate deduction, pharmacy, consumables and implants exempt; 10%
co-pay. Every amount is worked by hand. All bills are synthetic.

ICU-only, 3 days at 15,000:
    ICU charges 3 x 15,000             45,000
    Intensivist fees                   60,000
    Pharmacy                           30,000
    bill                             1,35,000
    ICU excess (15,000 - 10,000) x 3  -15,000      1,20,000
    proportionate 60,000 x (1 - 0.666667) = -19,999.98   1,00,000.02
                 (intensivist only; pharmacy exempt; ICU capped already)
    co-pay 10% of 1,00,000.02         -10,000.00     90,000.02
Before this change: 1,35,000 less 10% co-pay = 1,21,500.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from bima.api.router import dispatch
from bima.claims.audit import Bill, audit
from bima.schemas.policy_spec import Limit, LimitBasis

from .test_claim_audit import LINES, policy

PCT = LimitBasis.PCT_SUM_INSURED
ICU2 = Limit(basis=PCT, percent=Decimal("2"), per="day")

ICU_ONLY = (
    {"description": "ICU charges", "head": "icu", "amount": 45000, "qty": 3, "rate": 15000},
    {"description": "Intensivist fees", "head": "doctor", "amount": 60000},
    {"description": "Pharmacy", "head": "pharmacy", "amount": 30000},
)


def icu_bill(lines=ICU_ONLY, **kw) -> Bill:
    defaults = dict(lines=lines, admission_date=date(2026, 8, 11),
                    discharge_date=date(2026, 8, 14), diagnosis="Dengue fever")
    defaults.update(kw)
    return Bill(**defaults)


def test_icu_days_and_rate_are_read_from_the_icu_line():
    result = audit(policy(icu_limit=ICU2), icu_bill())
    b = result["bill"]
    assert b["stay"] == "icu"
    assert b["icu_days"] == 3
    assert b["icu_rate_per_day"] == 15000.0
    assert b["eligible_icu_per_day"] == 10000.0


def test_an_icu_only_stay_is_checked_against_the_icu_limit():
    result = audit(policy(icu_limit=ICU2), icu_bill())
    steps = {s["rule"]: s["amount"] for s in result["claim_level"]}
    rows = {r["description"]: r for r in result["bill"]["lines"]}
    assert rows["ICU charges"]["deducted"] == 15000.0
    assert rows["Intensivist fees"]["deducted"] == 19999.98
    assert rows["Pharmacy"]["deducted"] == 0.0
    assert steps == {"co_pay": 10000.0}
    assert result["policy_should_pay"] == 90000.02
    assert result["gate"]["flagged"] is False
    # the room-rent clause cited is the policy's ICU clause
    reason = rows["ICU charges"]["reasons"][0]
    assert reason["clause_id"] == "4.2"


def test_within_the_icu_limit_nothing_but_the_co_pay_is_taken():
    lines = ({**ICU_ONLY[0], "amount": 27000, "rate": 9000},) + ICU_ONLY[1:]
    result = audit(policy(icu_limit=ICU2), icu_bill(lines))
    assert result["policy_should_pay"] == 105300.0     # 1,17,000 less 10%
    assert any("within" in n and "ICU limit" in n for n in result["notes"])


def test_no_icu_limit_in_the_policy_pays_icu_as_billed_and_says_why():
    """The ward limit is not applied to ICU days: 1,35,000 less 10% co-pay."""
    result = audit(policy(), icu_bill())
    assert result["policy_should_pay"] == 121500.0
    assert any("no ICU limit" in n for n in result["notes"])


def test_icu_lines_without_quantity_ask_for_the_rate_and_days():
    lines = ({"description": "ICU charges", "head": "icu", "amount": 45000},) + ICU_ONLY[1:]
    result = audit(policy(icu_limit=ICU2), icu_bill(lines))
    assert result["policy_should_pay"] == 121500.0
    assert any("ICU rate per day" in n for n in result["notes"])
    told = audit(policy(icu_limit=ICU2),
                 icu_bill(lines, icu_rate_per_day=Decimal("15000"), icu_days=3))
    assert told["policy_should_pay"] == 90000.02


def test_icu_days_given_without_a_rate_are_not_turned_into_a_rate():
    """Dividing the ICU total by the days would treat every ICU line as bed
    charge; nothing is checked and the note asks for the rate."""
    lines = ({"description": "ICU charges", "head": "icu", "amount": 45000},) + ICU_ONLY[1:]
    result = audit(policy(icu_limit=ICU2), icu_bill(lines, icu_days=3))
    assert result["policy_should_pay"] == 121500.0
    assert result["bill"]["icu_rate_per_day"] is None


def test_icu_lines_at_two_rates_use_the_highest_and_say_so():
    """2 days at 15,000 and 1 at 20,000: one rate per claim, so the highest is
    used for all 3 ICU days, which can only over-state the excess:
    (20,000 - 10,000) x 3 = 30,000."""
    lines = ({"description": "ICU charges", "head": "icu", "amount": 30000, "qty": 2, "rate": 15000},
             {"description": "ICU charges (ventilator)", "head": "icu", "amount": 20000,
              "qty": 1, "rate": 20000}) + ICU_ONLY[1:]
    result = audit(policy(icu_limit=ICU2), icu_bill(lines))
    assert result["bill"]["icu_rate_per_day"] == 20000.0
    assert result["bill"]["icu_days"] == 3
    icu_cut = sum(r["deducted"] for r in result["bill"]["lines"] if r["head"] == "icu")
    assert icu_cut == 30000.0
    assert any("different rates" in n for n in result["notes"])


def test_a_mixed_ward_and_icu_stay_is_not_combined__known_limitation():
    """Ward 4 days at 8,000 and ICU 2 days at 15,000. The ward days are
    checked as before (excess 12,000; proportionate 90,000 x 0.375 = 33,750;
    gloves 500; co-pay 10%): 1,72,500 -> 1,13,625. The ICU's 15,000 a day is
    above the 10,000 ICU limit but is not cut: no primary-source rule for
    combining a ward ratio and an ICU ratio was found, so none is invented."""
    lines = LINES + ({"description": "ICU charges", "head": "icu", "amount": 30000,
                      "qty": 2, "rate": 15000},)
    result = audit(policy(icu_limit=ICU2),
                   icu_bill(lines, discharge_date=date(2026, 8, 17)))
    assert result["bill"]["stay"] == "mixed"
    assert result["bill"]["icu_days"] == 2
    assert result["policy_should_pay"] == 113625.0
    icu = next(r for r in result["bill"]["lines"] if r["description"] == "ICU charges")
    assert icu["deducted"] == 0.0
    note = next(n for n in result["notes"] if "ward and ICU" in n)
    assert "not checked" in note and "10,000" in note


def test_an_icu_only_proportionate_cut_states_the_2020_norm():
    """The engine scales associated charges by the ICU ratio, as the 2020
    standard product's clause does ("Room Rent/ICU/ICCU"). The June 2020 norm,
    now listed as superseded, did not permit a proportionate deduction for ICU
    charges; the note states the amount at stake, the engine is unchanged."""
    result = audit(policy(icu_limit=ICU2), icu_bill())
    note = next(n for n in result["notes"] if "151/06/2020" in n)
    assert "19,999.98" in note


def test_the_api_takes_icu_rate_and_days_from_the_confirmed_bill():
    from .test_api_claim import POLICY
    bill = {"lines": [{"description": "ICU charges", "head": "icu", "amount": 45000},
                      {"description": "Intensivist fees", "head": "doctor", "amount": 60000}],
            "confirmed": True, "admission_date": "2026-08-11",
            "discharge_date": "2026-08-14", "diagnosis": "Dengue fever",
            "member_age": 45, "icu_rate_per_day": 15000, "icu_days": 3}
    status, body = dispatch("POST", "/api/claim/audit", {**POLICY, "bill": bill})
    assert status == 200, body
    assert body["bill"]["icu_days"] == 3 and body["bill"]["icu_rate_per_day"] == 15000.0
    assert body["bill"]["stay"] == "icu"
    status, body = dispatch("POST", "/api/claim/audit",
                            {**POLICY, "bill": {**bill, "icu_days": "three"}})
    assert status == 400 and "icu_days" in body["error"]
