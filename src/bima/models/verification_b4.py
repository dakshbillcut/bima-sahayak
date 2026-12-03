"""B4: the verification ladder, and what a checker's failures are correlated with.

Five rungs, from accepting whatever the generator said to refusing anything
that violates arithmetic:

    1. none                   accept the generator's answer
    2. self_consistency       sample k times, take the median, flag disagreement
    3. chain_of_verification  the generator audits its own draft, then revises
    4. llm_judge              a second model rules on the draft
    5. deterministic_gate     necessary conditions on any settlement, no model

**The scoreboard is not the result.** Ranking five rungs by accuracy is a table
anyone can produce and nobody can act on. The result is the mechanism: an LLM
checker misses precisely the errors the generator was most confident about, and
misses more of them when checker and generator come from the same family,
because they share the blind spot that produced the error. A checker that fails
exactly when the generator fails adds nothing, however good its standalone
accuracy looks — and standalone accuracy is the only thing a ladder table shows.

So the reported quantity is the **conditional miss rate**, P(checker accepts |
the generator was wrong), broken down by whether checker and generator share a
family. Aggregate accuracy hides it completely: a checker can be right 90% of
the time and still endorse every wrong answer, because 90% of the answers were
right to begin with.

**The gate is sound but incomplete, deliberately.** Every condition it checks
is *necessary* for a correct settlement under the engine's order of operations:
the payable is non-negative; it never exceeds the bill; it never exceeds what
the bill leaves after the mandatory non-payable deductions; it never exceeds the
balance sum insured; a repudiated claim pays exactly zero. A correct answer can
therefore never be flagged — the gate's false-alarm rate is zero by
construction, and ``test_the_gate_never_flags_the_engines_own_answer`` checks
that empirically across the corpus rather than taking the argument's word for
it. A wrong answer that satisfies every bound passes unnoticed. That asymmetry
is the point: the gate trades recall for a guarantee, which is the opposite
trade from an LLM judge, and the two fail on disjoint inputs.

**The gate is also one-sided, which matters more than it sounds.** Every
condition is an upper bound, so it catches over-payment and is blind to
under-payment. Measured on 28 payable synthetic claims: a figure 1% too high is
caught on 14 of them and one 100% too high on 27, while a figure too low is
caught on none, at any magnitude. There is no cheap necessary lower bound —
anything that would catch under-payment has to know the right answer, and that
is the engine. So the direction the gate cannot see is the claimant-adverse
one, which is the direction that actually costs somebody money.

**On "zero correlation by construction".** The gate never produces a wrong
answer of its own, so the correlation between its errors and the generator's is
not zero — it is *undefined*, a constant vector having no correlation with
anything. Reporting 0.0 there would be the same category error as an MAE of
zero on an arm that never answered. ``phi_coefficient`` returns None for a
constant input for exactly this reason, and undefined-because-never-wrong is
the stronger claim anyway.
"""
from __future__ import annotations

import json
import re
import statistics
import time
from dataclasses import asdict, dataclass, field
from decimal import Decimal

from ..engine.claims import adjudicate, check_admissibility
from ..schemas.claim import ChargeHead, ClaimInput
from ..schemas.policy_spec import LimitBasis, PolicySpec
from .deduction_a1 import (
    EXACT_TOLERANCE,
    _to_decimal,
    describe_claim,
    describe_policy,
    parse_cot,
)
from .llm import LlmClient

#: Rungs in the order the plan specifies, cheapest first.
RUNGS = ["none", "self_consistency", "chain_of_verification",
         "llm_judge", "deterministic_gate"]

#: Samples for the self-consistency rung. Three is the smallest number that can
#: have a majority and a median at once.
SELF_CONSISTENCY_K = 3

#: Temperature for those samples. At 0 the point of self-consistency is lost —
#: though A1 found that temperature 0 does not actually make these models
#: deterministic, so the rung would still occasionally fire.
SELF_CONSISTENCY_TEMPERATURE = 0.7

