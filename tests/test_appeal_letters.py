"""Tests for the letter drafting layer.

The first test is the one that matters: the template must pass the fact lock.
If it does not, the fallback is not a fallback — a draft that fails the check
would be replaced by another draft that also fails it, and the user would be
handed a letter with a fabricated figure by a system whose whole purpose is to
prevent that.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.appeal import factlock, factsheet, letters, rules
from bima.appeal.eligibility import AppealFacts, check
from bima.appeal.factsheet import build

from .test_appeal_factlock import PRECEDENTS, TRACE


@pytest.fixture
def sheet():
    return build(TRACE, insurer="Acme Health Insurance",
                 policy_no="501-6114703", sum_insured=500000,
                 insurer_paid=96000,
                 dates={"admission": date(2026, 8, 11),
                        "discharge": date(2026, 8, 17),
                        "settlement": date(2026, 9, 2),
                        "representation_sent": date(2026, 9, 10),
                        "reply_received": date(2026, 9, 20)},
                 precedents=PRECEDENTS,
                 rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"))


@pytest.fixture
def elig():
    return check(AppealFacts(
        ground="repudiation", policy_capacity="personal",
        disputed_amount_inr=Decimal("52275"), filing_on=date(2026, 10, 22),
        representation_sent_on=date(2026, 9, 10), insurer_reply="rejected",
        reply_received_on=date(2026, 9, 20)))


# -- the templates must pass their own check ---------------------------


def test_the_grievance_template_passes_the_fact_lock(sheet):
    text = letters.grievance_template(sheet)
    extra = ("13(1)(b)", "14(3)(a)")
    v = factlock.verify(text, sheet, extra_rules=extra)
    assert v == [], [x.as_dict() for x in v]


def test_the_ombudsman_template_passes_the_fact_lock(sheet, elig):
    # The checker derives a limitation date under rule 14(3)(b); the letter is
    # entitled to state it, so the sheet has to carry it.
    sheet = factsheet.with_dates(sheet, filing_deadline=elig.filing_deadline)
    text = letters.ombudsman_template(sheet, elig)
    extra = tuple(f.rule for f in elig.findings) + ("13(1)(b)", "17(7)")
    v = factlock.verify(text, sheet, extra_rules=extra)
    assert v == [], [x.as_dict() for x in v]


def test_the_ombudsman_letter_has_every_content_rule_14_2_requires(sheet, elig):
    text = letters.ombudsman_template(sheet, elig)
    assert letters._missing_required(text, sheet) == ()
    # Each requirement is named in the module that sourced it.
    assert len(rules.REQUIRED_CONTENTS) == 5


def test_no_letter_claims_to_be_a_prescribed_form(sheet, elig):
    """These Rules contain no form, so a letter must not imply one."""
    assert rules.HAS_PRESCRIBED_FORM is False
    for text in (letters.grievance_template(sheet),
                 letters.ombudsman_template(sheet, elig)):
        low = text.lower()
        assert "form vi" not in low
        assert "annexure a" not in low


def test_every_letter_carries_the_disclaimer(sheet, elig):
    for text in (letters.grievance_template(sheet),
                 letters.ombudsman_template(sheet, elig)):
        assert letters.DISCLAIMER in text
        assert "not legal advice" in text


# -- Indian grouping ---------------------------------------------------


@pytest.mark.parametrize("value,expected", [
    (Decimal("148275"), "1,48,275"),
    (Decimal("500000"), "5,00,000"),
    (Decimal("5000000"), "50,00,000"),
    (Decimal("999"), "999"),
    (Decimal("1000"), "1,000"),
    (Decimal("52275"), "52,275"),
    (Decimal("10000000"), "1,00,00,000"),
])
def test_money_uses_indian_grouping(value, expected):
    assert letters._money(value) == expected


def test_grouped_figures_still_normalise_back_to_the_same_value():
    """Presentation must not change the fact: the lock deletes separators, so
    the grouped string has to normalise to the number it came from."""
    for raw in ("148275", "500000", "5000000", "52275"):
        shown = letters._money(Decimal(raw))
        assert factlock.normalise_amount(shown) == Decimal(raw)


# -- fallback behaviour ------------------------------------------------


class _StubClient:
    """Returns canned texts in order, so the retry path can be tested without
    a key or a network."""

    def __init__(self, *texts, error=None):
        self.texts = list(texts)
        self.error = error
        self.calls = 0

    def complete(self, prompt, **kw):
        self.calls += 1

        class R:
            pass
        r = R()
        r.error = self.error
        r.model = "stub"
        r.text = self.texts.pop(0) if self.texts else ""
        return r


def test_no_client_means_template(sheet, elig):
    d = letters.draft(sheet, elig, "grievance")
    assert d.source == "template"
    assert d.text == letters.grievance_template(sheet)


def test_a_clean_model_draft_is_used(sheet, elig):
    good = ("Dear Sir, the amount payable is Rs 1,48,275 and you paid "
            "Rs 96,000, so Rs 52,275 is due. " + letters.DISCLAIMER)
    client = _StubClient(good)
    d = letters.draft(sheet, elig, "grievance", client=client)
    assert d.source == "model"
    assert d.attempts == 1
    assert d.violations_before == ()
    assert client.calls == 1


def test_a_dirty_draft_is_regenerated_once(sheet, elig):
    dirty = "The amount payable is Rs 1,84,275."
    clean = "The amount payable is Rs 1,48,275. " + letters.DISCLAIMER
    client = _StubClient(dirty, clean)
    d = letters.draft(sheet, elig, "grievance", client=client)
    assert d.source == "model"
    assert d.attempts == 2
    assert client.calls == 2
    # The first attempt's violations survive, because that is the measurement.
    assert len(d.violations_before) == 1
    assert d.violations_before[0]["normalised"] == "184275"


def test_two_failures_fall_back_to_the_template(sheet, elig):
    client = _StubClient("Pay Rs 1,84,275.", "Pay Rs 1,84,999.")
    d = letters.draft(sheet, elig, "grievance", client=client)
    assert d.source == "template_after_failure"
    assert d.text == letters.grievance_template(sheet)
    assert d.violations_before and d.violations_after
    assert any("failed the fact check twice" in n for n in d.notes)


def test_the_pre_check_rate_is_not_overwritten_by_the_retry(sheet, elig):
    """The post-check rate is zero by construction, since a failing letter is
    never sent. Reporting it as the result would be a tautology."""
    client = _StubClient("Pay Rs 9,99,999.",
                         "Pay Rs 52,275. " + letters.DISCLAIMER)
    d = letters.draft(sheet, elig, "grievance", client=client)
    assert d.violations_before, "the finding was discarded"
    assert d.violations_after == ()


def test_a_model_error_falls_back_without_pretending_to_have_drafted(sheet, elig):
    client = _StubClient("", error="HTTP 429: rate limited")
    d = letters.draft(sheet, elig, "grievance", client=client)
    assert d.source == "template_after_failure"
    assert any("429" in n for n in d.notes)


def test_an_unknown_kind_is_refused(sheet, elig):
    with pytest.raises(ValueError, match="kind must be"):
        letters.draft(sheet, elig, "appeal_to_supreme_court")


def test_the_retry_prompt_carries_the_fact_sheet(sheet, elig):
    """Each call is single-turn: the retry is a fresh request. Asking the
    model to correct figures "using only the fact sheet" without sending the
    sheet left it nothing to correct them against (found 16 Nov 2026)."""
    seen = []

    class Recording(_StubClient):
        def complete(self, prompt, **kw):
            seen.append(prompt)
            return super().complete(prompt, **kw)

    client = Recording("The amount payable is Rs 1,84,275.",
                       "The amount payable is Rs 1,48,275. " + letters.DISCLAIMER)
    letters.draft(sheet, elig, "grievance", client=client)
    retry = seen[1]
    assert '"engine_payable": 148275' in retry.replace(".0,", ",")
    assert "Eligibility assessment" in retry
    assert "1,84,275" in retry           # the rejected draft is still quoted
    assert letters.DISCLAIMER in retry   # and the closing line still required


def test_what_the_eligibility_result_tells_the_model_may_be_repeated(sheet, elig):
    """The model is given the eligibility result, including the Rules'
    retrieval date and the rule references in each finding's detail
    ("4(1)(h) an insurance policy taken ... in an individual capacity"). A
    letter repeating them is not inventing anything (found in the 450-letter
    run, 16 Nov 2026)."""
    from bima.appeal import rules
    checked, extra = letters.lock_inputs(sheet, elig)
    retrieved = rules.SOURCE["retrieved"]
    text = (f"The Rules (retrieved {retrieved}) apply; the policy was taken in an "
            f"individual capacity (rule 3; rule 4(1)(h)). " + letters.DISCLAIMER)
    assert factlock.verify(text, checked, extra_rules=extra) == []


def test_the_drafter_leaves_room_for_thinking():
    """The 450-letter run measured about 2,550 output tokens a call, thinking
    included; the old default of 2,000 would have cut letters off."""
    import inspect
    assert inspect.signature(letters.draft).parameters["max_tokens"].default == 16000
