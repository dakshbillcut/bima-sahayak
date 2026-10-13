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


def test_the_suite_covers_the_nine_relations_the_brief_names():
    ids = {r.id for r in mm.RELATIONS}
    assert ids == {"MR1", "MR2", "MR3", "MR6", "MR7", "MR8", "MR10", "MR11",
                   "MR12"}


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
