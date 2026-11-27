"""C7: the two letter faults the owner's reading of 30 model letters found.

1. **The co-payment share of a disputed amount called "unexplained".** When the
   policy's co-payment applies to the balance, a disputed deduction of Rs X
   costs the policyholder only X x (1 - c): the insurer would have taken its
   c% co-payment on it anyway. The fact sheet used to note the gap between
   the itemised total and the shortfall as "not explained by an itemised
   deduction", and 8 of the 30 letters asked the insurer to explain a sum that
   was simply the co-payment (owner's C7 notes, L01, L04, L08, L22-L24, L28,
   L29).
2. **The product's own calculation called "the insurer's own engine trace".**
   The amount payable is this tool's reading of the policy; the insurer has
   never seen it. Letters called it "the insurer's own engine trace", "your
   engine" or "the trace" (L01, L04, L05, L09, L14, L17).

The fixes: the fact sheet reconciles the co-payment and says when nothing is
left unexplained; the prompt says what the payable figure is; and a
deterministic check (``bima.appeal.argument``) rejects either fault, so the
drafter regenerates or falls back to the template.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.appeal import argument, factlock, letters
from bima.appeal.eligibility import AppealFacts, check
from bima.appeal.factsheet import build

DATES = {"admission": date(2024, 8, 21), "discharge": date(2024, 8, 24),
         "settlement": date(2024, 9, 3)}

#: Scenario S18 of the 450-letter run (letter L01 in C7): the engine applies a
#: 10% co-payment; the insurer also took a proportionate deduction of 7,635
#: the policy does not support. Shortfall 6,871.50 = 7,635 x 0.9.
COPAY_TRACE = {
    "claim_id": "bill", "outcome": "partially_payable", "gross": 104170.0,
    "admissible": 99170.0, "payable": 89253.0, "total_deducted": 14917.0,
    "steps": [
        {"label": "Non-payable items", "amount": 5000.0, "running_total": 99170.0,
         "clause_id": "IRDAI/HLT/REG/CIR/193/07/2020 Annexure I",
         "rule": "non_payable_items", "because": "Items disallowed"},
        {"label": "Co-pay (10%)", "amount": 9917.0, "running_total": 89253.0,
         "clause_id": "co_pay", "rule": "co_pay",
         "because": "10% co-payment applied on the balance (always)"},
    ],
}
PROP = {"label": "Proportionate deduction on associated expenses", "amount": 7635,
        "because": "the policy as parsed has no clause allowing a proportionate deduction"}


def _sheet(trace=COPAY_TRACE, paid=82381.5, items=(PROP,)):
    return build(trace, insurer="Star Health", policy_no="P/C1/2026",
                 sum_insured=750000, insurer_paid=paid, dates=DATES,
                 disputed_items=list(items))


def _elig(sheet):
    return check(AppealFacts(
        ground="repudiation", policy_capacity="personal",
        disputed_amount_inr=sheet.disputed, filing_on=date(2024, 9, 8),
        representation_sent_on=None, insurer_reply="none", reply_received_on=None))


# -- the fact sheet reconciles the co-payment ---------------------------------


def test_a_shortfall_that_is_the_disputed_items_after_co_pay_is_not_called_unexplained():
    s = _sheet()
    assert s.disputed == Decimal("6871.5")
    assert s.copay_rate == Decimal("10")
    assert s.copay_share == Decimal("763.50")
    assert s.unexplained_remainder == Decimal("0")
    assert not any("not explained" in n for n in s.notes)
    note = " ".join(s.notes)
    assert "co-payment" in note and "763.50" in note and "nothing" in note.lower()
    assert "co-payment" in s.allowed_amounts[Decimal("763.50")]


def test_a_real_remainder_is_measured_after_the_co_pay():
    """S44 (L15): the owner's note: the unexplained part is nearer 2,429 than
    1,297.94, because the disputed 11,312.50 costs only 10,181.25 after the
    co-payment."""
    s = _sheet(paid="76642.56", items=[dict(PROP, amount=11312.5)])
    assert s.unexplained_remainder == Decimal("2429.19")
    assert Decimal("2429.19") in s.allowed_amounts
    assert any("2,429.19" in n for n in s.notes)


def test_a_disputed_co_pay_item_keeps_the_plain_difference():
    """When the dispute is about the co-payment itself (S20, L02), the items
    are not scaled: the owner confirmed 4,090.20 really is unexplained."""
    item = {"label": "Co pay 20%", "amount": 10995.96, "because": "the policy supports 10%"}
    s = _sheet(paid="74166.84", items=[item])
    assert s.copay_share is None
    assert s.unexplained_remainder == Decimal("4090.20")
    assert any("not explained by an itemised deduction" in n for n in s.notes)


def test_without_a_co_pay_the_sheet_is_unchanged():
    trace = dict(COPAY_TRACE, steps=COPAY_TRACE["steps"][:1], payable=99170.0)
    s = _sheet(trace=trace, paid=99170 - 9000, items=[dict(PROP, amount=7635)])
    assert s.copay_rate is None and s.copay_share is None
    assert any("not explained by an itemised deduction" in n for n in s.notes)


def test_the_payable_figure_is_not_labelled_as_an_engine_trace():
    s = _sheet()
    assert all("engine" not in label for label in s.allowed_amounts.values())


# -- the deterministic check ---------------------------------------------------


@pytest.mark.parametrize("text", [
    # L01, verbatim shape
    "The shortfall of Rs 6,871.50 is Rs 763.50 less than the disputed Rs 7,635.00; "
    "this unexplained Rs 763.50 must also be paid or explained.",
    "Please explain the remaining Rs 763.50, which has not been accounted for.",
    "There is a discrepancy of Rs 763.50 that the settlement does not explain.",
])
def test_the_co_pay_share_called_unexplained_is_caught(text):
    found = argument.check(text, _sheet())
    assert [v.kind for v in found] == ["copay_unexplained"]


@pytest.mark.parametrize("text", [
    "The difference of Rs 763.50 is my 10% co-payment on the disputed deduction, which I accept.",
    "You deducted Rs 7,635.00 without explanation; the policy has no such clause.",
    "I request payment of Rs 6,871.50.",
])
def test_a_correct_mention_is_not_caught(text):
    assert argument.check(text, _sheet()) == []


def test_a_genuine_remainder_may_be_called_unexplained():
    s = _sheet(paid="76642.56", items=[dict(PROP, amount=11312.5)])
    text = "A further Rs 2,429.19 of the shortfall is unexplained; please itemise it."
    assert argument.check(text, s) == []


@pytest.mark.parametrize("text, kind", [
    ("According to the insurer's own engine trace, the amount payable is Rs 89,253.", "engine_as_insurer"),
    ("Your engine assessed the admissible amount at Rs 89,253.", "engine_as_insurer"),
    ("The insurer's own calculation trace describes the co-payment as 10%.", "engine_as_insurer"),
    ("The trace shows the amount payable is Rs 89,253.", "engine_named"),
    ("As calculated by the engine, Rs 89,253 is payable.", "engine_named"),
])
def test_the_products_calculation_given_to_the_insurer_is_caught(text, kind):
    assert [v.kind for v in argument.check(text, _sheet())] == [kind]


def test_the_payable_stated_on_the_policy_terms_passes():
    text = ("On the terms of the policy the amount payable is Rs 89,253. You settled "
            "Rs 82,381.50. I request the shortfall of Rs 6,871.50.")
    assert argument.check(text, _sheet()) == []


@pytest.mark.parametrize("kind", ["grievance", "ombudsman"])
def test_the_templates_pass_the_argument_check(kind):
    s = _sheet()
    e = _elig(s)
    text = (letters.grievance_template(s) if kind == "grievance"
            else letters.ombudsman_template(s, e))
    assert argument.check(text, s) == []


# -- the drafter uses it -------------------------------------------------------


class _Stub:
    def __init__(self, *texts):
        self.texts, self.prompts = list(texts), []

    def complete(self, prompt, **kw):
        self.prompts.append((prompt, kw.get("system", "")))

        class R:
            error = None
            model = "stub"
        r = R()
        r.text = self.texts.pop(0)
        return r


def test_a_draft_with_either_fault_is_regenerated_and_the_first_finding_kept():
    s = _sheet()
    bad = ("The insurer's own engine trace gives Rs 89,253. An unexplained Rs 763.50 "
           "remains. " + letters.DISCLAIMER)
    good = ("On the terms of the policy Rs 89,253 is payable; I request Rs 6,871.50. "
            + letters.DISCLAIMER)
    client = _Stub(bad, good)
    d = letters.draft(s, _elig(s), "grievance", client=client)
    assert d.source == "model" and d.attempts == 2
    assert {v["kind"] for v in d.violations_before} == {"engine_as_insurer", "copay_unexplained"}
    retry = client.prompts[1][0]
    assert "copay_unexplained" in retry and "engine_as_insurer" in retry


def test_two_faulty_drafts_fall_back_to_the_template():
    s = _sheet()
    bad = "Your engine says Rs 89,253. " + letters.DISCLAIMER
    d = letters.draft(s, _elig(s), "grievance", client=_Stub(bad, bad))
    assert d.source == "template_after_failure"


def test_the_prompt_says_what_the_payable_figure_is():
    s = _sheet()
    client = _Stub("On the terms of the policy Rs 89,253 is payable. " + letters.DISCLAIMER)
    letters.draft(s, _elig(s), "grievance", client=client)
    prompt, system = client.prompts[0]
    both = (prompt + system).lower()
    assert "never seen" in both and "insurer" in both
    assert "co-payment" in both


# -- the lock: a rule called a clause (C7 Part 2, R03) -------------------------


def test_a_rule_of_the_ombudsman_rules_called_a_clause_is_checked_as_a_rule():
    """The owner: "'clause 13(1)(b) of the Insurance Ombudsman Rules' is the
    correct provision; the check took it for a policy clause" (R03)."""
    s = _sheet()
    ok = "This falls under clause 13(1)(b) of the Insurance Ombudsman Rules, 2017."
    assert factlock.verify(ok, s, extra_rules=("13(1)(b)",)) == []
    bad = "This falls under clause 25(1) of the Insurance Ombudsman Rules, 2017."
    found = factlock.verify(bad, s, extra_rules=("13(1)(b)",))
    assert [v.kind for v in found] == ["rule"]


def test_the_engines_total_deducted_is_not_labelled_as_the_insurers():
    """L05, L16: "the insurer deducted a total of 14,300" was the policy's own
    conceded deductions, not the insurer's."""
    label = _sheet().allowed_amounts[Decimal("14917")]
    assert "policy supports" in label and "not what the insurer deducted" in label


def test_without_a_sheet_only_the_engine_check_runs():
    assert [v.kind for v in argument.check("Your engine says so. An unexplained Rs 763.50.", None)] \
        == ["engine_as_insurer"]