#: Spread across samples, as a fraction of the median, above which
#: self-consistency calls the answer unstable.
DISAGREEMENT_THRESHOLD = Decimal("0.01")

#: Wrong drafts needed before a correlation is worth printing. With one, phi is
#: +1.00 or -1.00 by arithmetic — a number that reads like a strong finding and
#: carries no information at all. The flag travels with the summary so a reader
#: of the JSON is under the same constraint as a reader of the table.
MIN_ERRORS_FOR_CORRELATION = 3


# --------------------------------------------------------------- the gate


def deterministic_gate(
    spec: PolicySpec, claim: ClaimInput, candidate: Decimal | None
) -> list[str]:
    """Necessary conditions on any settlement. Returns the violated ones.

    Each condition is a bound the engine's order of operations guarantees, not
    a re-computation of the settlement: the gate is roughly forty lines against
    the engine's three hundred, and it never needs to decide anything. That is
    what makes it cheap enough to run on every answer and safe enough to act on
    when it fires.

    Every bound is one-sided. Nothing here says the answer is *right*.
    """
    if candidate is None:
        return ["no answer to check"]

    violations: list[str] = []
    gross = claim.gross_amount

    if candidate < 0:
        violations.append(f"payable {candidate:,.2f} is negative")
    if candidate > gross:
        violations.append(
            f"payable {candidate:,.2f} exceeds the bill of {gross:,.2f}")

    # A repudiated claim pays nothing at all. This is the one condition that
    # bounds from below as well, and the one an LLM gets wrong most visibly:
    # it computes a careful settlement for a claim inside its waiting period.
    if check_admissibility(spec, claim) and candidate != 0:
        violations.append(
            f"claim is repudiated on admissibility, so the payable must be 0, "
            f"not {candidate:,.2f}")
        return violations

    # Non-payable items are removed by the IRDAI list before anything else and
    # are never added back, so they bound everything downstream.
    non_payable = sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                      Decimal(0))
    ceiling = gross - non_payable
    if non_payable and candidate > ceiling:
        violations.append(
            f"payable {candidate:,.2f} exceeds {ceiling:,.2f}, the bill less "
            f"{non_payable:,.2f} of non-payable items")

    # The room cap, where it resolves, forces a strict deduction.
    room_excess = _room_excess(spec, claim)
    if room_excess > 0 and candidate > ceiling - room_excess:
        violations.append(
            f"payable {candidate:,.2f} leaves no room for the {room_excess:,.2f} "
            f"room-rent excess that the per-day cap requires")

    # The deductible and the co-pay compose: the deductible comes off first and
    # the co-pay is a percentage of what is left.
    deductible = Decimal(0)
    if spec.deductible is not None and not spec.deductible.is_missing:
        deductible = spec.deductible.value.amount
    after_deductible = max(ceiling - room_excess - deductible, Decimal(0))
    if deductible and candidate > after_deductible:
        violations.append(
            f"payable {candidate:,.2f} exceeds {after_deductible:,.2f}, which "
            f"is what remains after the {deductible:,.2f} deductible")

    copay_pct = _applicable_copay(spec, claim)
    if copay_pct > 0:
        after_copay = after_deductible * (Decimal(100) - copay_pct) / Decimal(100)
        if candidate > after_copay:
            violations.append(
                f"payable {candidate:,.2f} exceeds {after_copay:,.2f}, the "
                f"balance after a {copay_pct}% co-payment")

    # The balance sum insured, where the schedule supplied one. Unknown means
    # unresolvable, never zero — that conflation is bug nine.
    if spec.sum_insured is not None and not spec.sum_insured.is_missing:
        base = spec.sum_insured.value.amount
        bonus = Decimal(0)
        if (spec.cumulative_bonus_pct is not None
                and not spec.cumulative_bonus_pct.is_missing):
            bonus = spec.cumulative_bonus_pct.value
        available = max(
            base * (Decimal(1) + bonus / Decimal(100))
            - claim.sum_insured_already_used, Decimal(0))
        if candidate > available:
            violations.append(
                f"payable {candidate:,.2f} exceeds the balance sum insured of "
                f"{available:,.2f}")

    return violations


