"""Tests for the LLM client and the A2 CIS extraction arm.

No network. These cover the parsing and validation logic, which is where the
errors that would silently corrupt a result live — a reply that fails to parse
is counted as an extraction failure, and a reply that parses wrongly is worse
still because it reports a confident number.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.models.cis_extraction_llm import (
    EXTRA_SCORED,
    SCHEMA_FIELDS,
    SCORED,
    build_prompt,
    validate,
)
from bima.models.llm import MODELS, LlmResponse, Usage

# ------------------------------------------------------------ response parsing


def _resp(text: str) -> LlmResponse:
    return LlmResponse(text=text, model="test")


def test_plain_json_parses():
    assert _resp('{"a": 1}').json() == {"a": 1}


def test_fenced_json_parses():
    """Models wrap JSON in ```json fences often enough that failing on it
    would report a schema-validity rate that is really a formatting artefact."""
    assert _resp('```json\n{"a": 1}\n```').json() == {"a": 1}
    assert _resp('```\n{"a": 1}\n```').json() == {"a": 1}


def test_json_with_surrounding_prose_is_recovered():
    text = 'Here is the extraction:\n{"a": 1, "b": null}\nHope that helps.'
    assert _resp(text).json() == {"a": 1, "b": None}


def test_unparseable_reply_returns_none_rather_than_raising():
    assert _resp("I could not find that information.").json() is None
    assert _resp("").json() is None


def test_truncated_json_returns_none():
    """A reasoning model that exhausts its output budget returns half a
    document. That must read as a failure, not as a partial extraction."""
    assert _resp('{"a": 1, "b": ').json() is None


# ------------------------------------------------------------ schema validation


def _full_payload(**overrides) -> dict:
    payload = dict.fromkeys(SCHEMA_FIELDS)
    payload.update(overrides)
    return payload


def test_complete_payload_validates():
    valid, cleaned = validate(_full_payload(co_pay_percent=20))
    assert valid
    assert cleaned["co_pay_percent"] == 20


def test_missing_keys_fail_validation():
    valid, _ = validate({"co_pay_percent": 20})
    assert not valid


def test_non_dict_fails_validation():
    for payload in (None, [], "text", 42):
        valid, cleaned = validate(payload)
        assert not valid and cleaned == {}


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("5000", 5000),
        ("5,000", 5000),
        ("Rs. 5000", 5000),
        ("1.5", 1.5),
        ("not stated", None),
        ("N/A", None),
        ("", None),
    ],
)
def test_numeric_strings_are_coerced(raw, expected):
    """A model returning "5,000" has extracted the fact correctly; failing it
    would measure formatting rather than extraction."""
    valid, cleaned = validate(_full_payload(room_rent_amount=raw))
    assert valid
    assert cleaned["room_rent_amount"] == expected


def test_null_sentinels_become_none():
    for sentinel in ("null", "N/A", "NA", "not stated", "Not Stated", ""):
        _, cleaned = validate(_full_payload(day_care_covered=sentinel))
        assert cleaned["day_care_covered"] is None


def test_booleans_survive_untouched():
    _, cleaned = validate(_full_payload(day_care_covered=True, ayush_covered=False))
    assert cleaned["day_care_covered"] is True
    assert cleaned["ayush_covered"] is False


def test_non_numeric_string_in_a_numeric_field_becomes_none():
    """Better a null than a number invented from prose: a claim is computed
    from these."""
    _, cleaned = validate(_full_payload(ped_waiting_months="refer to schedule"))
    assert cleaned["ped_waiting_months"] is None


# ------------------------------------------------------------------- prompting


def test_prompt_contains_every_schema_field():
    prompt = build_prompt("SOME CIS TEXT")
    for key in SCHEMA_FIELDS:
        assert key in prompt
    assert "SOME CIS TEXT" in prompt


def test_prompt_truncation_keeps_the_head():
    """The mandated CIS table is at the front, so truncation must not take
    the beginning."""
    text = "HEAD" + ("x" * 100_000) + "TAIL"
    prompt = build_prompt(text, max_chars=1_000)
    assert "HEAD" in prompt
    assert "TAIL" not in prompt


def test_scored_fields_do_not_overlap_the_extras():
    """SCORED mirrors the regex baseline for a like-for-like comparison;
    EXTRA_SCORED is reported separately. Double-counting would inflate the
    headline number."""
    assert not set(SCORED) & set(EXTRA_SCORED)
    assert set(SCORED) <= set(SCHEMA_FIELDS)
    assert set(EXTRA_SCORED) <= set(SCHEMA_FIELDS)


# ----------------------------------------------------------------- bookkeeping


def test_usage_accumulates():
    u = Usage()
    u.add(100, 20, 0.001)
    u.add(200, 30, 0.002)
    assert u.calls == 2
    assert u.prompt_tokens == 300
    assert u.completion_tokens == 50
    assert u.cost_usd == pytest.approx(0.003)
    assert "2 calls" in u.format()


def test_default_model_is_not_the_reasoning_trap():
    """qwen3.7-flash is the cheapest per token and returns empty content,
    spending its whole budget on hidden reasoning. It must never be the
    default."""
    assert MODELS["cheap"] != MODELS["reasoning_trap"]
    assert "flash-lite" in MODELS["cheap"]


# ------------------------- an arm with no data must not look like a good arm


def test_summary_reports_no_data_rather_than_zero_error():
    """An arm that never parsed has no MAE, and zero is not a stand-in.

    The bug this pins: ``summarise`` returned 0.0 for mae, median and
    answer-spread when nothing parsed, and 1 for distinct answers. In the
    cross-provider run that put every OpenAI arm at MAE Rs 0 — the best value
    in the column — right beside a 100% catastrophic rate, and listed them as
    perfectly deterministic. All 36 calls per arm had returned empty text.
    """
    from bima.models.deduction_a1 import score, summarise

    truth = Decimal("100000")
    results = [score("llm_direct", f"C{i}", None, truth, error="no number parsed")
               for i in range(6)]
    s = summarise("llm_direct", results)

    assert s.parse_failure_rate == 1.0
    assert s.mae is None, "zero MAE would rank a failed arm as the most accurate"
    assert s.median_abs_error is None
    assert s.distinct_answers_max is None, "1 would read as 'deterministic'"
    assert s.answer_std_mean is None
    assert s.max_answer_spread is None


def test_summary_still_reports_numbers_when_some_answers_parsed():
    from bima.models.deduction_a1 import score, summarise

    truth = Decimal("100000")
    results = [
        score("llm_cot", "C1", Decimal("100000"), truth),
        score("llm_cot", "C1", Decimal("90000"), truth),
        score("llm_cot", "C2", None, truth, error="no number parsed"),
    ]
    s = summarise("llm_cot", results)

    assert s.parse_failure_rate == pytest.approx(1 / 3)
    assert s.mae == pytest.approx(5000.0)
    # Two different answers to the same claim at temperature 0 is the finding
    # the variance study exists to surface.
    assert s.distinct_answers_max == 2
    assert s.max_answer_spread == pytest.approx(10000.0)


def test_empty_content_after_billed_tokens_is_an_error_not_an_empty_answer():
    """The reasoning trap, named.

    A reasoning model can spend its whole output budget on hidden reasoning
    tokens and return empty content with finish_reason 'length', billing in
    full. Returned as a plain empty string it reads as "the model said
    nothing", and a whole provider arm scores 0% for what is really a
    max_tokens set too low. This asserts the shape the client must produce;
    the client builds it at the same point it records the usage.
    """
    resp = LlmResponse(
        text="", model="openai/gpt-5-nano", completion_tokens=1200,
        finish_reason="length",
        error="empty content after 1200 completion tokens "
              "(finish_reason='length'); the output budget was consumed by "
              "hidden reasoning tokens — raise max_tokens or use a "
              "non-reasoning model",
    )
    assert not resp.ok
    assert resp.finish_reason == "length"
    assert "reasoning" in resp.error

def test_usage_from_several_clients_adds_up_instead_of_replacing():
    """The cross-provider accounting bug, and it flattered the run 12x.

    A1 runs one LlmClient per provider, so there is one Usage per provider.
    The runner kept the last one in a variable instead of adding them up, and
    printed it as the run total: "144 calls, $0.0581" for a run that actually
    made 432 calls costing $0.6969. 144 and $0.0581 are exactly Google's
    share, and Google is both the cheapest of the three and third in the loop.

    The number was not absurd, which is why it survived a reading: 144 is a
    plausible call count for this experiment. It was simply one third of it.
    """
    from bima.models.llm import Usage

    anthropic = Usage(prompt_tokens=50_000, completion_tokens=40_000,
                      calls=144, cost_usd=0.6202)
    openai = Usage(prompt_tokens=48_000, completion_tokens=30_000,
                   calls=144, failures=130, cost_usd=0.0186)
    google = Usage(prompt_tokens=47_000, completion_tokens=38_000,
                   calls=144, cost_usd=0.0581)

    run = Usage()
    for client_usage in (anthropic, openai, google):
        run.merge(client_usage)

    assert run.calls == 432, "the run made three providers' worth of calls"
    assert run.cost_usd == pytest.approx(0.6969)
    assert run.failures == 130, "failures must survive the merge too"
    assert run.prompt_tokens == 145_000
    assert run.completion_tokens == 108_000
    assert run.cost_usd > google.cost_usd * 10, (
        "reporting the cheapest provider's share as the whole run understated "
        "this one by 12x"
    )


def test_merging_leaves_the_source_usage_untouched():
    """Merge must not mutate the client's own counter: the per-arm progress
    line reads it again after the merge, and a mutated source double-counts."""
    from bima.models.llm import Usage

    run, client = Usage(), Usage(calls=10, cost_usd=1.5)
    run.merge(client)
    run.merge(client)
    assert client.calls == 10
    assert client.cost_usd == pytest.approx(1.5)
    assert run.calls == 20

