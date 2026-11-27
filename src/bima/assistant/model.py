"""The orchestrator model: Anthropic Messages API with tools, cached, under the ledger.

The model picks tools and phrases what they return; it produces no figure the
user sees (the fact lock checks every reply). This module is only transport:

* **Cache.** Every request body is hashed (model, system, tools, messages,
  settings; ``json.dumps(sort_keys=True)``) and the response stored under
  ``data/cache/a1_turn/<sha256>.json``. A repeated request is answered from
  the cache, online or offline, so tests and fixtures never call the API.
* **Offline.** With ``BIMA_MODE`` offline, or no ``ANTHROPIC_API_KEY``, only
  the cache is read; a miss raises ``ModelUnavailable`` and the caller falls
  back to the template.
* **Budget.** A live call reserves a deliberately high estimate in the shared
  spend ledger under cap ``A1_advisor`` before it is sent and settles the
  cost the API reports (``bima.llm.budget``). A refusal by the ledger is a
  ``ModelUnavailable`` too.

Plain HTTPS through ``bima.llm.anthropic_direct`` (the SDK is not installed
on the lab PC). Assistant content, thinking blocks included, is passed back
unchanged on the next request, as the API requires for tool use.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "data" / "cache" / "a1_turn"
TASK = "A1_advisor"
#: Cheapest first: step 5 ships the cheapest that passes (TASKS.md A1).
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5")
DEFAULT_MODEL = os.environ.get("A1_ORCHESTRATOR_MODEL", MODELS[0])
MAX_TOKENS = 4000
EFFORT = "low"


class ModelUnavailable(RuntimeError):
    """No model reply can be had (offline and not cached, no key, ledger refused)."""


def cache_key(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def body_for(model: str, system: str, tools: list[dict], messages: list[dict]) -> dict:
    from ..llm.anthropic_direct import EFFORT_MODELS, PRICES
    if model not in PRICES:
        raise ValueError(f"unknown model {model!r}")
    body = {"model": model, "max_tokens": MAX_TOKENS, "system": system, "tools": tools,
            "tool_choice": {"type": "auto"}, "messages": messages}
    if model in EFFORT_MODELS:
        body["output_config"] = {"effort": EFFORT}
    return body


@dataclass
class Call:
    response: dict
    cached: bool
    cost_usd: float


class ModelClient:
    """One orchestrator model. ``transport(body) -> message dict`` is injectable
    so tests run without a network."""

    def __init__(self, model: str = DEFAULT_MODEL, *, live: bool | None = None,
                 transport: Callable[[dict], dict] | None = None,
                 cache_dir: Path = CACHE, ledger=None, purpose: str = "A1 advisor turn"):
        from ..api.settings import SETTINGS
        self.model = model
        self.live = (SETTINGS.online and bool(SETTINGS.anthropic_key)) if live is None else live
        self.transport = transport
        self.cache_dir = cache_dir
        self.ledger = ledger
        self.purpose = purpose
        self.calls: list[Call] = []

    @property
    def spent_usd(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    def send(self, system: str, tools: list[dict], messages: list[dict]) -> dict:
        body = body_for(self.model, system, tools, messages)
        key = cache_key(body)
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            msg = json.loads(path.read_text(encoding="utf-8"))["response"]
            self.calls.append(Call(msg, True, 0.0))
            return msg
        if not self.live and self.transport is None:
            raise ModelUnavailable("offline and this request is not in the model cache")
        msg, cost = self._live(body)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(json.dumps({"model": self.model, "request_sha256": key,
                                    "response": msg}, ensure_ascii=False,
                                   indent=1).encode("utf-8"))
        tmp.replace(path)
        self.calls.append(Call(msg, False, cost))
        return msg

    def _live(self, body: dict) -> tuple[dict, float]:
        if self.transport is not None:
            msg = self.transport(body)
            return msg, float(msg.get("_cost_usd", 0.0))
        from ..llm import anthropic_direct as ad
        from ..llm.budget import BudgetError, Ledger
        book = self.ledger or Ledger()
        chars = len(json.dumps(body, ensure_ascii=False))
        try:
            rid = book.reserve(TASK, ad.estimate(self.model, chars, body["max_tokens"]),
                               model=self.model, purpose=self.purpose, track="A")
        except BudgetError as refusal:
            raise ModelUnavailable(f"refused by the spend ledger: {refusal}") from refusal
        try:
            msg = ad._post("/messages", body, timeout=60.0)
        except Exception as exc:                                    # noqa: BLE001
            code = getattr(exc, "code", None)
            # An HTTP error status was not billed; anything else may have been.
            book.settle(rid, 0 if code else ad.estimate(self.model, chars, body["max_tokens"]),
                        note=f"{type(exc).__name__} {code or ''}".strip())
            raise ModelUnavailable(f"model call failed: {type(exc).__name__} {code or ''}"
                                   ) from exc
        usage = msg.get("usage", {})
        cost = ad.cost_of(self.model, usage)
        book.settle(rid, cost, prompt_tokens=usage.get("input_tokens"),
                    completion_tokens=usage.get("output_tokens"))
        return msg, cost


def text_of(message: dict) -> str:
    return "".join(b.get("text", "") for b in message.get("content", [])
                   if b.get("type") == "text").strip()


def tool_uses(message: dict) -> list[dict]:
    return [b for b in message.get("content", []) if b.get("type") == "tool_use"]
