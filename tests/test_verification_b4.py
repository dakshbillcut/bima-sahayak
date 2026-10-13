"""B4: the verification ladder, and the one property the gate must never lose.

The gate is only worth acting on if it is *sound* — if it never flags a correct
settlement. That is an argument about the engine's order of operations, and an
argument is not a guarantee, so the central test here runs the gate against the
engine's own answer across the whole synthetic corpus and asserts zero flags.
If a future condition is too tight by a rupee, that test says so.

The rest pins the reporting: a constant checker has an undefined correlation
rather than a zero one, and a rung with nothing in a category reports None
rather than the best value in the column.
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
from bima.models.verification_b4 import (  # noqa: E402
    MIN_ERRORS_FOR_CORRELATION,
    Check,
    deterministic_gate,
    phi_coefficient,
    run_rung,
    summarise_rung,
)
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
spec_for = _demo.spec_for

EXEMPT = ["pharmacy", "consumables", "implant"]


def _corpus(n: int = 30, seed: int = 11):
    for bill in generate_corpus(n, seed=seed):
        spec = spec_for(bill.sum_insured, exempt=EXEMPT)
        yield spec, bill.claim, adjudicate(spec, bill.claim).payable_amount


# --------------------------------------------------------- soundness of the gate


def test_the_gate_never_flags_the_engines_own_answer():
    """The property the whole rung rests on, checked rather than argued.

    Every condition in the gate is meant to be *necessary*: true of any correct
    settlement. If one is too tight — off by a rupee of rounding, or applying a
    conditional co-pay that does not fire — the gate starts rejecting correct
    answers and becomes worse than no verification at all, because it would
    then overwrite a right answer with a fallback.

    Thirty generated claims across five sums insured, a mix of payable, partly
    payable and repudiated.
    """
    for spec, claim, truth in _corpus():
        violations = deterministic_gate(spec, claim, truth)
        assert violations == [], (
            f"{claim.claim_id}: gate rejected the engine's own answer of "
            f"{truth} — {violations}"
        )


def test_the_gate_is_sound_on_a_second_independent_seed():
    for spec, claim, truth in _corpus(n=40, seed=404):
        assert deterministic_gate(spec, claim, truth) == []


# --------------------------------------------------------- what the gate catches


def test_a_payable_above_the_bill_is_caught():
    spec, claim, truth = next(iter(_corpus(5)))
    violations = deterministic_gate(spec, claim, claim.gross_amount + Decimal("1"))
    assert any("exceeds the bill" in v for v in violations)


def test_a_negative_payable_is_caught():
    spec, claim, _ = next(iter(_corpus(5)))
    assert any("negative" in v for v in deterministic_gate(spec, claim, Decimal("-1")))


def test_a_payable_that_ignores_the_non_payable_items_is_caught():
    """The single most common LLM error in A1: totalling the bill and stopping."""
    for spec, claim, _ in _corpus(30):
        non_payable = sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                          Decimal(0))
        if non_payable <= 0 or claim.gross_amount <= 0:
            continue
        violations = deterministic_gate(spec, claim, claim.gross_amount)
        assert violations, (
            f"{claim.claim_id}: a payable equal to the gross bill leaves "
            f"{non_payable} of non-payable items undeducted and was not flagged"
        )
        return
    pytest.skip("no claim in the corpus carried non-payable items")


def test_a_settlement_computed_for_a_repudiated_claim_is_caught():
    """A waiting period makes the answer zero. An LLM will happily compute a
    careful, entirely wrong settlement instead, and the arithmetic bounds alone
    would never notice because a smaller number satisfies all of them."""
    for spec, claim, truth in _corpus(40):
        if truth != 0:
            continue
        violations = deterministic_gate(spec, claim, Decimal("50000"))
        assert any("repudiated" in v for v in violations)
        return
    pytest.skip("no repudiated claim in the corpus")


def test_no_answer_at_all_is_a_flag_not_a_pass():
    spec, claim, _ = next(iter(_corpus(5)))
    assert deterministic_gate(spec, claim, None) == ["no answer to check"]


def test_the_gate_rung_falls_back_to_the_engine_when_it_fires():
    spec, claim, truth = next(iter(_corpus(5)))
    check = run_rung("deterministic_gate", spec, claim, truth,
                     claim.gross_amount + Decimal("1"), generator="test/model")
    assert check.flagged is True
    assert check.final == pytest.approx(float(truth))
    assert check.checker == "deterministic"
    assert check.cost_usd == 0.0, "the gate is supposed to be free"


def test_the_gate_rung_leaves_a_correct_answer_alone():
    spec, claim, truth = next(iter(_corpus(5)))
    check = run_rung("deterministic_gate", spec, claim, truth, truth,
                     generator="test/model")
    assert check.flagged is False
    assert check.final == pytest.approx(float(truth))


def test_the_gate_is_blind_to_under_payment_and_that_is_not_a_defect_to_fix():
    """Every condition is an upper bound, so the gate is one-sided on purpose.

    Measured across the corpus: a payable 1% too high is caught on half the
    claims and one 100% too high on 27 of 28, while a payable of *any*
    magnitude too low is caught on none. There is no cheap necessary lower
    bound — anything that would catch under-payment has to know what the right
    answer is, which is the engine, and at that point the gate is no longer a
    gate.

    This is pinned because the obvious "improvement" is to add a lower bound,
    and any lower bound that is not a full settlement will be unsound: it will
    flag correct answers, and the rung will then overwrite right answers with a
    fallback. The blindness is the price of the zero false-alarm guarantee.

    It is also why the gate and an LLM judge are complements rather than rivals.
    Under-payment is the claimant-adverse direction, and it is precisely the one
    the arithmetic cannot see.
    """
    under, over = 0, 0
    for spec, claim, truth in _corpus(30):
        if truth <= 0:
            continue
        if deterministic_gate(spec, claim, truth * Decimal("0.5")):
            under += 1
        if deterministic_gate(spec, claim, truth * Decimal("1.5")):
            over += 1
    assert under == 0, "a lower bound has crept in; check it is actually necessary"
    assert over > 0, "the gate has stopped catching over-payment entirely"


# ------------------------------------------------------------- the correlation


def test_a_perfect_checker_correlates_at_one():
    wrong = [True, False, True, False, True]
    assert phi_coefficient(wrong, list(wrong)) == pytest.approx(1.0)


def test_a_checker_that_flags_exactly_the_wrong_things_correlates_at_minus_one():
    wrong = [True, False, True, False]
    assert phi_coefficient(wrong, [not w for w in wrong]) == pytest.approx(-1.0)


def test_a_constant_checker_has_an_undefined_correlation_not_a_zero_one():
    """The distinction the deterministic gate's whole claim rests on.

    A checker that never fires, or a checker that is never wrong, has no error
    pattern to correlate with anything. Reporting 0.0 would credit it with
    being *measured* as independent, when in fact it was never wrong at all —
    which is the stronger property and deserves its own symbol. Collapsing the
    two is the same category error as an MAE of zero on an arm that never
    answered.
    """
    assert phi_coefficient([True, False, True], [False, False, False]) is None
    assert phi_coefficient([True, True, True], [True, False, True]) is None


def test_correlation_of_an_empty_or_ragged_comparison_is_undefined():
    assert phi_coefficient([], []) is None
    assert phi_coefficient([True], [True, False]) is None


# ------------------------------------------------------------- the reporting


def _check(**kw) -> Check:
    base = dict(rung="llm_judge", generator="anthropic/x", checker="anthropic/x",
                claim_id="C1", truth=100.0, draft=100.0, final=100.0, flagged=False)
    base.update(kw)
    return Check(**base)


def test_a_rung_that_never_saw_a_wrong_answer_reports_no_miss_rate():
    """Zero would read as a flawless checker. It saw nothing to miss."""
    summary = summarise_rung([_check(claim_id=f"C{i}") for i in range(4)])
    assert summary.n_draft_wrong == 0
    assert summary.miss_rate is None
    assert summary.recall is None
    assert summary.agreement_on_wrong is None
    assert summary.false_alarm_rate == 0.0


def test_the_miss_rate_counts_only_the_answers_that_were_actually_wrong():
    """Aggregate accuracy is what hides a rubber-stamping checker.

    Eight of ten drafts are right, so a checker that flags nothing is 80%
    "accurate" and misses every error there was.
    """
    checks = [_check(claim_id=f"C{i}") for i in range(8)]
    checks += [_check(claim_id="C8", draft=1.0, final=1.0),
               _check(claim_id="C9", draft=2.0, final=2.0)]
    summary = summarise_rung(checks)

    assert summary.n_draft_wrong == 2
    assert summary.miss_rate == 1.0, "flagged nothing, so it missed everything"
    assert summary.recall == 0.0
    assert summary.exact_before == pytest.approx(0.8)


def test_same_family_is_recognised_and_the_gate_is_never_same_family():
    same = summarise_rung([_check(generator="anthropic/a", checker="anthropic/b")])
    cross = summarise_rung([_check(generator="anthropic/a", checker="google/b")])
    gate = summarise_rung([_check(rung="deterministic_gate",
                                  generator="anthropic/a", checker="deterministic")])
    assert same.same_family is True
    assert cross.same_family is False
    assert gate.same_family is False


def test_a_shared_blind_spot_shows_up_as_agreement_on_the_wrong_answer():
    """The sharpest form of the mechanism: the checker independently produces
    the generator's wrong number, so no amount of checking would ever help."""
    checks = [
        _check(claim_id="C0", draft=500.0, final=500.0, checker_answer=500.0),
        _check(claim_id="C1", draft=600.0, final=600.0, checker_answer=600.0),
        _check(claim_id="C2", checker_answer=100.0),
    ]
    summary = summarise_rung(checks)
    assert summary.n_draft_wrong == 2
    assert summary.agreement_on_wrong == 1.0


