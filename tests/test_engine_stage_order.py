"""The wording order is the default stage order for every policy (owner, 28 Nov 2026).

Owner decision (``OWNER_ANSWERS_28NOV.md`` section 5, item 1): "Every policy
uses the insurers' wording order (deductible and co-payment on the admissible
amount, then the sum-insured cap)." The old order (cap, then deductible, then
co-pay) stays reachable as ``order="cap_first"`` or ``stage_order("cap_first")``
so that the version-1 and version-2 keys reproduce exactly.

Examiner's case (review D1): sum insured Rs 10,00,000, deductible Rs 5,00,000,
admissible bill Rs 12,00,000.

    wording order:   min(12 - 5, 10)  = Rs 7,00,000   (default)
    cap_first:       min(12, 10) - 5  = Rs 5,00,000
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.engine.claims import (
    CAP_FIRST,
    STAGE_ORDERS,
    WORDING,
    adjudicate,
    current_stage_order,
    stage_order,
)
from bima.eval.gate import gate
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import CoPay

from .test_claims_engine import line, make_claim, make_spec

L = Decimal("100000")


def bill(amount: Decimal, **kw):
    return make_claim([line("Surgery package", ChargeHead.PROCEDURE, str(amount))], **kw)


def examiner_spec(**kw):
    return make_spec(sum_insured=10 * L, deductible=5 * L, proportionate=None, **kw)


def test_the_orders_are_named_and_wording_is_the_default():
    assert STAGE_ORDERS == (WORDING, CAP_FIRST) == ("wording", "cap_first")
    assert current_stage_order() == WORDING


def test_examiner_case_pays_7_lakh_on_an_ordinary_policy_by_default():
    r = adjudicate(examiner_spec(), bill(12 * L))
    assert r.payable_amount == Decimal("700000.00")
    assert [s.rule_id for s in r.steps] == ["deductible"]


def test_cap_first_reproduces_the_old_order_by_parameter_and_by_context():
    assert adjudicate(examiner_spec(), bill(12 * L), order=CAP_FIRST).payable_amount \
        == Decimal("500000.00")
    with stage_order(CAP_FIRST):
        assert current_stage_order() == CAP_FIRST
        r = adjudicate(examiner_spec(), bill(12 * L))
    assert r.payable_amount == Decimal("500000.00")
    order = [s.rule_id for s in r.steps]
    assert order.index("sum_insured_cap") < order.index("deductible")
    assert current_stage_order() == WORDING


def test_an_explicit_parameter_beats_the_context():
    with stage_order(CAP_FIRST):
        r = adjudicate(examiner_spec(), bill(12 * L), order=WORDING)
    assert r.payable_amount == Decimal("700000.00")


def test_an_unknown_order_is_rejected():
    with pytest.raises(ValueError):
        adjudicate(examiner_spec(), bill(12 * L), order="cap_last")
    with pytest.raises(ValueError):
        with stage_order("tpa"):
            pass


def test_wording_order_takes_co_pay_before_the_cap():
    """No deductible, 20% co-pay, bill 6 lakh, cover 5 lakh: 6 x 0.8 = 4.8,
    inside the cap (cap_first: 5 x 0.8 = 4)."""
    spec = make_spec(sum_insured=5 * L, co_pay=CoPay(percent=Decimal("20")), proportionate=None)
    assert adjudicate(spec, bill(6 * L)).payable_amount == Decimal("480000.00")
    assert adjudicate(spec, bill(6 * L), order=CAP_FIRST).payable_amount == Decimal("400000.00")


def test_deductible_then_co_pay_then_cap_when_all_bind():
    """20 - 5 = 15; 10% co-pay leaves 13.5; capped at 10."""
    spec = examiner_spec(co_pay=CoPay(percent=Decimal("10")))
    r = adjudicate(spec, bill(20 * L))
    assert r.payable_amount == Decimal("1000000.00")
    order = [s.rule_id for s in r.steps]
    assert order.index("deductible") < order.index("co_pay") < order.index("sum_insured_cap")


def test_the_orders_agree_when_the_cap_does_not_bind():
    spec = make_spec(sum_insured=5 * L, deductible=Decimal("10000"),
                     co_pay=CoPay(percent=Decimal("10")), proportionate=None)
    a = adjudicate(spec, bill(Decimal("100000")))
    b = adjudicate(spec, bill(Decimal("100000")), order=CAP_FIRST)
    assert a.payable_amount == b.payable_amount == Decimal("81000.00")
    assert not [w for w in a.warnings if "order" in w]


def test_wording_order_states_the_cap_first_figure_when_the_cap_binds():
    r = adjudicate(examiner_spec(), bill(12 * L))
    warn = [w for w in r.warnings if "order" in w and "500,000" in w]
    assert warn, r.warnings


def test_cap_first_still_states_the_wording_figure():
    r = adjudicate(examiner_spec(), bill(12 * L), order=CAP_FIRST)
    assert [w for w in r.warnings if "order" in w and "700,000" in w], r.warnings


def test_the_wording_order_never_pays_less_than_cap_first():
    """min(A - d, S) >= min(A, S) - d, and the same with a co-pay factor."""
    for si in (3 * L, 5 * L, 10 * L):
        for ded in (Decimal(0), Decimal("25000"), 2 * L):
            for cp in (None, CoPay(percent=Decimal("10")), CoPay(percent=Decimal("30"))):
                for amount in (Decimal("90000"), 4 * L, 12 * L):
                    spec = make_spec(sum_insured=si, deductible=ded or None, co_pay=cp,
                                     proportionate=None)
                    w = adjudicate(spec, bill(amount)).payable_amount
                    c = adjudicate(spec, bill(amount), order=CAP_FIRST).payable_amount
                    assert w >= c, (si, ded, cp, amount)


@pytest.mark.parametrize("order", STAGE_ORDERS)
@pytest.mark.parametrize("version", (1, 2))
def test_the_gate_never_flags_the_engines_answer_in_either_order(order, version):
    """The gate's interval follows the same stage order as the engine."""
    for si in (3 * L, 10 * L):
        for ded in (None, Decimal("25000"), 2 * L):
            for cp in (None, CoPay(percent=Decimal("20"))):
                for amount in (4 * L, 12 * L):
                    spec = make_spec(sum_insured=si, deductible=ded, co_pay=cp,
                                     proportionate=None)
                    claim = bill(amount)
                    with stage_order(order):
                        p = adjudicate(spec, claim).payable_amount
                        res = gate(spec, claim, p, version=version)
                    assert not res.flagged, (order, version, si, ded, cp, amount, res.violations)


def test_the_gate_flags_the_cap_first_answer_under_the_wording_order_v2():
    """Gate v2 pins the payout, so the old-order figure is out of its interval."""
    spec, claim = examiner_spec(), bill(12 * L)
    assert gate(spec, claim, Decimal("500000"), version=2).flagged
    with stage_order(CAP_FIRST):
        assert not gate(spec, claim, Decimal("500000"), version=2).flagged


def test_the_settlement_prompt_follows_the_order():
    from bima.models.deduction_a1 import SYSTEM, SYSTEM_WORDING_ORDER, system_for
    assert system_for() == SYSTEM_WORDING_ORDER
    assert system_for(CAP_FIRST) == SYSTEM
    with stage_order(CAP_FIRST):
        assert system_for() == SYSTEM
    # the deductible and co-pay come before the cap in the new prompt
    text = SYSTEM_WORDING_ORDER
    assert text.index("deductible") < text.index("co-pay") < text.index("balance sum insured")
    # the prompt every stored B3 and A1 run saw is unchanged
    assert "5. cap at the balance sum insured\n  6. subtract the deductible" in SYSTEM
