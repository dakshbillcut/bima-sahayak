"""The app's voice calls are charged to the shared ledger, or not made.

Against the fake Sarvam of ``test_api_voice``; the ledger is the per-test
file the suite's conftest points ``BIMA_SPEND_LEDGER`` at.
"""
from __future__ import annotations

import json
import os
import urllib.error
from decimal import Decimal
from pathlib import Path

import pytest

import bima.llm.budget as budget
from bima.api import voice

from .test_api_voice import online, sarvam  # noqa: F401  (fixtures)


def events() -> list[dict]:
    path = Path(os.environ["BIMA_SPEND_LEDGER"])
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def test_prices_are_the_documented_ones():
    # 30 s at Rs 0.49/min = Rs 0.245 = $0.0030625 -> 0.003063; 200 chars at
    # Rs 2/1000 = Rs 0.40 = $0.005.
    assert voice.stt_cost_usd() == Decimal("0.003063")
    assert voice.tts_cost_usd(200) == Decimal("0.005000")


def test_speech_to_text_reserves_then_settles_on_a1(sarvam):  # noqa: F811
    sarvam.reply = {"transcript": "is cataract covered", "language_code": "en-IN"}
    assert voice.transcribe(b"a", "en-IN").available
    ev = events()
    assert [e["event"] for e in ev] == ["reserve", "settle"]
    assert {e["task"] for e in ev} == {"A1_advisor"}
    assert ev[0]["model"] == "saaras:v4" and ev[0]["id"] == ev[1]["id"]
    assert Decimal(ev[1]["cost_usd"]) == voice.stt_cost_usd()


def test_read_aloud_settles_at_the_characters_sent(sarvam):  # noqa: F811
    sarvam.reply = {"audios": ["UklGRg=="]}
    s = voice.speak("x" * 200, "en")
    assert s.available and s.chars == 200
    settle = events()[-1]
    assert settle["event"] == "settle" and settle["model"] == "bulbul:v4-flash"
    assert Decimal(settle["cost_usd"]) == Decimal("0.005000")
    assert "200 chars" in settle["note"]


def test_a_failed_call_is_still_charged(sarvam):  # noqa: F811
    sarvam.error = urllib.error.URLError("down")
    assert not voice.transcribe(b"a").available
    settle = events()[-1]
    assert settle["event"] == "settle" and "failed" in settle["note"]


def test_no_shared_ledger_means_no_call(sarvam, monkeypatch):  # noqa: F811
    monkeypatch.delenv("BIMA_SPEND_LEDGER")
    monkeypatch.setattr(budget, "_from_dotenv", lambda key: None)
    t = voice.transcribe(b"a")
    s = voice.speak("hello", "en")
    assert not t.available and "BIMA_SPEND_LEDGER" in t.reason
    assert not s.available and "BIMA_SPEND_LEDGER" in s.reason
    assert sarvam.requests == []


def test_a_spent_cap_means_no_call(sarvam, monkeypatch):  # noqa: F811
    monkeypatch.setitem(budget.CAPS, "A1_advisor", Decimal("0.001"))
    t = voice.transcribe(b"a")
    assert not t.available and "cap" in t.reason
    assert sarvam.requests == [] and events() == []


@pytest.mark.parametrize("path", ["scripts/voice_sarvam_transcribe.py"])
def test_the_paid_voice_script_asks_for_the_shared_ledger(path):
    root = Path(__file__).resolve().parents[1]
    text = (root / path).read_text(encoding="utf-8")
    assert "shared_ledger()" in text and "Ledger()" not in text
