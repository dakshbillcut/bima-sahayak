"""L8(a): the live model client for appeal letters, with the template as fallback.

No test here touches the network: the client's ``post`` is injected, and the
ledger is a temporary file.
"""
from __future__ import annotations

import json
import urllib.error
from datetime import date

import pytest

from bima.appeal import letters, live
from bima.appeal.eligibility import AppealFacts, check
from bima.appeal.factsheet import build
from bima.llm.budget import Ledger

from .test_appeal_factlock import PRECEDENTS, TRACE

GOOD = ("On the terms of the policy the amount payable is Rs 1,48,275. You settled "
        "Rs 96,000. I request Rs 52,275. " + letters.DISCLAIMER)


def _message(text: str) -> dict:
    return {"id": "msg_test", "model": "claude-haiku-5-5", "stop_reason": "end_turn",
            "content": [{"type": "text", "text": text}],
            "usage": {"input_tokens": 3000, "output_tokens": 2500}}


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "spend.jsonl")


@pytest.fixture
def sheet():
    return build(TRACE, insurer="Acme Health Insurance", policy_no="501-6114703",
                 sum_insured=500000, insurer_paid=96000,
                 dates={"admission": date(2026, 8, 11), "discharge": date(2026, 8, 17),
                        "settlement": date(2026, 9, 2)},
                 precedents=PRECEDENTS, rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"))


@pytest.fixture
def elig(sheet):
    return check(AppealFacts(
        ground="repudiation", policy_capacity="personal", disputed_amount_inr=sheet.disputed,
        filing_on=date(2026, 9, 8), representation_sent_on=None, insurer_reply="none",
        reply_received_on=None))


def _client(tmp_path, ledger, post, **kw):
    return live.LetterClient(model="claude-haiku-5-5", ledger=ledger,
                             cache_dir=tmp_path / "cache", post=post, api_key="test-key", **kw)


def _events(ledger):
    return [json.loads(x) for x in ledger.path.read_text(encoding="utf-8").splitlines()]


def test_a_call_is_reserved_settled_and_cached(tmp_path, ledger):
    calls = []

    def post(body, timeout, key):
        calls.append(body)
        return _message(GOOD)

    c = _client(tmp_path, ledger, post)
    r = c.complete("prompt", system="sys", max_tokens=16000)
    assert r.error is None and r.text == GOOD
    ev = _events(ledger)
    assert [e["event"] for e in ev] == ["reserve", "settle"]
    assert ev[0]["task"] == live.TASK == "A4A5_claims" and ev[0]["track"] == "A"
    assert float(ev[1]["cost_usd"]) == pytest.approx((3000 * 0.10 + 2500 * 0.50) / 1e6)
    # The same request again is served from the cache: no call, no ledger line.
    r2 = c.complete("prompt", system="sys", max_tokens=16000)
    assert r2.text == GOOD and len(calls) == 1 and len(_events(ledger)) == 2
    assert calls[0]["model"] == "claude-haiku-5-5" and calls[0]["max_tokens"] == 16000


def test_an_http_error_is_a_failed_response_settled_at_zero(tmp_path, ledger):
    def post(body, timeout, key):
        raise urllib.error.HTTPError("u", 400, "bad", {}, None)

    r = _client(tmp_path, ledger, post, retries=0).complete("p", system="s", max_tokens=100)
    assert r.error and "HTTP 400" in r.error
    assert _events(ledger)[-1]["cost_usd"] == "0"


def test_a_ledger_refusal_never_calls(tmp_path):
    tight = Ledger(tmp_path / "spend.jsonl", caps={"A4A5_claims": 0})

    def post(body, timeout, key):
        raise AssertionError("must not be called")

    r = _client(tmp_path, tight, post).complete("p", system="s", max_tokens=100)
    assert r.error and "ledger" in r.error


def test_no_key_means_no_call(tmp_path, ledger):
    c = live.LetterClient(model="claude-haiku-5-5", ledger=ledger, cache_dir=tmp_path / "c",
                          post=lambda b, t, k: _message(GOOD), api_key="")
    r = c.complete("p", system="s", max_tokens=100)
    assert r.error and "key" in r.error and not ledger.path.exists()


def test_the_drafter_uses_the_live_client_and_falls_back_on_failure(tmp_path, ledger, sheet, elig):
    ok = _client(tmp_path, ledger, lambda b, t, k: _message(GOOD))
    d = letters.draft(sheet, elig, "grievance", client=ok, model=ok.model)
    assert d.source == "model" and d.model == "claude-haiku-5-5"

    def down(body, timeout, key):
        raise urllib.error.URLError("offline")

    bad = _client(tmp_path / "x", ledger, down, retries=0)
    d = letters.draft(sheet, elig, "grievance", client=bad, model=bad.model)
    assert d.source == "template_after_failure" and d.text == letters.grievance_template(sheet)


def test_the_api_builds_the_live_client_only_online_with_a_key(monkeypatch):
    from bima.api import appeal as api
    from bima.api.settings import Settings

    monkeypatch.setattr(api, "SETTINGS", Settings(mode="online", anthropic_key="k"))
    client, model = api._model_client()
    assert isinstance(client, live.LetterClient) and model == live.DEFAULT_MODEL
    monkeypatch.setattr(api, "SETTINGS", Settings(mode="online", anthropic_key=""))
    client, _ = api._model_client()
    assert not isinstance(client, live.LetterClient)


def test_offline_the_api_still_serves_the_template(monkeypatch):
    from bima.api import appeal as api
    from bima.api.settings import Settings

    monkeypatch.setattr(api, "SETTINGS", Settings(mode="offline", anthropic_key="k"))

    def boom(*a, **k):
        raise AssertionError("no model client offline")

    monkeypatch.setattr(api, "_model_client", boom)
    out = api.letter(dict(_offline_request(), use_model=True))
    assert out["offline"] is True and out["letter"]["source"] == "template"


def _offline_request() -> dict:
    """The request `scripts/make_fixtures.py` records for `appeal_letter.json`."""
    return {
        "policy": {"sum_insured": 500000, "room_cap_pct": 2, "copay_pct": 0, "deductible": 0,
                   "proportionate": True, "exclude_consumables": True,
                   "insurer": "Demo General Insurance", "policy_number": "DGI/2024/99887"},
        "claim": {"lines": [
            {"description": "Room rent, 6 days", "head": "room", "amount": 108000},
            {"description": "Surgery", "head": "procedure", "amount": 120000},
            {"description": "Consumables", "head": "consumables", "amount": 24000}],
            "room_charged_per_day": 18000, "admission_date": "2026-08-11",
            "discharge_date": "2026-08-17"},
        "insurer_paid": 96000, "insurer": "Demo General Insurance",
        "policy_no": "DGI/2024/99887", "settlement": "2026-09-02",
        "representation_sent": "2026-09-10", "insurer_reply": "rejected",
        "reply_received": "2026-09-20", "filing_on": "2026-10-22", "kind": "grievance"}
