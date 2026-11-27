"""``simulate``: the claims engine on the household's basket, one policy at a time.

Every rupee comes from ``bima.engine.claims.adjudicate``, on the parsed policy
with the user's sum insured written over it (``personal.policy.effective_spec``,
A2's single entry point for personal values). Rules (ADVISOR.md 2 and 7):

* each claim is adjudicated on its own, with the whole sum insured available
  and no bonus;
* it is admitted in the policy's fifth year (start + 48 months), so every
  waiting period is served, except a planned delivery with a date, admitted
  on that date;
* the member's age at the claim is the age today plus the whole years since
  the start (age-based co-pays);
* nothing is pre-existing and nothing is an accident.

A policy's numbers depend on that policy and the basket only, never on the
other policies in the list (a metamorphic test checks it).

A6 ("My policies") runs the same basket on policies a household already holds
and needs four keyword options, each defaulting to the advisor's behaviour
above (``tests/test_advisor_simulate_options.py``):

* ``admit_on``: admit every claim on this date instead of the fifth year (a
  planned delivery with a date keeps its date);
* ``ages_at``: the date the members' ages are given at (default ``start``);
  the age at a claim is that age plus the whole years from it to admission;
* ``sum_insured_already_used`` and ``exclusion_exceptions``: passed to the
  engine's ``ClaimInput`` unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from ..engine.claims import adjudicate
from ..household.basket import Basket, BasketClaim
from ..personal.estimate import add_months
from ..personal.policy import PersonalPolicy, effective_spec, from_user
from ..schemas.claim import ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import PolicySpec

FIFTH_YEAR_MONTHS = 48


@dataclass
class ClaimRun:
    claim: BasketClaim
    admission: date
    age_at_claim: int
    bill: Decimal
    policy_pays: Decimal
    you_pay: Decimal
    outcome: str
    grounds: list[str]
    steps: list[dict]
    warnings: list[str]

    def as_dict(self) -> dict:
        return {"key": self.claim.rule.key, "name": self.claim.rule.name,
                "member_index": self.claim.member_index,
                "admission_date": self.admission.isoformat(),
                "age_at_claim": self.age_at_claim, "bill": float(self.bill),
                "policy_pays": float(self.policy_pays), "you_pay": float(self.you_pay),
                "outcome": self.outcome, "repudiated": bool(self.grounds),
                "grounds": self.grounds, "steps": self.steps, "warnings": self.warnings}


@dataclass
class PolicyRun:
    doc_id: str
    claims: list[ClaimRun] = field(default_factory=list)

    @property
    def total_you_pay(self) -> Decimal:
        return sum((c.you_pay for c in self.claims), Decimal(0))

    @property
    def total_bill(self) -> Decimal:
        return sum((c.bill for c in self.claims), Decimal(0))


def _years(start: date, on: date) -> int:
    y = on.year - start.year
    if (on.month, on.day) < (start.month, start.day):
        y -= 1
    return max(y, 0)


def admission_for(claim: BasketClaim, start: date, planned: date | None,
                  admit_on: date | None = None) -> date:
    if claim.rule.is_maternity and planned is not None:
        return planned
    if admit_on is not None:
        return admit_on
    return add_months(start, FIFTH_YEAR_MONTHS)


def engine_spec(spec: PolicySpec, sum_insured: Decimal) -> PolicySpec:
    return effective_spec(PersonalPolicy(spec=spec, sum_insured=from_user(sum_insured)))


def simulate(spec: PolicySpec, basket: Basket, *, sum_insured: Decimal, start: date,
             planned_delivery: date | None = None, admit_on: date | None = None,
             ages_at: date | None = None,
             sum_insured_already_used: Decimal = Decimal(0),
             exclusion_exceptions: tuple[str, ...] = ()) -> PolicyRun:
    eff = engine_spec(spec, sum_insured)
    run = PolicyRun(spec.doc_id)
    for i, c in enumerate(basket.claims):
        admission = admission_for(c, start, planned_delivery, admit_on)
        age = c.member.age + _years(ages_at or start, admission)
        lines = [ClaimLine(line_id=f"L{j:03d}", description=label, head=ChargeHead(head),
                           amount=amount) for j, (head, label, amount) in enumerate(c.lines)]
        claim = ClaimInput(
            claim_id=f"basket-{i}-{c.rule.key}", policy_inception=start,
            admission_date=admission,
            discharge_date=admission + timedelta(days=c.rule.days),
            lines=lines, room_rate_charged=c.room_rate,
            room_category_occupied="Room at the hospital you would use",
            insured_age=min(age, 120), diagnosis=c.rule.diagnosis,
            is_pre_existing=False, is_accident=False,
            sum_insured_already_used=sum_insured_already_used,
            exclusion_exceptions=list(exclusion_exceptions))
        adj = adjudicate(eff, claim)
        bill, pays = adj.gross_amount, adj.payable_amount
        run.claims.append(ClaimRun(
            c, admission, age, bill, pays, bill - pays, adj.outcome.value,
            list(adj.repudiation_grounds),
            [{"label": s.label, "amount": float(s.amount), "clause_id": s.clause_id,
              "page": s.page, "rule": s.rule_id, "because": s.explanation}
             for s in adj.steps if s.amount != 0],
            list(adj.warnings)))
    return run
