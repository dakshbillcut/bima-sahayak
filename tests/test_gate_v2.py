"""The gate's zero-floor fix (v1) and gate v2 (design: reports/review/RB_gate_v2_design.md).

v1 stays the product gate; v2 is a separate mode with tighter bounds. Both
must be sound: neither may flag the engine's own answer.
"""
from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate, check_admissibility  # noqa: E402
from bima.eval.gate import deduction_interval, deduction_interval_v2, gate  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.policy_spec import Money  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402
from bima.synth.cases import generate_cases  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
EXEMPT = ["pharmacy", "consumables", "implant"]


def _october(n=40, seed=11):
    for bill in generate_corpus(n, seed=seed, version=1):
        spec = _demo.spec_for(bill.sum_insured, exempt=EXEMPT)
        yield spec, bill.claim, adjudicate(spec, bill.claim).payable_amount


def _with_deductible(spec, amount):
    return spec.model_copy(update={"deductible": sourced(Money(amount=Decimal(amount)),
                                                         quote="deductible")})


# --------------------------------------------------------------- zero floor
def test_zero_is_accepted_when_the_deductible_absorbs_the_balance():
    spec, claim, _ = next(_october(1, seed=3))
    spec = _with_deductible(spec, 10_000_000)          # far above any bill
    assert adjudicate(spec, claim).payable_amount == 0
    for version in (1, 2):
        res = gate(spec, claim, Decimal(0), version=version)
        assert not res.flagged, res.violations


def test_zero_is_still_flagged_when_the_deductible_cannot_absorb_the_balance():
    spec, claim, truth = next(_october(1, seed=3))
    spec = _with_deductible(spec, 1_000)
    assert adjudicate(spec, claim).payable_amount > 0
    for version in (1, 2):
        assert gate(spec, claim, Decimal(0), version=version).flagged


def test_v1_interval_is_unchanged_by_the_fix_on_the_october_corpus():
    # deduction_interval (v1) is not touched; the study numbers depend on it.
    spec, claim, truth = next(_october(1, seed=11))
    d_lo, d_hi = deduction_interval(spec, claim)
    assert claim.gross_amount - d_hi <= truth <= claim.gross_amount - d_lo


# ---------------------------------------------------------------- soundness
def test_v2_never_flags_the_engines_answer_on_varied_policies():
    for c in generate_cases(150, seed=4242):
        res = gate(c.spec, c.claim, c.payable, version=2)
        assert not res.flagged, (c.claim.claim_id, res.violations)


def test_v1_with_the_fix_accepts_the_engines_zero_payouts_on_varied_policies():
    for c in generate_cases(150, seed=4242):
        if c.payable == 0:
            res = gate(c.spec, c.claim, c.payable)
            assert not res.flagged, (c.claim.claim_id, res.violations)


def test_v2_interval_contains_the_engine_answer_and_is_inside_v1():
    for c in generate_cases(120, seed=77):
        if check_admissibility(c.spec, c.claim):
            continue
        lo1, hi1 = deduction_interval(c.spec, c.claim)
        lo2, hi2 = deduction_interval_v2(c.spec, c.claim)
        b = c.claim.gross_amount
        assert b - hi2 <= c.payable <= b - lo2
        assert lo2 >= lo1 - Decimal("0.01")          # v2 takes at least the certain cuts v1 does
        if b - hi1 <= c.payable:                     # where v1 is sound (see the ICU test below)
            assert hi2 <= hi1 + Decimal("0.01")      # v2 allows at most v1's worst case


def test_v1_counts_the_icu_excess_without_proportionate_deduction():
    """Known-answer test for the fixed v1 defect (LIMITATIONS P2b, 28 Nov 2026).

    v1 used to count room excess on the room head only, so on an ICU stay
    where proportionate deduction does not apply its lower end missed the ICU
    excess and flagged the engine's correct answer. Claim B3-77-00010: bill
    Rs 463,125, ICU charged above its cap for 3 days, excess Rs 45,000,
    deductible Rs 100,000, payable Rs 314,885.00.
    """
    c = next(c for c in generate_cases(120, seed=77) if c.claim.claim_id == "B3-77-00010")
    assert c.claim.icu_days > 0 and "room_rent_proportionate" not in c.stages
    assert c.payable == Decimal("314885.00")
    d_lo, d_hi = deduction_interval(c.spec, c.claim)
    b = c.claim.gross_amount
    # the ICU excess is certain, so it is in both bounds: the interval is pinned
    assert b - d_hi <= c.payable <= b - d_lo
    assert (b - d_lo) - (b - d_hi) <= Decimal("1.01")
    assert not gate(c.spec, c.claim, c.payable).flagged
    assert gate(c.spec, c.claim, c.payable + 45_000).flagged     # excess ignored
    assert not gate(c.spec, c.claim, c.payable, version=2).flagged


def test_v1_icu_excess_is_not_counted_twice_with_proportionate_deduction():
    for c in generate_cases(300, seed=77):
        if c.claim.icu_days > 0 and "room_rent_proportionate" in c.stages:
            d_lo, d_hi = deduction_interval(c.spec, c.claim)
            b = c.claim.gross_amount
            assert b - d_hi <= c.payable <= b - d_lo
            assert not gate(c.spec, c.claim, c.payable).flagged
            return
    raise AssertionError("no ICU stay with proportionate deduction found")


def test_v2_never_flags_on_the_october_corpus():
    for spec, claim, truth in _october(80, seed=404):
        assert not gate(spec, claim, truth, version=2).flagged


# -------------------------------------------------------------- tightness
def _first(pred, n=400, seed=99):
    for c in generate_cases(n, seed=seed):
        if not check_admissibility(c.spec, c.claim) and c.payable > 0 and pred(c):
            return c
    raise AssertionError("no case found")


def test_v2_catches_a_missed_sub_limit():
    c = _first(lambda c: "sub_limit" in c.stages)
    no_sub = c.spec.model_copy(update={"sub_limits": sourced([], quote="none")})
    wrong = adjudicate(no_sub, c.claim).payable_amount
    assert wrong > c.payable + 1
    assert gate(c.spec, c.claim, wrong, version=2).flagged


def test_v2_catches_a_missed_proportionate_deduction_when_the_policy_fixes_it():
    def fixed(c):
        rr = c.spec.room_rent
        return ("room_rent_proportionate" in c.stages
                and not rr.proportionate_deduction_excluded_heads.is_missing)
    c = _first(fixed)
    rr = c.spec.room_rent
    no_pd = c.spec.model_copy(update={"room_rent": rr.model_copy(update={
        "proportionate_deduction_applies": sourced(False, quote="no")})})
    wrong = adjudicate(no_pd, c.claim).payable_amount
    assert wrong > c.payable + 1
    assert gate(c.spec, c.claim, wrong, version=2).flagged


def test_v2_keeps_an_unstated_proportionate_rule_uncertain():
    def unstated(c):
        return "room_rent_cap" in c.stages
    c = _first(unstated)
    rr = c.spec.room_rent
    spec = c.spec.model_copy(update={"room_rent": rr.model_copy(update={
        "proportionate_deduction_applies": absent()})})
    truth = adjudicate(spec, c.claim).payable_amount
    lo, hi = deduction_interval_v2(spec, c.claim)
    assert hi - lo > Decimal("1.01")          # the reading is open, so the interval is
    assert not gate(spec, c.claim, truth, version=2).flagged


def test_unknown_version_is_an_error():
    spec, claim, truth = next(_october(1))
    try:
        gate(spec, claim, truth, version=3)
    except ValueError:
        return
    raise AssertionError("version 3 accepted")
