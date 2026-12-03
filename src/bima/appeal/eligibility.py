"""V2 — can this complaint go to the Ombudsman yet, and on what rule.

Deterministic. No model is consulted, because every input is a date, an amount
or a category, and the Rules are a decision procedure. The output is one status
plus a finding per precondition, each carrying the rule number it applies, so
the screen and the letter can cite rather than assert.

**The three statuses that are not "no".** A checker that answers only yes or no
is nearly useless here, because most users arrive too early rather than too
late:

- `not_yet` — the insurer still has time to reply under rule 14(3)(a)(ii). The
  answer includes the date the door opens, which is the single most useful fact
  a waiting user can be given.
- `out_of_time` — past the one-year window of rule 14(3)(b), but rule 14(4)
  expressly empowers the Ombudsman to condone delay. Reporting this as
  "ineligible" would be wrong in law and would talk a user out of a remedy
  they may still have.
- `eligible_capped` — admissible, but the compensation is limited by rule 17(3)
  proviso (ii).

**A reading that differs from most secondary sources.** Press and explainer
coverage of the November 2023 amendment says the Ombudsman "can admit
complaints of up to fifty lakh rupees". The Rules do not say that. The fifty
lakh figure sits in rule 17(3), which constrains what the Ombudsman may
*award*: "not award compensation exceeding rupees fifty lakhs". Nothing in
rule 13 or rule 14 makes a larger claim inadmissible. So a dispute above the
ceiling is treated here as admissible with a capped recovery, and the user is
told the cap and the rule. If that reading is ever shown to be wrong, the fix
is one branch in `_ceiling`, and the quote it is based on is in
`rules.QUOTES["17(3)"]`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from . import rules

#: What the insurer did with the written representation. "none" means nothing
#: has come back yet, which is the case rule 14(3)(a)(ii) is written for.
REPLY_STATES = ("rejected", "unsatisfactory", "none")

#: Where else the same subject matter is or has been, for rule 14(5).
ELSEWHERE_STATES = ("none", "court", "consumer_forum", "arbitrator")


class FactsError(ValueError):
    """An input that is not a value the Rules recognise."""


@dataclass(frozen=True)
class Finding:
    """One precondition, the rule it comes from, and what the facts did to it.

    `passed` is tri-state on purpose: None means "not determinable from the
    facts given", which is different from "failed" and must never be shown as
    a refusal.
    """

    rule: str
    requirement: str
    passed: bool | None
    detail: str


@dataclass(frozen=True)
class Eligibility:
    status: str
    headline: str
    findings: tuple[Finding, ...]
    #: The date the Ombudsman could first take the complaint under rule
    #: 14(3)(a)(ii): one month after a representation the insurer has not
    #: answered. Set whenever that is the route (the future date while the
    #: status is `not_yet`, a past one after), because the 14(3)(b)(iii)
    #: finding states it as the day the one-year clock starts. None when
    #: the insurer replied, or nothing has been sent yet.
    open_from: date | None = None
    #: Set when the status is `out_of_time`: the deadline that was missed.
    deadline_was: date | None = None
    #: The last day the complaint may be filed under rule 14(3)(b), set
    #: whenever it is computable — not only when it has passed.
    #:
    #: Published as a field rather than left in a finding's prose because the
    #: letter quotes the findings, and a date that exists only inside a
    #: sentence cannot be registered as a fact. The fact lock then flagged the
    #: template's own limitation date as unverifiable, which is exactly the
    #: right complaint about the wrong thing.
    filing_deadline: date | None = None
    #: Set when the award ceiling bites.
    capped_at_inr: int | None = None
    source: dict = field(default_factory=lambda: dict(rules.SOURCE))

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "headline": self.headline,
            "findings": [
                {"rule": f.rule, "requirement": f.requirement,
                 "passed": f.passed, "detail": f.detail}
                for f in self.findings
            ],
            "open_from": self.open_from.isoformat() if self.open_from else None,
            "filing_deadline": (self.filing_deadline.isoformat()
                                if self.filing_deadline else None),
            "deadline_was": (self.deadline_was.isoformat()
                             if self.deadline_was else None),
            "capped_at_inr": self.capped_at_inr,
            "asymmetries": [{"rule": r, "note": n}
                            for r, n in rules.ASYMMETRIES],
            "source": self.source,
        }


@dataclass(frozen=True)
class AppealFacts:
    """Everything the Rules need, and nothing else.

    `filing_on` is explicit rather than `date.today()` so the checker is
    testable and reproducible: a known-answer test that silently depends on the
    day it runs is a test that will fail in six months for no reason.
    """

    ground: str
    policy_capacity: str
    disputed_amount_inr: Decimal
    filing_on: date
    representation_sent_on: date | None = None
    insurer_reply: str = "none"
    reply_received_on: date | None = None
    elsewhere: str = "none"

    def __post_init__(self) -> None:
        if self.insurer_reply not in REPLY_STATES:
            raise FactsError(
                f"insurer_reply must be one of {REPLY_STATES}, "
                f"got {self.insurer_reply!r}")
        if self.elsewhere not in ELSEWHERE_STATES:
            raise FactsError(
                f"elsewhere must be one of {ELSEWHERE_STATES}, "
                f"got {self.elsewhere!r}")
        if self.disputed_amount_inr < 0:
            raise FactsError("disputed_amount_inr cannot be negative")
        # A reply cannot have been received before the representation was sent,
        # and a reply state that claims a reply needs a date to run the
        # one-year window from. Both are user-entry mistakes, not edge cases.
        if self.insurer_reply in ("rejected", "unsatisfactory"):
            if self.reply_received_on is None:
                raise FactsError(
                    f"insurer_reply={self.insurer_reply!r} needs "
                    "reply_received_on: rule 14(3)(b) runs the one-year "
                    "window from the date the decision was received")
            if (self.representation_sent_on
                    and self.reply_received_on < self.representation_sent_on):
                raise FactsError(
                    "reply_received_on is before representation_sent_on")


# ----------------------------------------------------------------------


def _scope(facts: AppealFacts) -> Finding:
    ok = facts.policy_capacity in rules.POLICY_SCOPE
    return Finding(
        rule="3",
        requirement="the policy is personal lines, group, sole "
                    "proprietorship or micro enterprise",
        passed=ok,
        detail=(rules.POLICY_SCOPE[facts.policy_capacity] if ok else
                f"{facts.policy_capacity!r} is not one of "
                f"{sorted(rules.POLICY_SCOPE)}; rule 3 limits the Ombudsman "
                f"to those four capacities, so commercial cover held by a "
                f"company larger than a micro enterprise is outside it"))


def _ground(facts: AppealFacts) -> Finding:
    ok = facts.ground in rules.GROUNDS
    return Finding(
        rule="13(1)",
        requirement="the complaint is on one of the grounds in rule 13(1)",
        passed=ok,
        detail=(rules.GROUNDS[facts.ground] if ok else
                f"{facts.ground!r} is not a listed ground; the grounds are "
                f"{sorted(rules.GROUNDS)}"))


def _representation(facts: AppealFacts) -> Finding:
    """Rule 14(3)(a): the insurer must have been asked first."""
    if facts.representation_sent_on is None:
        return Finding(
            rule="14(3)(a)",
            requirement="a written representation was made to the insurer",
            passed=False,
            detail="No representation recorded. Rule 14(3)(a) makes this a "
                   "precondition, so the first step is a written complaint to "
                   "the insurer's grievance cell — which is also what the "
                   "grievance letter in this tool is for. Nothing is lost: "
                   "the one-year clock in rule 14(3)(b) starts from the "
                   "insurer's reply, or from one month after this letter.")
    if facts.insurer_reply == "rejected":
        return Finding(
            rule="14(3)(a)(i)",
            requirement="the insurer rejected the representation",
            passed=True,
            detail=f"Rejected, received {facts.reply_received_on}.")
    if facts.insurer_reply == "unsatisfactory":
        return Finding(
            rule="14(3)(a)(iii)",
            requirement="the complainant is not satisfied with the reply",
            passed=True,
            detail=f"Reply received {facts.reply_received_on} and not "
                   f"accepted. The rule puts this on the complainant's own "
                   f"assessment; no one else has to agree that the reply was "
                   f"inadequate.")
    waited = (facts.filing_on - facts.representation_sent_on).days
    ok = waited >= rules.INSURER_REPLY_WAIT_DAYS
    return Finding(
        rule="14(3)(a)(ii)",
        requirement="one month has passed with no reply from the insurer",
        passed=ok,
        detail=(f"Representation sent {facts.representation_sent_on}, "
                f"{waited} days ago." if ok else
                f"Representation sent {facts.representation_sent_on}, only "
                f"{waited} of the {rules.INSURER_REPLY_WAIT_DAYS} days have "
                f"passed."))


def _trigger_date(facts: AppealFacts) -> tuple[date, str] | tuple[None, str]:
    """The date the one-year window of rule 14(3)(b) runs from."""
    if facts.insurer_reply == "rejected":
        return facts.reply_received_on, "14(3)(b)(i)"
    if facts.insurer_reply == "unsatisfactory":
        return facts.reply_received_on, "14(3)(b)(ii)"
    if facts.representation_sent_on is None:
        return None, "14(3)(b)"
    return (facts.representation_sent_on
            + timedelta(days=rules.INSURER_REPLY_WAIT_DAYS)), "14(3)(b)(iii)"


def _in_time(facts: AppealFacts) -> tuple[Finding, date | None]:
    trigger, clause = _trigger_date(facts)
    if trigger is None:
        return Finding(
            rule=clause,
            requirement="the complaint is made within one year of the trigger",
            passed=None,
            detail="Not determinable until a representation has been made; "
                   "the clock has not started.",
        ), None
    deadline = trigger + timedelta(days=rules.FILING_WINDOW_DAYS)
    ok = facts.filing_on <= deadline
    left = (deadline - facts.filing_on).days
    return Finding(
        rule=clause,
        requirement="the complaint is made within one year of the trigger",
        passed=ok,
        detail=(f"Clock starts {trigger}, so the last day is {deadline} "
                f"({left} days left)." if ok else
                f"Clock started {trigger}, the one-year window closed "
                f"{deadline}, which was {-left} days ago. Rule 14(4) lets the "
                f"Ombudsman condone delay for recorded reasons, so this is "
                f"worth filing with an explanation rather than abandoning."),
    ), deadline


def _not_elsewhere(facts: AppealFacts) -> Finding:
    ok = facts.elsewhere == "none"
    return Finding(
        rule="14(5)",
        requirement="no court, consumer forum or arbitrator is seized of the "
                    "same subject matter",
        passed=ok,
        detail=("Nothing pending or disposed of elsewhere." if ok else
                f"Proceedings {facts.elsewhere!r} on the same subject matter "
                f"make the complaint not maintainable. Note the direction of "
                f"this rule: it bars the Ombudsman once another forum is "
                f"seized, but approaching the Ombudsman first does not bar "
                f"the other forums."))


def _ceiling(facts: AppealFacts) -> tuple[Finding, int | None]:
    over = facts.disputed_amount_inr > rules.AWARD_CEILING_INR
    return Finding(
        rule="17(3)",
        requirement="compensation sought is within the Ombudsman's award "
                    "ceiling",
        passed=not over,
        detail=(f"Disputed amount is within the ceiling of "
                f"Rs {rules.AWARD_CEILING_INR:,}." if not over else
                f"Disputed amount Rs {facts.disputed_amount_inr:,} exceeds the "
                f"ceiling of Rs {rules.AWARD_CEILING_INR:,} set by rule 17(3) "
                f"proviso (ii). The ceiling caps what may be *awarded*; "
                f"nothing in rule 13 or 14 makes the complaint inadmissible, "
                f"so it can still be filed, with recovery here limited to the "
                f"ceiling."),
    ), (rules.AWARD_CEILING_INR if over else None)


# ----------------------------------------------------------------------


def check(facts: AppealFacts) -> Eligibility:
    """Apply rules 3, 13(1), 14(3), 14(5) and 17(3) in order."""
    scope, ground = _scope(facts), _ground(facts)
    representation = _representation(facts)
    in_time, deadline = _in_time(facts)
    elsewhere = _not_elsewhere(facts)
    ceiling, capped = _ceiling(facts)
    findings = (scope, ground, representation, in_time, elsewhere, ceiling)
    # Under 14(3)(a)(ii) the Ombudsman's door opens one month after a
    # representation the insurer has not answered, and 14(3)(b)(iii) starts
    # the one-year clock on that same day, so the in-time finding states it.
    # It is reported in every status, not only while waiting (`not_yet`):
    # the letter quotes the findings, and every date it quotes must reach the
    # fact sheet (letters.uncovered_dates). 3 Dec 2026: with "no reply" and
    # the month passed, the date was stated but not registered, and the
    # Ombudsman letter was refused.
    opens = (facts.representation_sent_on
             + timedelta(days=rules.INSURER_REPLY_WAIT_DAYS)
             if facts.representation_sent_on is not None
             and facts.insurer_reply not in ("rejected", "unsatisfactory")
             else None)
    derived = {"filing_deadline": deadline, "open_from": opens}

    # Hard bars first: these are not curable by waiting or explaining.
    for bar, why in ((scope, "the policy is outside rule 3"),
                     (ground, "the complaint is not on a rule 13(1) ground"),
                     (elsewhere, "rule 14(5) bars it")):
        if bar.passed is False:
            return Eligibility(status="barred",
                               headline=f"Not maintainable: {why}.",
                               findings=findings, capped_at_inr=capped,
                               **derived)

    if representation.passed is False and facts.representation_sent_on is None:
        return Eligibility(
            status="representation_first",
            headline="Write to the insurer's grievance cell first; the "
                     "Ombudsman cannot take this until you have.",
            findings=findings, capped_at_inr=capped, **derived)

    if representation.passed is False:
        # Waiting out rule 14(3)(a)(ii). Give the date, not a refusal.
        return Eligibility(
            status="not_yet",
            headline=f"Not yet: the insurer has until {opens} to reply. "
                     f"If a reply arrives and you are not satisfied with it, "
                     f"you can file immediately without waiting.",
            findings=findings, capped_at_inr=capped, **derived)

    if in_time.passed is False:
        return Eligibility(
            status="out_of_time",
            headline="Past the one-year window, but rule 14(4) lets the "
                     "Ombudsman condone delay for recorded reasons. File with "
                     "an explanation of the delay.",
            findings=findings, deadline_was=deadline, capped_at_inr=capped,
            **derived)

    if capped is not None:
        return Eligibility(
            status="eligible_capped",
            headline=f"Eligible. Note that rule 17(3) caps any award at "
                     f"Rs {rules.AWARD_CEILING_INR:,}, which is less than the "
                     f"amount in dispute.",
            findings=findings, capped_at_inr=capped, **derived)

    return Eligibility(
        status="eligible",
        headline="Eligible to file with the Insurance Ombudsman.",
        findings=findings, **derived)