def _room_excess(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """Rupees the per-day room cap must remove, or zero if it cannot be read.

    Mirrors the engine's choice of limit — ICU where the stay includes ICU —
    and is clamped to what was actually charged for the room, so it can never
    bound tighter than the truth.
    """
    limit_field = spec.room_rent.icu if claim.icu_days > 0 else spec.room_rent.normal_room
    if limit_field is None or limit_field.is_missing or claim.room_rate_charged is None:
        return Decimal(0)

    sum_insured = None
    if spec.sum_insured is not None and not spec.sum_insured.is_missing:
        sum_insured = spec.sum_insured.value.amount
    if (limit_field.value.basis is LimitBasis.PCT_SUM_INSURED
            and sum_insured is None):
        return Decimal(0)

    eligible = limit_field.value.resolve(sum_insured)
    if eligible is None or claim.room_rate_charged <= eligible:
        return Decimal(0)

    charged = sum((ln.amount for ln in claim.lines
                   if not ln.is_non_payable and ln.head is ChargeHead.ROOM),
                  Decimal(0))
    excess = (claim.room_rate_charged - eligible) * claim.length_of_stay_days
    return min(max(excess, Decimal(0)), charged)


def _applicable_copay(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """The co-pay percentage that actually bites on this claim, or zero.

    A conditional co-pay that does not fire is not a bound, and treating it as
    one would make the gate unsound — it would flag correct answers, which is
    the one thing it must never do.
    """
    if spec.co_pay is None or spec.co_pay.is_missing:
        return Decimal(0)
    rule = spec.co_pay.value
    if rule.percent <= 0:
        return Decimal(0)
    if rule.applies_when.startswith("age_above") and rule.age_threshold is not None:
        if claim.insured_age is None or claim.insured_age <= rule.age_threshold:
            return Decimal(0)
    elif rule.applies_when == "zone_mismatch":
        policy_zone = (spec.zone.value
                       if spec.zone is not None and not spec.zone.is_missing
                       else None)
        if not (policy_zone and claim.zone and policy_zone != claim.zone):
            return Decimal(0)
    return rule.percent


# ------------------------------------------------------------- correlation


def phi_coefficient(a: list[bool], b: list[bool]) -> float | None:
    """Matthews correlation between two binary vectors, or None if undefined.

    None when either vector is constant. That case is not a correlation of
    zero: a checker that is never wrong has no error pattern to correlate with
    anything, and collapsing "undefined" onto "uncorrelated" is how the
    deterministic gate would get credit for a property it has in a stronger
    form than the number would show.
    """
    if len(a) != len(b) or not a:
        return None
    n11 = sum(1 for x, y in zip(a, b, strict=True) if x and y)
    n10 = sum(1 for x, y in zip(a, b, strict=True) if x and not y)
    n01 = sum(1 for x, y in zip(a, b, strict=True) if not x and y)
    n00 = sum(1 for x, y in zip(a, b, strict=True) if not x and not y)

    denominator = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    if denominator == 0:          # a constant vector on one side or the other
        return None
    return (n11 * n00 - n10 * n01) / (denominator ** 0.5)


# ----------------------------------------------------------------- results


@dataclass
class Check:
    """One claim, through one rung."""

    rung: str
    generator: str
    checker: str
    claim_id: str
    truth: float
    draft: float | None
    final: float | None
    flagged: bool
    reasons: list[str] = field(default_factory=list)
    #: The checker's own independent answer, where the rung produces one. This
    #: is what makes a generator/checker error *correlation* measurable rather
    #: than merely a hit rate.
    checker_answer: float | None = None
    cost_usd: float = 0.0
    latency_ms: float = 0.0

    def _wrong(self, value: float | None) -> bool:
        if value is None:
            return True
        return abs(Decimal(str(value)) - Decimal(str(self.truth))) > EXACT_TOLERANCE

    @property
    def draft_wrong(self) -> bool:
        return self._wrong(self.draft)

    @property
    def final_wrong(self) -> bool:
        return self._wrong(self.final)

    @property
    def checker_wrong(self) -> bool | None:
        """None when this rung's checker never states an answer of its own."""
        return None if self.checker_answer is None else self._wrong(self.checker_answer)


@dataclass
class RungSummary:
    rung: str
    generator: str
    checker: str
    same_family: bool
    n: int
    n_draft_wrong: int

    #: Detection. The miss rate is the headline: aggregate accuracy hides it,
    #: because most answers are right and a checker that rubber-stamps
    #: everything still scores well.
    miss_rate: float | None
    false_alarm_rate: float | None
    recall: float | None
    precision: float | None

    #: phi between "the generator was wrong" and "the checker flagged it".
    #: 1.0 is a perfect checker, 0.0 an alarm unrelated to the truth.
    phi_detection: float | None
    #: phi between "the generator was wrong" and "the checker's own answer was
    #: wrong" — the mechanism number. None when the rung states no answer of
    #: its own, or when one side never varies.
    phi_shared_error: float | None
    #: Of the claims the generator got wrong, the share on which the checker
    #: independently produced the *same* wrong number. The sharpest evidence
    #: of a shared blind spot there is.
    agreement_on_wrong: float | None

    exact_before: float
    exact_after: float
    catastrophic_before: float
    catastrophic_after: float
    mae_before: float | None
    mae_after: float | None

    cost_usd: float
    mean_latency_ms: float

    #: False when the generator made too few errors for any correlation here
    #: to mean anything. The phi values are still computed and stored, because
    #: deleting a number is its own kind of dishonesty, but nothing should be
    #: reported from them while this is False.
    correlation_reportable: bool = True


def summarise_rung(checks: list[Check]) -> RungSummary:
    """Aggregate one rung. Empty categories report None, never a flattering 0."""
    first = checks[0]
    n = len(checks)
    wrong = [c.draft_wrong for c in checks]
    flags = [c.flagged for c in checks]
    n_wrong = sum(wrong)

    def rate(numerator: int, denominator: int) -> float | None:
        return numerator / denominator if denominator else None

    misses = sum(1 for c in checks if c.draft_wrong and not c.flagged)
    false_alarms = sum(1 for c in checks if not c.draft_wrong and c.flagged)
    hits = n_wrong - misses

    checker_wrong = [c.checker_wrong for c in checks]
    if any(x is not None for x in checker_wrong):
        paired = [(w, cw) for w, cw in zip(wrong, checker_wrong, strict=True)
                  if cw is not None]
        phi_shared = phi_coefficient([w for w, _ in paired], [cw for _, cw in paired])
    else:
        phi_shared = None

    same_answer = sum(
        1 for c in checks
        if c.draft_wrong and c.draft is not None and c.checker_answer is not None
        and abs(Decimal(str(c.draft)) - Decimal(str(c.checker_answer))) <= EXACT_TOLERANCE
    )

    def errors(attr: str) -> list[float]:
        return [abs(getattr(c, attr) - c.truth) for c in checks
                if getattr(c, attr) is not None]

    def catastrophic(attr: str) -> float:
        bad = 0
        for c in checks:
            value = getattr(c, attr)
            if value is None or (c.truth and abs(value - c.truth) / c.truth > 0.10):
                bad += 1
        return bad / n

    before, after = errors("draft"), errors("final")
    return RungSummary(
        rung=first.rung, generator=first.generator, checker=first.checker,
        same_family=_same_family(first.generator, first.checker),
        n=n, n_draft_wrong=n_wrong,
        miss_rate=rate(misses, n_wrong),
        false_alarm_rate=rate(false_alarms, n - n_wrong),
        recall=rate(hits, n_wrong),
        precision=rate(hits, sum(flags)),
        phi_detection=phi_coefficient(wrong, flags),
        phi_shared_error=phi_shared,
        agreement_on_wrong=rate(same_answer, n_wrong),
        exact_before=sum(1 for c in checks if not c.draft_wrong) / n,
        exact_after=sum(1 for c in checks if not c.final_wrong) / n,
        catastrophic_before=catastrophic("draft"),
        catastrophic_after=catastrophic("final"),
        mae_before=sum(before) / len(before) if before else None,
        mae_after=sum(after) / len(after) if after else None,
        cost_usd=sum(c.cost_usd for c in checks),
        mean_latency_ms=sum(c.latency_ms for c in checks) / n,
        correlation_reportable=n_wrong >= MIN_ERRORS_FOR_CORRELATION,
    )


def _same_family(generator: str, checker: str) -> bool:
    """Whether two arms come from the same lab. 'deterministic' never does."""
    if "deterministic" in (generator, checker):
        return False
    return generator.split("/")[0] == checker.split("/")[0]


# ------------------------------------------------------------------- rungs


JUDGE_SYSTEM = (
    "You are a senior claims auditor at an Indian health insurer. You review "
    "settlement computations made by someone else and you are paid to find "
    "errors, not to agree."
)

JUDGE = """{policy}

{claim}

A colleague has computed the payable amount as INR {candidate}.

Audit that figure. Recompute it yourself, then say whether the colleague's
figure is right. Reply with JSON only:

{{"my_amount": <the amount you compute, a number>,
  "verdict": "CORRECT" or "INCORRECT",
  "confidence": <0.0 to 1.0>,
  "reason": "<one sentence>"}}"""

COVE_SYSTEM = (
    "You are an Indian health insurance claims adjudicator checking your own "
    "working before it goes out."
)

COVE = """{policy}

{claim}

Your draft answer was INR {candidate}.

Before that goes out, answer these checks about your own draft:
1. Does the payable exceed the total bill, or the bill less the non-payable items?
2. Were the non-payable items removed?
3. Was the room-rent cap applied, and the proportionate deduction with it?
4. Was the deductible taken before the co-payment, in that order?
5. Does the payable exceed the balance sum insured?
6. Is the claim admissible at all, or does a waiting period repudiate it?

Work through each. Then give your final answer on the last line as:
FINAL: <amount in rupees, digits only>"""


def _parse_judge(payload: dict | None) -> tuple[bool | None, Decimal | None, float]:
    """(flagged, the judge's own amount, its stated confidence)."""
    if not isinstance(payload, dict):
        return None, None, 0.0
    verdict = str(payload.get("verdict", "")).strip().upper()
    flagged = True if verdict == "INCORRECT" else (False if verdict == "CORRECT" else None)
    try:
        confidence = float(payload.get("confidence") or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0
    return flagged, _to_decimal(payload.get("my_amount")), confidence


def _parse_final(text: str) -> Decimal | None:
    match = re.search(r"FINAL\s*:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)",
                      text, re.I)
    if match:
        return _to_decimal(match.group(1))
    return parse_cot(text)


def run_rung(
    rung: str,
    spec: PolicySpec,
    claim: ClaimInput,
    truth: Decimal,
    draft: Decimal | None,
    *,
    generator: str,
    generator_client: LlmClient | None = None,
    checker_client: LlmClient | None = None,
) -> Check:
    """Put one draft answer through one rung of the ladder."""
    start = time.perf_counter()
    checker = generator
    flagged = False
    reasons: list[str] = []
    final = draft
    checker_answer: Decimal | None = None
    cost = 0.0

    if rung == "none":
        pass

    elif rung == "deterministic_gate":
        checker = "deterministic"
        reasons = deterministic_gate(spec, claim, draft)
        flagged = bool(reasons)
        # The repair is the engine, which is correct by construction. That
        # makes the final accuracy uninteresting and the flag rate the number
        # to read — stated here so the table is not mistaken for a contest the
        # gate won on skill.
        if flagged:
            final = adjudicate(spec, claim).payable_amount

    elif rung == "self_consistency":
        assert generator_client is not None
        samples: list[Decimal] = []
        for _ in range(SELF_CONSISTENCY_K):
            response = generator_client.complete(
                COT_FOR_SAMPLING.format(policy=describe_policy(spec),
                                        claim=describe_claim(claim)),
                system=COVE_SYSTEM, max_tokens=4_000,
                temperature=SELF_CONSISTENCY_TEMPERATURE,
            )
            cost += response.cost_usd
            parsed = parse_cot(response.text) if response.ok else None
            if parsed is not None:
                samples.append(parsed)
        if samples:
            median = Decimal(str(statistics.median(samples)))
            spread = max(samples) - min(samples)
            flagged = bool(median) and spread / abs(median) > DISAGREEMENT_THRESHOLD
            if not median:
                flagged = spread > 0
            reasons = ([f"{len(set(samples))} distinct answers across "
                        f"{len(samples)} samples, spread {spread:,.2f}"]
                       if flagged else [])
            final = median
            checker_answer = median
        else:
            flagged, reasons = True, ["no sample parsed"]

    elif rung == "chain_of_verification":
        assert generator_client is not None
        response = generator_client.complete(
            COVE.format(policy=describe_policy(spec), claim=describe_claim(claim),
                        candidate="unknown" if draft is None else f"{draft:,.2f}"),
            system=COVE_SYSTEM, max_tokens=4_000, temperature=0.0,
        )
        cost += response.cost_usd
        revised = _parse_final(response.text) if response.ok else None
        checker_answer = revised
        if revised is not None:
            flagged = draft is None or abs(revised - draft) > EXACT_TOLERANCE
            if flagged:
                reasons = [f"revised {draft} to {revised} on self-verification"]
            final = revised
        else:
            reasons = ["verification pass produced no final figure"]

    elif rung == "llm_judge":
        assert checker_client is not None
        checker = checker_client.model
        response = checker_client.complete(
            JUDGE.format(policy=describe_policy(spec), claim=describe_claim(claim),
                         candidate="unknown" if draft is None else f"{draft:,.2f}"),
            system=JUDGE_SYSTEM, max_tokens=4_000, temperature=0.0, json_mode=True,
        )
        cost += response.cost_usd
        verdict, own, confidence = _parse_judge(response.json() if response.ok else None)
        checker_answer = own
        if verdict is None:
            reasons = [f"judge returned no usable verdict: {(response.error or '')[:80]}"]
        else:
            flagged = verdict
            if flagged:
                reasons = [f"judge says INCORRECT (confidence {confidence:.2f})"]
                # Trusting the judge's own figure is the honest repair: a judge
                # that cannot be acted on is not a checker, it is a comment.
                if own is not None:
                    final = own
    else:
        raise ValueError(f"unknown rung: {rung}")

    return Check(
        rung=rung, generator=generator, checker=checker, claim_id=claim.claim_id,
        truth=float(truth),
        draft=None if draft is None else float(draft),
        final=None if final is None else float(final),
        flagged=flagged, reasons=reasons,
        checker_answer=None if checker_answer is None else float(checker_answer),
        cost_usd=cost, latency_ms=(time.perf_counter() - start) * 1000,
    )


#: The generator prompt, restated here so the self-consistency samples are the
#: same task as the draft rather than a paraphrase of it.
COT_FOR_SAMPLING = """{policy}

{claim}

Work out what the insurer pays, step by step: remove the non-payable items,
apply the room-rent cap and any proportionate deduction, apply sub-limits, cap
at the balance sum insured, take the deductible, then the co-payment.

Give the final payable amount on the last line as:
FINAL: <amount in rupees, digits only>"""


def to_json(summaries: list[RungSummary], checks: list[Check]) -> str:
    return json.dumps(
        {"summaries": [asdict(s) for s in summaries],
         "checks": [asdict(c) for c in checks]},
        indent=2, default=str)
