"""scripts/gate_error_types.py: the B4 review's error-type mutations."""
from __future__ import annotations

import importlib.util
import random
import warnings
from decimal import Decimal
from pathlib import Path

from bima.engine.claims import adjudicate, check_admissibility
from bima.schemas.build import sourced
from bima.schemas.policy_spec import Money
from bima.synth.bills import generate_corpus
from bima.synth.cases import generate_cases

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, folder: str = "scripts"):
    spec = importlib.util.spec_from_file_location(name, ROOT / folder / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


get = _load("gate_error_types")
demo = _load("demo_synthetic_bills")
warnings.filterwarnings("ignore")


def _one_claim(deductible: int):
    bill = generate_corpus(1, seed=3, version=1)[0]
    spec = demo.spec_for(bill.sum_insured, exempt=["pharmacy", "consumables", "implant"])
    spec = spec.model_copy(update={"deductible": sourced(Money(amount=Decimal(deductible)),
                                                         quote="deductible")})
    return spec, bill.claim


def test_canonical_order_reproduces_the_engine_on_varied_policies():
    cases = generate_cases(60, seed=99)
    checked = 0
    for c in cases:
        if check_admissibility(c.spec, c.claim):
            continue
        bal = get.balance_after_stage4(c.spec, c.claim)
        assert get.late_stages(c.spec, c.claim, bal, get.CANONICAL) == c.payable
        checked += 1
    assert checked > 30


def test_deductible_twice_by_hand():
    spec, claim = _one_claim(10_000)
    truth = adjudicate(spec, claim).payable_amount
    bal = get.balance_after_stage4(spec, claim)          # no sub-limit, SI not binding here
    # 10% co-pay on the balance less twice the deductible
    expected = ((bal - Decimal(20_000)) * Decimal("0.9")).quantize(Decimal("0.01"))
    assert get.wrong_payout("T13", spec, claim, truth, True, random.Random(0)) == expected
    assert get.wrong_payout("T12", spec, claim, truth, True, random.Random(0)) == (
        bal * Decimal("0.9")).quantize(Decimal("0.01"))


def test_copay_before_deductible_differs_by_the_copay_on_the_deductible():
    spec, claim = _one_claim(10_000)
    truth = adjudicate(spec, claim).payable_amount
    wrong = get.wrong_payout("T16", spec, claim, truth, True, random.Random(0))
    # (b - d)(0.9) versus 0.9b - d: the wrong order pays 10% of d = Rs 1,000 less
    assert truth - wrong == Decimal("1000.00")


def test_not_applicable_types_return_none():
    spec, claim = _one_claim(10_000)
    truth = adjudicate(spec, claim).payable_amount
    rng = random.Random(0)
    assert get.wrong_payout("T03", spec, claim, truth, True, rng) is None   # admissible
    assert get.wrong_payout("T09", spec, claim, truth, True, rng) is None   # no sub-limits
    assert get.wrong_payout("T04", spec, claim, truth, True, rng) == Decimal(0)


def test_check_kind():
    assert get.check_kind(["claim is repudiated (x), so the payable must be 0"]) == "repudiation"
    assert get.check_kind(["payable 5 is below 9, the least the policy can pay even"]) == "lower_bound"
    assert get.check_kind(["payable 9 exceeds 5, the most the policy can pay once"]) == "upper_bound"
    assert get.check_kind(["payable is 0 on an admissible claim that still"]) == "zero_floor"


def test_rate_block_wilson():
    r = get.rate_block(caught=0, n=10)
    assert r["missed"] == 10 and r["miss_rate"] == 1.0 and r["miss_rate_wilson_95"][1] == 1.0


def test_interval_position_rows_bracket_the_engine_answer():
    pos = _load("gate_interval_position")
    rows, zero = pos.position_rows(claims=20, seed=11)
    assert rows and len(rows) + zero == 20
    for r in rows:
        assert r["p_lo"] <= r["payable"] <= r["p_hi"]
        assert r["payable"] - r["p_lo"] <= Decimal("1")      # the lower edge (B1)
    s = pos.summarise(rows, zero)
    assert s["caught"]["-1"]["all"]["caught"] == len(rows)


def test_comparison_mutants_and_fractions():
    cmp_ = _load("gate_v2_comparison")
    spec, claim = _one_claim(0)
    p = Decimal("1000.00")
    assert cmp_.MUTANTS["MR10_minus_1000"](p, spec, claim) == Decimal("0.00")
    assert cmp_.MUTANTS["MR1_overreacts_x1_5"](p, spec, claim) == Decimal("1500.000")
    assert cmp_.MUTANTS["MR6_rupee_threshold"](p, spec, claim) == Decimal("6000.00")
    f = cmp_._frac(0, 10)
    assert f["rate"] == 0.0 and f["wilson_95"][0] == 0.0
