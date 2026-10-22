"""Known-answer tests for the Ombudsman eligibility checker.

Each case names the rule it exercises. The expected answers were derived from
the rule text in `src/bima/appeal/rules.py`, which quotes the consolidated
Rules, and not from the implementation — so a test that disagrees with the code
is a question about which one read the rule correctly, which is the only kind
of disagreement worth having here.

Dates are fixed, never `date.today()`: a known-answer test whose answer depends
on the day it runs will fail in six months for no reason, and the failure will
look like a bug in the checker.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.appeal import rules
from bima.appeal.eligibility import AppealFacts, FactsError, check

#: A short-paid hospital claim, which is the product's central case.
BASE = {
    "ground": "repudiation",
    "policy_capacity": "personal",
    "disputed_amount_inr": Decimal("148275"),
    "filing_on": date(2026, 10, 22),
}


def facts(**over) -> AppealFacts:
    return AppealFacts(**{**BASE, **over})


def finding(result, rule_prefix: str):
    """The first finding whose rule starts with `rule_prefix`."""
    for f in result.findings:
        if f.rule.startswith(rule_prefix):
            return f
    raise AssertionError(f"no finding for rule {rule_prefix}: "
                         f"{[f.rule for f in result.findings]}")


# -- rule 14(3)(a): the insurer must be asked first --------------------


def test_no_representation_is_not_a_refusal():
    """Rule 14(3)(a) is a precondition, so the answer is 'do this first'."""
    r = check(facts())
    assert r.status == "representation_first"
    assert finding(r, "14(3)(a)").passed is False
    # The one-year clock cannot have started, so being in time is not
    # determinable rather than failed.
    assert finding(r, "14(3)(b)").passed is None


def test_rejection_opens_the_door_immediately():
    """14(3)(a)(i): a rejection needs no waiting period."""
    r = check(facts(representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "eligible"
    assert finding(r, "14(3)(a)(i)").passed is True


def test_unsatisfactory_reply_also_opens_it_immediately():
    """14(3)(a)(iii) is on the complainant's own assessment."""
    r = check(facts(representation_sent_on=date(2026, 9, 1),
                    insurer_reply="unsatisfactory",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "eligible"
    assert finding(r, "14(3)(a)(iii)").passed is True


def test_silence_before_one_month_is_not_yet_with_a_date():
    """14(3)(a)(ii): 29 days of silence is not enough, and the user is told
    exactly when it will be."""
    sent = date(2026, 10, 1)                      # 21 days before filing_on
    r = check(facts(representation_sent_on=sent))
    assert r.status == "not_yet"
    assert r.open_from == date(2026, 10, 31)      # sent + 30 days
    assert "2026-10-31" in r.headline


def test_silence_at_exactly_thirty_days_qualifies():
    """The rule says "within a period of one month after"; day 30 is past it."""
    r = check(facts(representation_sent_on=date(2026, 9, 22)))
    assert (BASE["filing_on"] - date(2026, 9, 22)).days == 30
    assert r.status == "eligible"
    assert finding(r, "14(3)(a)(ii)").passed is True


def test_one_day_short_of_thirty_is_not_yet():
    r = check(facts(representation_sent_on=date(2026, 9, 23)))
    assert (BASE["filing_on"] - date(2026, 9, 23)).days == 29
    assert r.status == "not_yet"


# -- rule 14(3)(b): one year, and rule 14(4) condonation ---------------


def test_inside_the_one_year_window():
    r = check(facts(representation_sent_on=date(2025, 11, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2025, 11, 15),
                    filing_on=date(2026, 10, 22)))
    assert r.status == "eligible"
    f = finding(r, "14(3)(b)(i)")
    assert f.passed is True
    assert "2026-11-15" in f.detail           # the last day

def test_the_last_day_of_the_window_still_qualifies():
    r = check(facts(representation_sent_on=date(2025, 10, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2025, 10, 22),
                    filing_on=date(2026, 10, 22)))
    assert (date(2026, 10, 22) - date(2025, 10, 22)).days == 365
    assert r.status == "eligible"


def test_past_the_window_is_out_of_time_not_barred():
    """Rule 14(4) expressly allows condonation, so 'ineligible' would be wrong
    in law and would talk the user out of a live remedy."""
    r = check(facts(representation_sent_on=date(2025, 1, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2025, 1, 10),
                    filing_on=date(2026, 10, 22)))
    assert r.status == "out_of_time"
    assert r.deadline_was == date(2026, 1, 10)
    assert "14(4)" in r.headline or "condone" in r.headline.lower()


def test_silence_runs_the_window_from_one_month_after_sending():
    """14(3)(b)(iii): the clock starts at sent + 30 days, not at sending."""
    # sent + 30d = 2025-10-01 is the trigger, + 365d = 2026-10-01 the last day.
    sent = date(2025, 9, 1)
    on_time = check(facts(representation_sent_on=sent,
                          filing_on=date(2026, 10, 1)))
    assert finding(on_time, "14(3)(b)(iii)").passed is True
    assert on_time.status == "eligible"

    one_day_late = check(facts(representation_sent_on=sent,
                               filing_on=date(2026, 10, 2)))
    assert one_day_late.status == "out_of_time"
    assert one_day_late.deadline_was == date(2026, 10, 1)

    # Running the window from the date of *sending* would put the last day at
    # 2026-09-01 and call a 2026-09-15 filing late. It is not: the trigger in
    # 14(3)(b)(iii) is one month after sending, which is what the split
    # between (i), (ii) and (iii) exists to get right.
    assert check(facts(representation_sent_on=sent,
                       filing_on=date(2026, 9, 15))).status == "eligible"


# -- rule 14(5): another forum bars it ---------------------------------


@pytest.mark.parametrize("where", ["court", "consumer_forum", "arbitrator"])
def test_proceedings_elsewhere_bar_the_complaint(where):
    r = check(facts(representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10),
                    elsewhere=where))
    assert r.status == "barred"
    assert finding(r, "14(5)").passed is False


def test_the_bar_is_one_directional_and_said_so():
    """Rule 14(5) bars the Ombudsman once another forum is seized; it does not
    bar the other forums if the Ombudsman goes first. A user deciding where to
    start needs that asymmetry, so it is in the payload."""
    r = check(facts(representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    notes = {n["rule"]: n["note"] for n in r.as_dict()["asymmetries"]}
    assert "14(5)" in notes
    assert "17(8)" in notes          # the award binds the insurer, not you


# -- rule 17(3): the ceiling caps the award, it does not bar the claim --


def test_above_the_ceiling_is_capped_not_rejected():
    """Secondary sources describe the fifty lakh figure as an admissibility
    limit. Rule 17(3) puts it on what may be awarded, and rules 13 and 14 say
    nothing about the size of the claim."""
    r = check(facts(disputed_amount_inr=Decimal("6000000"),
                    representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "eligible_capped"
    assert r.capped_at_inr == rules.AWARD_CEILING_INR == 50_00_000
    assert finding(r, "17(3)").passed is False


def test_exactly_at_the_ceiling_is_not_capped():
    r = check(facts(disputed_amount_inr=Decimal("5000000"),
                    representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "eligible"
    assert r.capped_at_inr is None


# -- rules 3 and 13(1): scope and grounds ------------------------------


def test_commercial_cover_is_outside_rule_3():
    r = check(facts(policy_capacity="private_limited_company",
                    representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "barred"
    assert finding(r, "3").passed is False


@pytest.mark.parametrize("capacity", sorted(rules.POLICY_SCOPE))
def test_every_capacity_the_rules_name_is_in_scope(capacity):
    r = check(facts(policy_capacity=capacity,
                    representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "eligible"


def test_a_short_payment_is_a_partial_repudiation():
    """The mapping the product depends on: a user paid *something* usually
    believes the Ombudsman is not for them. Rule 13(1)(b) covers "any partial
    or total repudiation"."""
    assert rules.SHORT_PAYMENT_GROUND in rules.GROUNDS
    assert "partial" in rules.GROUNDS[rules.SHORT_PAYMENT_GROUND]


def test_an_unlisted_ground_is_barred():
    r = check(facts(ground="agent_was_rude",
                    representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.status == "barred"
    assert finding(r, "13(1)").passed is False


# -- input validation --------------------------------------------------


def test_a_reply_state_needs_a_reply_date():
    """Without it the one-year window of 14(3)(b) has nothing to run from, and
    defaulting it would invent a limitation date."""
    with pytest.raises(FactsError, match="reply_received_on"):
        facts(representation_sent_on=date(2026, 9, 1),
              insurer_reply="rejected")


def test_a_reply_cannot_precede_the_representation():
    with pytest.raises(FactsError, match="before"):
        facts(representation_sent_on=date(2026, 9, 10),
              insurer_reply="rejected",
              reply_received_on=date(2026, 9, 1))


def test_unknown_states_are_refused_rather_than_guessed():
    with pytest.raises(FactsError, match="insurer_reply"):
        facts(insurer_reply="maybe")
    with pytest.raises(FactsError, match="elsewhere"):
        facts(elsewhere="high_court")


def test_negative_dispute_is_refused():
    with pytest.raises(FactsError, match="negative"):
        facts(disputed_amount_inr=Decimal("-1"))


# -- provenance --------------------------------------------------------


def test_the_ceiling_is_attributed_to_the_right_amendment():
    """The fifty lakh figure is commonly reported as a 2021 change. The
    consolidated text's footnote attributes it to G.S.R. 828(E) of
    9 November 2023, and this project cites instruments, not recollections."""
    assert rules.SOURCE["amendments_cited"]["G.S.R. 828(E)"] == "2023-11-09"
    assert rules.SOURCE["amendments_cited"]["G.S.R. 147(E)"] == "2021-03-02"
    assert rules.SOURCE["url"].startswith("https://cioins.co.in/")
    assert rules.SOURCE["retrieved"] == "2026-10-22"


def test_every_finding_carries_a_rule_number():
    r = check(facts(representation_sent_on=date(2026, 9, 1),
                    insurer_reply="rejected",
                    reply_received_on=date(2026, 9, 10)))
    assert r.findings
    for f in r.findings:
        assert f.rule and f.rule[0].isdigit(), f
        assert f.detail
