"""Differential billing and the proportionate deduction (review finding D3).

Wordings in the corpus that carry IRDAI's June 2020 norm say, for example
(Oriental ART & Surrogacy Policy, doc 8bb4bb302e23536c, p. 16, clause 5.13):
"Proportionate deduction shall not be applied in respect of the hospitals
which do not follow differential billing or for those expenses in respect of
which differential billing is not adopted based on the room category."

The engine now takes the hospital's billing practice as a claim input:
``hospital_differential_billing`` True / False / None (unknown, the default)
and ``heads_not_differentially_billed``. Unknown keeps the deduction (the
lower, cautious estimate, and the old behaviour, so no key moves) and states
the rupees at stake. The gate's lower deduction bound already leaves the
proportionate deduction out, so the gate's interval covers both cases.

Demo claim (prototype/scenarios.json, "room_upgrade"): billed 261,000;
non-payable 4,500; room excess 20,000; proportionate 71,750 on 143,500 of
associated charges at ratio 0.5; co-pay 10%.
    differential billing yes / unknown: 261,000 - 4,500 - 20,000 - 71,750
        = 164,750, less 10% = 148,275
    differential billing no: 261,000 - 4,500 - 20,000 = 236,500, less 10%
        = 212,850
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from bima.api.adjudication import run
from bima.engine.claims import adjudicate
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import Limit, LimitBasis

from .test_claims_engine import line, make_claim, make_spec

ROOT = Path(__file__).resolve().parents[1]


def _room_upgrade(differential: str | None = None) -> dict:
    scenarios = json.loads((ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))
    s = next(x for x in scenarios if x["id"] == "room_upgrade")
    payload = {"policy": dict(s["policy"]), "claim": dict(s["claim"])}
    if differential is not None:
        payload["claim"]["differential_billing"] = differential
    return payload


@pytest.mark.parametrize("value, payable, prop", [
    (None, 148275.0, 71750.0),
    ("unknown", 148275.0, 71750.0),
    ("yes", 148275.0, 71750.0),
    ("no", 212850.0, None),
])
def test_demo_claim_under_each_billing_answer(value, payable, prop):
    out = run(_room_upgrade(value))
    assert out["payable"] == payable
    cut = next((s["amount"] for s in out["steps"] if s["rule"] == "room_rent_proportionate"), None)
    assert cut == prop
    # The room-rent excess itself is charged whatever the billing practice.
    assert next(s["amount"] for s in out["steps"] if s["rule"] == "room_rent_cap") == 20000.0


def test_demo_unknown_states_the_amount_at_stake():
    out = run(_room_upgrade("unknown"))
    assert [w for w in out["warnings"] if "differential billing" in w and "71,750" in w]


def test_demo_yes_has_no_differential_billing_warning():
    out = run(_room_upgrade("yes"))
    assert not [w for w in out["warnings"] if "differential billing" in w]


def test_a_bad_billing_answer_is_rejected():
    from bima.api.adjudication import BadRequest
    with pytest.raises(BadRequest):
        run(_room_upgrade("sometimes"))


def _spec():
    return make_spec(room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
                     proportionate=True, exempt_heads=["pharmacy"])


def _claim(**kw):
    return make_claim([
        line("Room", ChargeHead.ROOM, "40000"),
        line("Surgeon", ChargeHead.DOCTOR, "60000"),
        line("MRI", ChargeHead.INVESTIGATION, "10000"),
        line("Drugs", ChargeHead.PHARMACY, "20000"),
    ], room_rate_charged=Decimal("10000"), room_days=4, **kw)


def test_no_differential_billing_skips_the_proportionate_step_only():
    r = adjudicate(_spec(), _claim(hospital_differential_billing=False))
    rules = [s.rule_id for s in r.steps]
    assert "room_rent_cap" in rules and "room_rent_proportionate" not in rules
    assert r.payable_amount == Decimal("110000.00")  # 130,000 - 20,000 room excess
    assert [w for w in r.warnings if "differential billing" in w]


def test_unknown_billing_keeps_the_old_answer():
    old = adjudicate(_spec(), _claim())
    assert old.payable_amount == Decimal("75000.00")  # 110,000 - 0.5 x 70,000
    assert [w for w in old.warnings if "differential billing" in w and "35,000" in w]


def test_heads_billed_flat_are_left_out_of_the_scaling():
    """The norm's second limb: expenses for which differential billing is not
    adopted. Investigations billed at one rate in every room: only the
    surgeon's 60,000 is scaled, so 30,000 is cut, not 35,000."""
    r = adjudicate(_spec(), _claim(hospital_differential_billing=True,
                                   heads_not_differentially_billed=[ChargeHead.INVESTIGATION]))
    cut = next(s.amount for s in r.steps if s.rule_id == "room_rent_proportionate")
    assert cut == Decimal("30000.00")
    assert r.payable_amount == Decimal("80000.00")
