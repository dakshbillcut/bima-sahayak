"""A4's default bill reader: Gemini 2.5 Flash-Lite on the image (B7), OCR + rules as fallback.

No test calls a model: the client is a fake that returns what a reply looks
like. What is tested is the choice of reader, the fallback and its reason,
and that the reply is read exactly as B7 scored it.
"""
from __future__ import annotations

import base64
import importlib.util
import io
import json
from pathlib import Path

import pytest

from bima.api.router import dispatch
from bima.bills import reader, vision
from bima.models.llm import LlmResponse

ROOT = Path(__file__).resolve().parents[1]

REPLY = json.dumps({"lines": [
    {"description": "Room charges - General Ward (day 1)", "amount": 2000},
    {"description": "CBC with ESR", "amount": 650.5},
    {"description": "Oxygen mask adult", "amount": 450},
], "total": 3100.5})


def png() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), "white").save(buf, format="PNG")
    return buf.getvalue()


class FakeClient:
    calls: list = []

    def __init__(self, text: str = REPLY, error: str | None = None, cost: float = 0.00029):
        self.text, self.error, self.cost = text, error, cost

    def __call__(self, model: str, **_kw):
        self.model = model
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def complete(self, prompt, **kw):
        FakeClient.calls.append({"prompt": prompt, **kw})
        return LlmResponse(text="" if self.error else self.text, model=self.model,
                           cost_usd=0 if self.error else self.cost, error=self.error)


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setenv("BIMA_MODE", "online")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    monkeypatch.delenv("BIMA_BILL_READER", raising=False)
    FakeClient.calls = []


def no_ocr(monkeypatch):
    monkeypatch.setattr(reader, "_ocr_engine", lambda: (None, "no OCR engine on this machine"))


def test_the_prompt_is_the_one_b7_measured():
    spec = importlib.util.spec_from_file_location("b7llm", ROOT / "scripts" / "run_b7_llm_readers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert vision.PROMPT == module.PROMPT
    assert vision.MODEL == module.FLASHLITE
    assert vision.parse_reply(REPLY)[0] == module.parse_reply(REPLY)[0]


def test_an_image_is_read_by_flash_lite_when_online(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    r = reader.read_document(data=png())
    assert r.ok and r.method == "vision" and r.reader == "vision_flashlite"
    assert r.model == vision.MODEL and r.sent_outside and r.cost_usd == pytest.approx(0.00029)
    assert [ln["head"] for ln in r.lines] == ["room", "investigation", "consumables"]
    assert str(r.printed_total) == "3100.5"
    call = FakeClient.calls[0]
    assert call["temperature"] == 0.0
    assert call["prompt"][0] == {"type": "text", "text": vision.PROMPT}
    assert call["prompt"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_offline_mode_uses_ocr_and_says_why(monkeypatch):
    monkeypatch.setenv("BIMA_MODE", "offline")
    no_ocr(monkeypatch)
    r = reader.read_document(data=png())
    assert not r.ok and "offline" in r.fallback_reason
    assert "OCR" in r.reason or "ocr" in r.reason.lower()


def test_no_key_uses_ocr_and_says_why(monkeypatch):
    monkeypatch.setenv("BIMA_MODE", "online")
    monkeypatch.setattr(vision, "has_key", lambda: False)
    ok, why = vision.status()
    assert not ok and "key" in why


def test_a_failed_call_falls_back_with_the_reason(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient(error="HTTP 503: down"))
    monkeypatch.setattr(reader, "_ocr_image", lambda image: (["Nursing charges  1,000.00",
                                                              "GROSS TOTAL  1,000.00"], 0.0))
    r = reader.read_document(data=png())
    assert r.ok and r.reader == "ocr_rules" and r.method == "ocr"
    assert "HTTP 503" in r.fallback_reason and r.lines is None


def test_an_unusable_reply_falls_back(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient(text="I cannot read this"))
    no_ocr(monkeypatch)
    r = reader.read_document(data=png())
    assert not r.ok and "no JSON" in r.fallback_reason


def test_the_user_can_keep_the_bill_on_this_computer(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    no_ocr(monkeypatch)
    r = reader.read_document(data=png(), local_only=True)
    assert not FakeClient.calls and "on this computer" in r.fallback_reason


def test_typed_text_never_goes_to_a_model(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    r = reader.read_document(text="Nursing charges  1,000.00")
    assert r.reader == "text_rules" and not FakeClient.calls and not r.sent_outside


def test_the_endpoint_says_which_reader_read_the_bill(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    status, body = dispatch("POST", "/api/claim/bill",
                            {"file_base64": base64.b64encode(png()).decode()})
    assert status == 200, body
    assert body["reading"]["reader"] == "vision_flashlite"
    assert body["reading"]["sent_outside"] is True
    assert body["reconciliation"]["status"] == "ok"
    assert body["confirmed"] is False and body["stored"] is False
    assert [ln["head"] for ln in body["lines"]] == ["room", "investigation", "consumables"]


def test_the_endpoint_local_only_flag(online, monkeypatch):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    no_ocr(monkeypatch)
    status, body = dispatch("POST", "/api/claim/bill",
                            {"file_base64": base64.b64encode(png()).decode(), "local_only": True})
    assert status == 400 and not FakeClient.calls


def test_the_ledger_task_is_the_claims_cap_unless_an_evaluation_sets_it(monkeypatch):
    monkeypatch.delenv("BIMA_BILL_READER_TASK", raising=False)
    assert vision.ledger_task() == "A4A5_claims"
    monkeypatch.setenv("BIMA_BILL_READER_TASK", "B7_readers")
    assert vision.ledger_task() == "B7_readers"


def test_nothing_is_cached_unless_an_evaluation_asks(online, monkeypatch, tmp_path):
    monkeypatch.setattr(vision, "client_class", lambda task: FakeClient())
    monkeypatch.delenv("BIMA_BILL_VISION_CACHE", raising=False)
    reader.read_document(data=png())
    assert not list(tmp_path.iterdir())
    monkeypatch.setenv("BIMA_BILL_VISION_CACHE", str(tmp_path))
    reader.read_document(data=png())
    reader.read_document(data=png())
    assert len(list(tmp_path.iterdir())) == 1
    assert len(FakeClient.calls) == 2   # the third reading came from the cache
