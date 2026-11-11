"""Every call through the ledgered client is reserved, settled and capped."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.llm.budget import Ledger
from bima.llm.ledgered import ledgered_client
from bima.models.llm import LlmClient, LlmResponse, Usage


def _client(cls, monkeypatch, response):
    monkeypatch.setattr(LlmClient, "complete", lambda self, *a, **k: response)
    c = object.__new__(cls)          # skip __init__: no key, no network
    c.model, c.usage, c.max_retries = "anthropic/claude-haiku-4.5", Usage(), 1
    return c


@pytest.fixture
def ledger(tmp_path):
    # Own caps: these tests are about the client, not the plan's cap table
    # (R5 was closed when the November plan replaced the October caps).
    return Ledger(tmp_path / "spend.jsonl", caps={"R5": Decimal("14")},
                  total_cap=Decimal("14"))


def test_actual_cost_is_settled(ledger, monkeypatch):
    cls = ledgered_client("R5", ledger=ledger)
    ok = LlmResponse(text="42", model="m", cost_usd=0.0031, prompt_tokens=10,
                     completion_tokens=2)
    out = _client(cls, monkeypatch, ok).complete("prompt", max_tokens=500)
    assert out.text == "42"
    s = ledger.summary().tasks["R5"]
    assert s.settled == Decimal("0.0031") and s.reserved == 0 and s.calls == 1


def test_http_error_is_not_billed(ledger, monkeypatch):
    cls = ledgered_client("R5", ledger=ledger)
    bad = LlmResponse(text="", model="m", error="HTTP 402: Insufficient credits")
    _client(cls, monkeypatch, bad).complete("prompt", max_tokens=500)
    assert ledger.summary().tasks["R5"].settled == 0


def test_unknown_failure_is_charged_at_estimate(ledger, monkeypatch):
    cls = ledgered_client("R5", ledger=ledger)
    lost = LlmResponse(text="", model="m", error="ReadTimeout: timed out")
    _client(cls, monkeypatch, lost).complete("x" * 3000, max_tokens=1000)
    # 1,000 input tokens at $1/M + 1,000 output at $5/M
    assert ledger.summary().tasks["R5"].settled == Decimal("0.006")


def test_refusal_comes_back_as_a_failed_response_not_an_exception(tmp_path, monkeypatch):
    tiny = Ledger(tmp_path / "s.jsonl", caps={"R5": Decimal("0.001")},
                  total_cap=Decimal("0.001"))
    cls = ledgered_client("R5", ledger=tiny)
    called = []
    monkeypatch.setattr(LlmClient, "complete",
                        lambda self, *a, **k: called.append(1) or LlmResponse(text="x", model="m"))
    c = object.__new__(cls)
    c.model, c.usage, c.max_retries = "anthropic/claude-haiku-4.5", Usage(), 1
    out = c.complete("x" * 30000, max_tokens=8000)
    assert out.error.startswith("refused by spend ledger")
    assert called == []                       # never sent
    assert tiny.summary().tasks["R5"].settled == 0
