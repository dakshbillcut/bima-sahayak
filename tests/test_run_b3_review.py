"""The review runner's estimate, stop rule and key check (reports/review/RP_design_amendment.md)."""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_b3_review", ROOT / "scripts" / "run_b3_review.py")
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)


def test_estimate_scales_opus_output_by_the_fable_ratio_at_the_batch_price():
    # 1M input at $8/M and 1M output x 1.5 at $40/M, half price: 4 + 30.
    lo, hi = rr.estimate_arm(1_000_000, 1_000_000, ratios=(1.0, 1.5), prices=(8.0, 40.0))
    assert lo == pytest.approx(4 + 20)
    assert hi == pytest.approx(4 + 30)


def test_the_amendment_estimate_is_what_the_code_gives():
    """The numbers written in the design amendment before the first call."""
    lo, hi = rr.arm_estimate("llm_cot")
    assert (round(lo, 2), round(hi, 2)) == (11.68, 13.54)
    lo, hi = rr.arm_estimate("llm_structured")
    assert (round(lo, 2), round(hi, 2)) == (9.97, 11.49)


def test_stop_rule_uses_the_upper_estimate_and_the_20_dollar_stop():
    assert rr.may_start(spent=Decimal("0"), upper=13.54)
    assert not rr.may_start(spent=Decimal("11.70"), upper=11.49)
    assert rr.may_start(spent=Decimal("8.00"), upper=11.99)
    assert not rr.may_start(spent=Decimal("8.00"), upper=12.01)


def test_frozen_key_check_reports_cases_whose_key_it_cannot_reproduce():
    cases = rr.load_test()
    assert len(cases) == 300
    assert all(c["_truth"] == Decimal(c["payable"]) for c in cases)
    bad = dict(cases[0], payable=str(Decimal(cases[0]["payable"]) + 5))
    assert rr.unreproduced([bad]) == [cases[0]["claim_id"]]
