"""Direct calls to the Anthropic Messages API, every one through the ledger.

The project's other LLM calls go through OpenRouter (``bima.models.llm``).
This module calls ``https://api.anthropic.com`` directly with the owner's
Anthropic key (``ANTHROPIC_API_KEY`` in the gitignored ``.env``), so the
current Claude models can be compared with the Haiku 4.5 used so far.

Plain HTTPS from the standard library: installing the ``anthropic`` SDK was
not permitted on the lab PC. Requests follow the documented Messages API and
Message Batches API shapes; the key is sent only in the ``x-api-key`` header
and never printed or written anywhere.

Cost is computed from the usage the API returns, at the per-token prices
below, with the 50% Message Batches discount where it applies. The source and
date of each price are recorded in the spend ledger (``python -m
bima.llm.budget prices``), not here. Thinking tokens are billed as
output and are included in ``output_tokens``.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .budget import Ledger

if TYPE_CHECKING:  # bima.models.llm needs httpx, which the demo install lacks: the
    # live site's model path (cost_of, _post) must import without it (3 Dec 2026).
    from ..models.llm import LlmResponse

API = "https://api.anthropic.com/v1"
VERSION = "2023-06-01"

#: US$ per million tokens: (input, output).
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-fable-5-1": (10.00, 50.00),
    "claude-fable-5-2": (8.00, 40.00),
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-opus-4-5": (5.00, 25.00),
}
BATCH_DISCOUNT = 0.5


@dataclass(frozen=True)
class ModelSettings:
    """What each model is sent. Recorded with every result.

    Haiku 4.5 is run exactly as every earlier experiment ran it: temperature
    0 and no thinking. The current models reject a non-default temperature
    and cannot switch thinking off, so they run at their defaults: adaptive
    thinking, default effort, default sampling. Their results are therefore
    not like-for-like with Haiku 4.5's, and are reported as "each model at its
    defaults".
    """
    temperature: float | None
    max_tokens: int


SETTINGS: dict[str, ModelSettings] = {
    "claude-haiku-4-5": ModelSettings(temperature=0.0, max_tokens=8000),
    "claude-haiku-5-5": ModelSettings(temperature=None, max_tokens=16000),
    "claude-sonnet-5-5": ModelSettings(temperature=None, max_tokens=16000),
    "claude-opus-5-5": ModelSettings(temperature=None, max_tokens=16000),
    "claude-fable-5-1": ModelSettings(temperature=None, max_tokens=16000),
    "claude-fable-5-2": ModelSettings(temperature=None, max_tokens=16000),
    # 4-generation models run as Haiku 4.5 does: temperature 0, no thinking
    # (omitting `thinking` means none on these). Recorded per cell in B3.
    "claude-sonnet-4-6": ModelSettings(temperature=0.0, max_tokens=8000),
    "claude-opus-4-5": ModelSettings(temperature=0.0, max_tokens=8000),
}

#: Models that accept `output_config.effort` (Haiku 4.5 errors on it).
EFFORT_MODELS = frozenset({"claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
                           "claude-fable-5-1", "claude-fable-5-2", "claude-sonnet-4-6",
                           "claude-opus-4-5"})


def _key() -> str:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set (it lives in the gitignored .env)")
    return key


def _post(path: str, body: dict | None = None, *, method: str = "POST",
          timeout: float = 600.0) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"{API}{path}", data=data, method=method, headers={
        "x-api-key": _key(), "anthropic-version": VERSION, "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


#: Prompt caching: a cache write costs 1.25x the input price (5-minute
#: entries), a cache read 0.1x. ``input_tokens`` excludes both, so they are
#: added here; a request without ``cache_control`` reports zero of each.
CACHE_WRITE, CACHE_READ = 1.25, 0.1


def cost_of(model: str, usage: dict, *, batch: bool = False) -> float:
    pin, pout = PRICES[model]
    cost = (usage.get("input_tokens", 0) * pin + usage.get("output_tokens", 0) * pout
            + (usage.get("cache_creation_input_tokens") or 0) * pin * CACHE_WRITE
            + (usage.get("cache_read_input_tokens") or 0) * pin * CACHE_READ) / 1e6
    return cost * (BATCH_DISCOUNT if batch else 1.0)


def params_for(model: str, prompt: str, system: str | None,
               max_tokens: int | None = None, effort: str | None = None) -> dict:
    """Request body. ``effort=None`` sends no effort (the model's default)."""
    s = SETTINGS[model]
    body = {"model": model, "max_tokens": max_tokens or s.max_tokens,
            "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    if s.temperature is not None:
        body["temperature"] = s.temperature
    if effort is not None:
        if model not in EFFORT_MODELS:
            raise ValueError(f"{model} does not accept an effort setting")
        body["output_config"] = {"effort": effort}
    return body


def to_response(model: str, message: dict, *, batch: bool = False) -> LlmResponse:
    from ..models.llm import LlmResponse
    usage = message.get("usage", {})
    text = "".join(b.get("text", "") for b in message.get("content", []) if b.get("type") == "text")
    stop = message.get("stop_reason")
    error = None
    if stop == "refusal":
        details = message.get("stop_details") or {}
        error = f"refusal: {details.get('category')}"
    return LlmResponse(text=text, model=message.get("model", model),
                       prompt_tokens=usage.get("input_tokens", 0),
                       completion_tokens=usage.get("output_tokens", 0),
                       cost_usd=cost_of(model, usage, batch=batch), error=error,
                       finish_reason=stop, raw={"usage": usage, "id": message.get("id")})


def estimate(model: str, prompt_chars: int, max_tokens: int) -> float:
    """A deliberately high pre-call estimate: ~4 chars per input token, and
    the output at the full max_tokens is not assumed; 4,000 tokens is."""
    pin, pout = PRICES[model]
    return (prompt_chars / 4 * pin + min(max_tokens, 4000) * pout) / 1e6


def complete(model: str, prompt: str, *, system: str | None = None, task: str,
             ledger: Ledger | None = None, purpose: str = "",
             max_tokens: int | None = None, retries: int = 3) -> LlmResponse:
    """One synchronous call, reserved and settled in the ledger."""
    from ..models.llm import LlmResponse
    ledger = ledger or Ledger()
    body = params_for(model, prompt, system, max_tokens)
    rid = ledger.reserve(task, estimate(model, len(prompt) + len(system or ""), body["max_tokens"]),
                         model=model, purpose=purpose, track="B")
    for attempt in range(retries + 1):
        try:
            msg = _post("/messages", body)
            resp = to_response(model, msg)
            ledger.settle(rid, resp.cost_usd, prompt_tokens=resp.prompt_tokens,
                          completion_tokens=resp.completion_tokens)
            return resp
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 529) and attempt < retries:
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            ledger.settle(rid, 0, note=f"HTTP {e.code}")
            return LlmResponse(text="", model=model, error=f"HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < retries:
                time.sleep(10)
                continue
            # Unknown whether it was billed: charge the estimate, as the ledger does.
            ledger.settle(rid, estimate(model, len(prompt), body["max_tokens"]),
                          note=f"connection error: {e}")
            return LlmResponse(text="", model=model, error=f"connection: {e}")
    raise AssertionError("unreachable")


# ---- Message Batches (50% of the standard price) ----------------------------

def submit_batch(requests: list[tuple[str, dict]]) -> str:
    """``requests`` are (custom_id, params) pairs. Returns the batch id."""
    body = {"requests": [{"custom_id": cid, "params": p} for cid, p in requests]}
    return _post("/messages/batches", body)["id"]


def batch_status(batch_id: str) -> dict:
    return _post(f"/messages/batches/{batch_id}", method="GET")


def batch_results(batch_id: str) -> list[dict]:
    """All result lines of an ended batch (any order; key them by custom_id)."""
    info = batch_status(batch_id)
    req = urllib.request.Request(info["results_url"], headers={
        "x-api-key": _key(), "anthropic-version": VERSION})
    with urllib.request.urlopen(req, timeout=600) as r:
        return [json.loads(line) for line in r.read().decode().splitlines() if line.strip()]
