"""The gold-doubt guard added to the A1 v3 generator after the post hoc audit
(``make_a1_v3_sets.gold_doubts``; ``reports/A1_advisor.md`` 6.8), and the
audit's own helpers. Hand-made specs and strings; the v3 sets are untouched."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import audit_a1_v3_fields as audit  # noqa: E402
import make_a1_step5_sets as s5  # noqa: E402
import make_a1_v3_sets as v3  # noqa: E402

DAYS60 = {"kind": "period_days", "value": "60"}
MONTHS24 = {"kind": "period_months", "value": "24"}


def _post(quote: str) -> dict:
    return {"post_hospitalisation_days": {"value": 60, "evidence": [
        {"doc_id": "x", "page": 7, "quote": quote}]}}


def _specific(applies_to: list[str]) -> dict:
    return {"waiting_periods": {"value": [
        {"kind": "specific_disease", "months": 24, "applies_to": applies_to,
         "exclusion_code": "Excl02"}], "evidence": [
        {"doc_id": "x", "page": 3, "clause_id": "Excl02",
         "quote": "listed conditions shall be excluded until the expiry of 24 months"}]}}


def test_several_plan_figures_in_the_cited_clause_are_a_doubt():
    spec = _post("expenses for a period up to 60 days for the PREMIUM Plan, 90 days for "
                 "the ELITE Plan")
    assert v3.gold_doubts(spec, "post_hospitalisation", DAYS60) == ["plan_dependent"]


def test_one_figure_or_another_fields_figure_is_no_doubt():
    assert v3.gold_doubts(_post("up to 60 days from the date of discharge"),
                          "post_hospitalisation", DAYS60) == []
    # pre- and post- in one clause, no plan word: the gold is post's figure
    assert v3.gold_doubts(_post("30 days prior to hospitalisation. Post-Hospitalisation: "
                                "up to 60 days from discharge"),
                          "post_hospitalisation", DAYS60) == []


def test_a_named_condition_must_be_on_the_policys_list():
    q = "Gallbladder surgery: how long before this plan pays for it?"
    assert v3.gold_doubts(_specific(["hernia", "cataract"]), "waiting_specific", MONTHS24,
                          q) == ["condition_not_listed"]
    assert v3.gold_doubts(_specific(["hernia", "gall bladder"]), "waiting_specific",
                          MONTHS24, q) == []
    assert v3.gold_doubts(_specific([]), "waiting_specific", MONTHS24, q) == [
        "condition_list_not_read"]
    # a generic wording names no condition
    assert v3.gold_doubts(_specific([]), "waiting_specific", MONTHS24,
                          "Tell me the wait for the policy's list of named ailments.") == []


@pytest.mark.skipif(not s5.LINES.exists(), reason="needs the parsed policy specs")
def test_a_guarded_build_has_no_doubtful_item_and_v3_is_unchanged():
    body = v3.build(drop_doubtful=True)
    field = [x for x in body["items"] if x.get("field")]
    assert len(field) == 250
    assert not [x["id"] for x in field if v3.gold_doubts(
        s5.load(x["doc_id"]), x["field"], x["gold"], x["question"])]
    # the default build is still the hash-locked v3 set. The set's engine figures
    # were computed in the stage order of the time (sum-insured cap first); since
    # the owner's wording-order decision of 28 Nov that order must be asked for.
    # Under the wording order one complete scenario item (v3sx129) would differ.
    import eval_a1_v2 as runner
    from bima.engine.claims import stage_order
    with stage_order("cap_first"):
        items = v3.build()["items"]
    assert s5.sha256(items) == runner.V3_SHA["a1_explainer_questions.json"]


def test_audit_scorer_form_check_ignores_section_numbers():
    # "Section 2" is not 24 months written in years
    assert audit.stated_other_form("The clause returned (Section 2) is a definition.",
                                   MONTHS24) == []
    # four weeks is 28 days: states_gold does not take it for 1 month, and
    # neither does this check (28 is not 1, 30 or 1/12)
    assert audit.stated_other_form("after 4 weeks", {"kind": "period_months",
                                                     "value": "1"}) == []
    assert audit.stated_other_form("a 2 % co-pay", {"kind": "amount", "value": "2"}) == [
        "percent:2 (2 %)"]


def test_audit_reads_declines_the_abstain_pattern_misses():
    assert audit.declines_unread("I can't help with platinum prices. Bima Sahayak only "
                                 "builds a household profile.")
    assert not audit.declines_unread("The policy does not say anything about this.")
    assert not audit.declines_unread("The room rent limit is Rs 5,000 a day.")


def test_audit_corrected_grade_takes_any_plan_figure():
    x = {"id": "v3fi100", "set": "field", "gold": DAYS60}
    row = {"text": "Post-discharge expenses are paid for 90 days.", "source": "model",
           "answer": None}
    g = audit.grade(x, row, "claude-haiku-5-5")
    assert g["correct"] is False
    assert audit.grade_corrected(x, row, "claude-haiku-5-5", g)["correct"] is True
    assert audit.grade_corrected({"id": "v3fi002", "set": "field", "gold": MONTHS24}, row,
                                 "claude-haiku-5-5", g) is None
