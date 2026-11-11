"""The metamorphic relations, and the mutants they have to catch.

A metamorphic suite that passes on a correct engine proves nothing on its own —
a suite of relations that always return True would do the same. Each relation
here is therefore checked twice: it must pass on the real engine, and it must
*fail* on a deliberately broken one.

The mutants are chosen to be the kind of defect a bound check cannot see: a
hard-coded rupee threshold, an order-dependent total, a deduction applied in
the wrong direction. That is the case for having metamorphic relations at all.
"""
from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval import metamorphic as mm  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
spec_for = _demo.spec_for


def cases(n: int = 25, seed: int = 11):
    return [(spec_for(b.sum_insured, exempt=["pharmacy", "consumables", "implant"]),
             b.claim) for b in generate_corpus(n, seed=seed)]


# ------------------------------------------------- the engine passes them all


def test_every_relation_holds_for_the_engine():
    results = mm.run_suite(cases(40), seed=3)
    failed = [(r.relation, [f.detail for f in r.failures[:2]])
              for r in results if r.failures]
    assert not failed, f"engine violates: {failed}"


def test_no_relation_is_vacuous():
    """A relation that skips every case is not passing, it is absent."""
    for r in mm.run_suite(cases(40), seed=3):
        assert r.checked > 0, f"{r.relation} was never actually applied"


def test_the_suite_covers_the_thirteen_relations_the_brief_names():
    """Was "the nine relations" and asserted exactly nine ids. The brief names
    MR1 to MR13; four were missing from the code until November 2026. There is
    no MR-numbered relation outside 1 to 13."""
    ids = {r.id for r in mm.RELATIONS}
    assert ids == {f"MR{i}" for i in range(1, 14)}


# ------------------------------------------------------ the mutants get caught


@pytest.fixture
def broken_engine(monkeypatch):
    """Replace the payable function with a mutated one, inside the module."""
    def install(mutate):
        real = mm.adjudicate

        def patched(spec, claim):
            result = real(spec, claim)
            return mutate(result, spec, claim)

        monkeypatch.setattr(mm, "adjudicate", patched)
    return install


def _run_one(relation_id: str, n: int = 25, seed: int = 11):
    rel = next(r for r in mm.RELATIONS if r.id == relation_id)
    return [rel.check(s, c, __import__("random").Random(seed))
            for s, c in cases(n, seed)]


def test_mr6_catches_a_hard_coded_rupee_threshold(broken_engine):
    """The defect class a scale relation exists for.

    A rule like "waive deductions under 5,000 rupees" passes every bound check
    and every reconciliation, and is invisible to an oracle-free test suite.
    Doubling the currency unit exposes it immediately.
    """
    def mutate(result, spec, claim):
        if result.payable_amount < Decimal("200000"):
            result.payable_amount = result.payable_amount + Decimal("5000")
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR6")
    assert any(not o.ok for o in outcomes if not o.skipped), (
        "a hard-coded rupee threshold survived the scale relation")


def test_mr7_catches_an_order_dependent_total(broken_engine):
    def mutate(result, spec, claim):
        first = claim.lines[0].amount if claim.lines else Decimal(0)
        result.payable_amount = result.payable_amount + first / Decimal(1000)
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR7")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr12_catches_a_policy_that_pays_less_when_it_is_more_generous(
        broken_engine):
    """A sign error on the sum-insured cap looks like a plausible number and
    breaks only this relation."""
    def mutate(result, spec, claim):
        si = (spec.sum_insured.value.amount
              if spec.sum_insured is not None and not spec.sum_insured.is_missing
              else Decimal(0))
        if si > 0:
            result.payable_amount = max(
                result.payable_amount - si / Decimal(50), Decimal(0))
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR12")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr1_catches_a_payable_that_overreacts_to_a_bigger_bill(broken_engine):
    def mutate(result, spec, claim):
        result.payable_amount = result.payable_amount * Decimal("1.5")
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR1")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr3_catches_a_non_payable_line_leaking_into_the_total(broken_engine):
    """Exactly the bug the IRDAI non-payable step exists to prevent."""
    def mutate(result, spec, claim):
        leak = sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                   Decimal(0))
        result.payable_amount = result.payable_amount + leak / Decimal(10)
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR3")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr10_catches_a_copay_applied_to_the_wrong_base(broken_engine):
    def mutate(result, spec, claim):
        result.payable_amount = result.payable_amount - Decimal("1000")
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR10")
    assert any(not o.ok for o in outcomes if not o.skipped)


# ------------------------------- MR4, MR5, MR9, MR13 (added November, A0)


def test_mr4_catches_a_per_line_charge(broken_engine):
    """A fee taken per bill line passes MR1 (the line count never changes
    there) and MR7. Deleting a payable line then *raises* the payable."""
    def mutate(result, spec, claim):
        result.payable_amount = max(
            result.payable_amount - Decimal("500") * len(claim.lines), Decimal(0))
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR4")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr5_catches_a_cut_that_depends_on_which_heads_appear_together(
        broken_engine):
    """With every cap lifted the heads are independent. A cut taken only when
    several heads are billed together is invisible to scaling and ordering."""
    def mutate(result, spec, claim):
        heads = {ln.head for ln in claim.lines if not ln.is_non_payable}
        if len(heads) > 2:
            result.payable_amount = result.payable_amount * Decimal("0.98")
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR5")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr9_catches_a_deductible_taken_after_the_co_pay(broken_engine):
    """The order is deductible, then co-pay. Reversed, a 10,000 deductible
    costs the claimant 10,000 instead of 9,000 at a 10% co-pay: inside every
    bound, wrong by a thousand rupees."""
    def mutate(result, spec, claim):
        ded = spec.deductible
        cop = spec.co_pay
        if (ded is not None and not ded.is_missing and ded.value.amount > 0
                and cop is not None and not cop.is_missing):
            extra = ded.value.amount * cop.value.percent / Decimal(100)
            result.payable_amount = max(result.payable_amount - extra, Decimal(0))
        return result

    broken_engine(mutate)
    outcomes = _run_one("MR9")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_mr13_catches_an_engine_that_forgets_what_was_already_paid(monkeypatch):
    """Splitting one bill into two claims must not let the pair draw more than
    the sum insured. An engine that ignores prior utilisation pays each half
    from a fresh sum insured."""
    real = mm.adjudicate

    def forgetful(spec, claim):
        fresh = claim.model_copy(deep=True)
        fresh.sum_insured_already_used = Decimal(0)
        return real(spec, fresh)

    monkeypatch.setattr(mm, "adjudicate", forgetful)
    outcomes = _run_one("MR13")
    assert any(not o.ok for o in outcomes if not o.skipped)


def test_each_new_relation_is_applied_to_most_claims():
    """None of the four may pass by skipping."""
    by_id = {r.relation: r for r in mm.run_suite(cases(40), seed=3)}
    for rid in ("MR4", "MR5", "MR9", "MR13"):
        assert by_id[rid].checked >= 30, (rid, by_id[rid].checked)


# -------------------------------------------------------- reporting honesty


def test_skipped_cases_are_reported_and_not_counted_as_passes():
    results = mm.run_suite(cases(40), seed=3)
    by_id = {r.relation: r for r in results}
    # MR8 only applies where a waiting period binds and nothing else
    # repudiates, so it must skip some and say so.
    assert by_id["MR8"].skipped > 0
    for r in results:
        assert r.checked + r.skipped == 40


def test_pass_rate_is_none_rather_than_one_when_nothing_was_checked():
    empty = mm.SuiteResult("MRX", "none", "never applies", 0, 0, 40)
    assert empty.pass_rate is None
