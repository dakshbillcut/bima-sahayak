"""The rebuilt two-sided gate, and the property it must never lose.

The old gate enforced upper bounds only and was blind to under-payment at every
magnitude — 0 of 704 perturbed claims caught below the truth. The paper said no
cheap lower bound existed; it does, and these tests are what stop it being
removed again.

Two properties matter more than any individual check:

  **Soundness.** The gate must never flag a correct settlement. It is acted on
  — a flagged answer is replaced by the engine's — so a false alarm overwrites
  a right answer with a fallback, which is worse than no gate.

  **Two-sidedness.** Both bounds must bite. A gate that passes every test here
  except the lower-bound ones is the old gate wearing the new gate's name.
"""
from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.gate import LineItem, deduction_interval, gate  # noqa: E402
from bima.schemas.claim import ChargeHead  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
spec_for = _demo.spec_for

EXEMPT = ["pharmacy", "consumables", "implant"]


def corpus(n: int = 40, seed: int = 11):
    for bill in generate_corpus(n, seed=seed):
        spec = spec_for(bill.sum_insured, exempt=EXEMPT)
        yield spec, bill.claim, adjudicate(spec, bill.claim).payable_amount


# ------------------------------------------------------------------ soundness


def test_the_gate_never_flags_the_engines_own_answer():
    for spec, claim, truth in corpus(80, seed=11):
        result = gate(spec, claim, truth)
        assert not result.flagged, (
            f"{claim.claim_id}: gate rejected the correct settlement of "
            f"{truth} — {result.violations}")


def test_soundness_holds_on_a_second_independent_seed():
    for spec, claim, truth in corpus(80, seed=404):
        assert not gate(spec, claim, truth).flagged


def test_the_proven_interval_always_contains_the_truth():
    """If the truth ever falls outside [p_lo, p_hi] the bounds are unsound,
    and every catch the gate reports downstream is suspect."""
    for spec, claim, truth in corpus(80, seed=77):
        d_lo, d_hi = deduction_interval(spec, claim)
        p_lo, p_hi = claim.gross_amount - d_hi, claim.gross_amount - d_lo
        if adjudicate(spec, claim).outcome.value == "repudiated":
            continue
        assert p_lo - Decimal("0.02") <= truth <= p_hi + Decimal("0.02"), (
            f"{claim.claim_id}: truth {truth} outside [{p_lo}, {p_hi}]")


# --------------------------------------------------- the lower bound (new)


def test_under_payment_is_caught_at_every_magnitude():
    """The property the whole rebuild exists for.

    The old gate caught none of these, at any size. If this test ever passes
    with only some magnitudes caught, the lower bound has been weakened.
    """
    for pct in (Decimal("0.99"), Decimal("0.90"), Decimal("0.50"), Decimal("0")):
        caught = total = 0
        for spec, claim, truth in corpus(40, seed=11):
            if truth <= 0:
                continue
            total += 1
            if gate(spec, claim, (truth * pct).quantize(Decimal("0.01"))).flagged:
                caught += 1
        assert caught == total, (
            f"at {pct} of the truth only {caught} of {total} were caught")


def test_a_payable_of_zero_on_a_live_claim_is_caught():
    """The exact failure mode of the old Limit.resolve bug: an admissible claim
    with covered heads settling at nothing."""
    for spec, claim, truth in corpus(40, seed=11):
        if truth <= 0:
            continue
        result = gate(spec, claim, Decimal(0))
        assert result.flagged
        assert any("payable is 0" in v or "below" in v for v in result.violations)
        return
    pytest.fail("no payable claim in the corpus")


def test_over_payment_is_still_caught():
    """The rebuild must not trade the old capability for the new one."""
    for spec, claim, truth in corpus(40, seed=11):
        if truth <= 0:
            continue
        assert gate(spec, claim, claim.gross_amount * 2).flagged
        assert gate(spec, claim, Decimal("-1")).flagged
        return


def test_a_repudiated_claim_must_pay_exactly_zero():
    for spec, claim, truth in corpus(60, seed=11):
        if truth != 0:
            continue
        result = gate(spec, claim, Decimal("50000"))
        if any("repudiated" in v for v in result.violations):
            return
    pytest.skip("no repudiated claim in this corpus slice")


# ------------------------------------------------------- reconciliation