def test_a_correlation_off_one_wrong_draft_is_marked_unreportable():
    """phi is +/-1.00 by arithmetic when there is a single discordant pair.

    That number reads like a strong finding and carries no information. It is
    still computed and stored — deleting a number is its own dishonesty — but
    the summary carries the flag that stops it being quoted.
    """
    checks = [_check(claim_id=f"C{i}") for i in range(9)]
    checks.append(_check(claim_id="C9", draft=1.0, final=1.0,
                         flagged=True, checker_answer=1.0))
    summary = summarise_rung(checks)
    assert summary.n_draft_wrong == 1
    assert summary.phi_detection == pytest.approx(1.0)
    assert summary.correlation_reportable is False


def test_enough_wrong_drafts_makes_the_correlation_reportable():
    checks = [_check(claim_id=f"C{i}") for i in range(7)]
    checks += [_check(claim_id=f"C{i}", draft=1.0, final=1.0, flagged=True)
               for i in range(7, 10)]
    summary = summarise_rung(checks)
    assert summary.n_draft_wrong == MIN_ERRORS_FOR_CORRELATION
    assert summary.correlation_reportable is True


def test_a_rung_whose_checker_states_no_answer_reports_no_shared_error():
    summary = summarise_rung([_check(claim_id=f"C{i}", checker_answer=None)
                              for i in range(4)])
    assert summary.phi_shared_error is None


def test_mae_is_none_rather_than_zero_when_nothing_parsed():
    """The same rule A1 had to learn: no data and no error must not render
    alike, or a totally failed rung tops the accuracy column."""
    summary = summarise_rung([_check(claim_id=f"C{i}", draft=None, final=None)
                              for i in range(3)])
    assert summary.mae_before is None
    assert summary.mae_after is None
    assert summary.exact_before == 0.0
    assert summary.catastrophic_before == 1.0
