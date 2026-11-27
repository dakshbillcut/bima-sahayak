"""A4's audit with a road-ambulance line (L8(b), IRDAI List I item 67).

The bill of ``test_claim_audit`` plus "Ambulance charges" of 3,000, so 1,45,500.
Every amount below is worked by hand. All bills and letters are synthetic.

No ambulance benefit stated:
    gloves -500; ambulance -3,000; room excess -12,000;
    proportionate (60,000 + 30,000) x 0.375 = -33,750; co-pay 10% -9,625
    policy should pay 86,625 (the same as without the ambulance line).

Ambulance benefit 2,000 per hospitalisation:
    gloves -500; ambulance above the cap -1,000; room excess -12,000;
    proportionate (60,000 + 30,000 + 2,000) x 0.375 = -34,500
    (pharmacy, consumables and implants exempt; ambulance is not)
    balance 97,500; co-pay 9,750; policy should pay 87,750.
"""
from __future__ import annotations

from decimal import Decimal

from bima.claims.audit import audit
from bima.claims.settlement import parse_settlement_text
from bima.personal.policy import PersonalPolicy

from .test_claim_audit import CORRECT, LINES, bill, policy
from .test_engine_ambulance import with_ambulance

AMB_LINES = (*LINES, {"description": "Ambulance charges", "head": "ambulance", "amount": 3000})


def amb_policy(cap: str | None) -> PersonalPolicy:
    base = policy()
    return base.model_copy(update={"spec": with_ambulance(base.spec, cap)})


def amb_bill():
    return bill(lines=AMB_LINES)


def test_no_benefit_takes_the_whole_ambulance_line():
    result = audit(amb_policy(None), amb_bill())
    assert result["policy_should_pay"] == 86625.0
    rows = {r["description"]: r for r in result["bill"]["lines"]}
    assert rows["Ambulance charges"]["deducted"] == 3000.0
    assert rows["Ambulance charges"]["payable_before_claim_level"] == 0.0
    assert result["gate"]["flagged"] is False


def test_a_stated_benefit_leaves_the_capped_amount_on_the_line():
    """Ambulance row: 1,000 above the cap, and its share of the proportionate
    deduction on the 2,000 allowed, 2,000 x 0.375 = 750."""
    result = audit(amb_policy("2000"), amb_bill())
    assert result["policy_should_pay"] == 87750.0
    rows = {r["description"]: r for r in result["bill"]["lines"]}
    assert rows["Ambulance charges"]["deducted"] == 1750.0
    assert rows["Surgeon fee"]["deducted"] == 22500.0
    assert rows["OT charges"]["deducted"] == 11250.0
    total = (sum(Decimal(str(r["payable_before_claim_level"])) for r in result["bill"]["lines"])
             - sum(Decimal(str(s["amount"])) for s in result["claim_level"]))
    assert total == Decimal("87750")


LETTER = CORRECT.replace(
    "1. Gloves (non payable item)                         500",
    "1. Gloves (non payable item)                         500\n"
    "1a. Ambulance charges (non payable item)           3,000")


def test_an_insurer_cutting_the_whole_ambulance_line_is_consistent_without_a_benefit():
    result = audit(amb_policy(None), amb_bill(), parse_settlement_text(LETTER))
    item = next(i for i in result["comparison"]["items"]
                if i["bill_line"] == "Ambulance charges")
    assert item["verdict"] == "consistent"
    assert "item 67" in item["why"]


def test_an_insurer_cutting_the_whole_line_despite_a_benefit_is_not_supported_above_the_cap():
    result = audit(amb_policy("2000"), amb_bill(), parse_settlement_text(LETTER))
    item = next(i for i in result["comparison"]["items"]
                if i["bill_line"] == "Ambulance charges")
    assert item["verdict"] == "not_supported"
    assert item["supported_amount"] == 1000.0 and item["unsupported_amount"] == 2000.0
    assert item["clause_id"] == "4.7"
