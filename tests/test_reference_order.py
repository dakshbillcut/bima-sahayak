"""The independent reference calculators follow the stage order they are set to.

A4 (``scripts/eval_a4_claims.py``, ``settle``) and A6 (``scripts/eval_a6_portfolio.py``,
``typed_pays``) check the product with their own arithmetic. Since the owner's
decision of 28 Nov 2026 the default is the wording order (deductible, co-pay,
then the sum-insured cap); ``cap_first`` reproduces the earlier files.

Hand case: admissible 6,00,000, sum insured 5,00,000, deductible 25,000, co-pay 10%.
    wording:   (6,00,000 - 25,000) x 0.9 = 5,17,500 -> capped at 5,00,000
    cap first: (5,00,000 - 25,000) x 0.9 = 4,27,500
"""
from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


a4 = _mod("eval_a4_claims")
a6 = _mod("eval_a6_portfolio")
D = Decimal


def _sj():
    none = {"value": None}
    return {"waiting_periods": {"value": []}, "exclusions": {"value": []},
            "room_rent": {"normal_room": none, "proportionate_deduction_applies": none,
                          "proportionate_deduction_excluded_heads": none},
            "sub_limits": {"value": []}, "deductible": none, "co_pay": none}


def _t(bill):
    return {"diagnosis": "fracture", "inception": date(2020, 1, 1), "admission": date(2024, 6, 1),
            "accident": False, "ped": False, "age": 40, "si": D("500000"), "room_rate": D("4000"),
            "room_days": 3, "paid": D(0), "deductible": D("25000"), "copay": D("10"),
            "lines": [("Surgery", "procedure", D(bill), False)]}


@pytest.mark.parametrize("order,want", [("wording", "500000.00"), ("cap_first", "427500.00")])
def test_a4_reference_follows_the_order(order, want):
    assert a4.settle(_sj(), _t("600000"), order=order)["pays"] == D(want)


def test_a4_default_is_the_wording_order_and_unknown_orders_fail():
    assert a4.ORDER == "wording"
    assert a4.settle(_sj(), _t("600000"))["pays"] == D("500000.00")
    with pytest.raises(ValueError):
        a4.settle(_sj(), _t("600000"), order="tpa")


@pytest.mark.parametrize("order,want", [("wording", "500000.00"), ("cap_first", "427500.00")])
def test_a6_typed_policy_follows_the_order(order, want, monkeypatch):
    monkeypatch.setattr(a6, "ORDER", order)
    p = {"policy": {"typed": {"sum_insured": 500000, "deductible": 25000, "co_pay_pct": 10}}}
    c = {"bill": D("600000"), "room": D("4000"), "days": 3, "lines": [("procedure", D("600000"))]}
    assert a6.typed_pays(p, c) == D(want)