def _lines_from(claim, payable_total: Decimal) -> list[LineItem]:
    """A correct per-head decomposition: allow everything payable, pro-rated
    down to the stated total, and allow nothing on non-payable heads."""
    by_head: dict[str, list] = {}
    for ln in claim.lines:
        by_head.setdefault(ln.head.value, []).append(ln)
    payable_billed = sum((ln.amount for ln in claim.lines if not ln.is_non_payable),
                         Decimal(0))
    out = []
    for head, lns in by_head.items():
        billed = sum((x.amount for x in lns), Decimal(0))
        if all(x.is_non_payable for x in lns):
            allowed = Decimal(0)
        else:
            share = sum((x.amount for x in lns if not x.is_non_payable), Decimal(0))
            allowed = (payable_total * share / payable_billed
                       if payable_billed else Decimal(0))
        allowed = allowed.quantize(Decimal("0.01"))
        out.append(LineItem(head=head, billed=billed, allowed=allowed,
                            deduction=billed - allowed))
    return out


def test_a_correct_decomposition_reconciles():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    result = gate(spec, claim, truth, lines)
    assert result.reconciled is True, result.violations


def test_a_head_whose_parts_do_not_add_up_is_caught():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    lines[0].deduction += Decimal("100")
    result = gate(spec, claim, truth, lines)
    assert result.reconciled is False
    assert any("!= billed" in v for v in result.violations)


def test_line_items_that_do_not_sum_to_the_bill_are_caught():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)[:-1]
    result = gate(spec, claim, truth, lines)
    assert result.reconciled is False
    assert any("the claim bills" in v for v in result.violations)


def test_allowed_heads_that_do_not_sum_to_the_stated_payable_are_caught():
    """The check that makes a plausible total with implausible working fail.

    A model can state a believable bottom line and a decomposition that does
    not produce it. Without this the two are never compared.
    """
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    result = gate(spec, claim, truth + Decimal("5000"), lines)
    assert any("allowed heads sum to" in v for v in result.violations)


def test_allowing_money_on_a_mandatory_non_payable_head_is_caught():
    for spec, claim, truth in corpus(40):
        np_heads = {ln.head.value for ln in claim.lines if ln.is_non_payable}
        payable_heads = {ln.head.value for ln in claim.lines if not ln.is_non_payable}
        only_np = np_heads - payable_heads
        if not only_np:
            continue
        lines = _lines_from(claim, truth)
        target = next(x for x in lines if x.head in only_np)
        target.allowed = target.billed
        target.deduction = Decimal(0)
        result = gate(spec, claim, truth, lines)
        assert result.reconciled is False
        return
    pytest.skip("no head that is exclusively non-payable in this corpus")


def test_a_negative_allowance_is_caught():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    lines[0].allowed = Decimal("-1")
    lines[0].deduction = lines[0].billed + Decimal("1")
    assert gate(spec, claim, truth, lines).reconciled is False


def test_allowing_more_than_was_billed_for_a_head_is_caught():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    lines[0].allowed = lines[0].billed + Decimal("1000")
    lines[0].deduction = Decimal("-1000")
    result = gate(spec, claim, truth, lines)
    assert result.reconciled is False
    assert any("exceeds billed" in v or "exceeds its cap" in v
               for v in result.violations)


def test_a_room_allowance_above_the_per_day_cap_is_caught():
    for spec, claim, truth in corpus(40):
        if claim.room_rate_charged is None or truth <= 0:
            continue
        if not any(ln.head is ChargeHead.ROOM for ln in claim.lines):
            continue
        lines = _lines_from(claim, truth)
        room = next((x for x in lines if x.head == ChargeHead.ROOM.value), None)
        if room is None:
            continue
        room.allowed = room.billed
        room.deduction = Decimal(0)
        result = gate(spec, claim, truth, lines)
        assert result.flagged
        return
    pytest.skip("no room-headed claim available")


# ------------------------------------------------------------- tolerances


def test_tolerance_is_local_to_the_quantity_not_to_the_bill():
    """A 50-rupee error on a small head must not be absorbed by the size of
    the bill. One global epsilon against B is how that happens."""
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    small = min(lines, key=lambda x: x.billed if x.billed > 0 else Decimal("1e9"))
    small.deduction += Decimal("50")
    result = gate(spec, claim, truth, lines)
    assert result.reconciled is False, (
        f"a 50-rupee break on a {small.billed} head was absorbed by a "
        f"{claim.gross_amount} bill")


def test_paise_rounding_does_not_trip_reconciliation():
    spec, claim, truth = next(iter(corpus(5)))
    lines = _lines_from(claim, truth)
    lines[0].deduction += Decimal("0.01")
    lines[0].allowed -= Decimal("0.01")
    assert gate(spec, claim, truth, lines).reconciled is True


def test_no_answer_at_all_is_a_flag():
    spec, claim, _ = next(iter(corpus(5)))
    result = gate(spec, claim, None)
    assert result.violations == ["no answer to check"]
