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
* **Failures** (29 Nov 2026, the chatbot diagnosis). A failed call is
  classified (``classify``: no credit, refused key, busy, no network, ledger
  cap) and carries one plain line for the user (``ModelUnavailable.note``). A
  refused HTTP request or a connection never made is settled at $0; a timeout
  keeps its estimate (it may have been billed). The screen's path
  (``remember_failures``, ``INTERACTIVE_TIMEOUT``) remembers a failure for
  ``DOWN_FOR[kind]`` seconds, so later turns go straight to the template
  instead of each waiting on a model that cannot answer; cached replies are
  still served. Evaluation runners leave it off.
* **The live site** (3 Dec 2026, owner): ``site_client()`` is the client every
  live-site model call uses: model ``BIMA_SITE_MODEL`` (default Opus 5.5),
  charged to cap ``demo_site``, its own response cache (``SITE_CACHE``, so
  pre-run demo turns are answered from it at $0), prompt caching on, a 45 s
  read timeout per call and a 90 s budget per turn (``turn_budget``: past it,
  the turn falls back to the template with the "slow" note). Evaluation
  runners keep ``ModelClient``'s defaults (cap ``A1_advisor``, no budget).

Plain HTTPS through ``bima.llm.anthropic_direct`` (the SDK is not installed
on the lab PC). Assistant content, thinking blocks included, is passed back
unchanged on the next request, as the API requires for tool use.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import threading
import time
import urllib.error
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "data" / "cache" / "a1_turn"
TASK = "A1_advisor"
#: Cheapest first: step 5 ships the cheapest that passes (TASKS.md A1).
#: Opus 5.5 added 3 Dec 2026 for the live site (owner); the evaluation default
#: stays the cheapest.
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")
DEFAULT_MODEL = os.environ.get("A1_ORCHESTRATOR_MODEL", MODELS[0])
MAX_TOKENS = 4000
EFFORT = "low"

#: The live site (3 Dec 2026): model, cap, cache, timeouts.
SITE_DEFAULT_MODEL = "claude-opus-5-5"
SITE_TASK = "demo_site"
SITE_CACHE = Path(os.environ.get("BIMA_SITE_CACHE") or ROOT / "data" / "site_cache" / "model")
SITE_TIMEOUT = 45.0
SITE_TURN_BUDGET = 90.0


def site_model() -> str:
    """``BIMA_SITE_MODEL`` if it names a known model, else Opus 5.5."""
    chosen = (os.environ.get("BIMA_SITE_MODEL") or "").strip()
    return chosen if chosen in MODELS else SITE_DEFAULT_MODEL


#: One plain line for the user per kind of failure (29 Nov 2026, the chatbot
#: diagnosis: the screen used to show "model call failed: HTTPError 400").
NOTES = {
    "offline": "The AI model is switched off here, so this is the template answer; "
               "every figure is the same.",
    "credit": "The AI model is unavailable (the API account has no credit left), so this "
              "is the template answer; every figure is the same.",
    "auth": "The AI model is unavailable (the API key was refused), so this is the "
            "template answer; every figure is the same.",
    "busy": "The AI model is busy right now, so this is the template answer; every "
            "figure is the same.",
    "network": "The AI model could not be reached (no network or no reply), so this is "
               "the template answer; every figure is the same.",
    "budget": "The AI model's spending cap for this project is used up, so this is the "
              "template answer; every figure is the same.",
    "other": "The AI model did not answer, so this is the template answer; every figure "
             "is the same.",
    "slow": "The AI model took too long to answer, so this is the template answer; every "
            "figure is the same.",
    "rate": "You have sent many messages in the last few minutes, so for now this is the "
            "template answer; every figure is the same.",
    "session": "This conversation has reached its length limit, so this is the template "
               "answer; start a new conversation to use the AI model again.",
}
#: How long the interactive path remembers a failure before it tries again (s).
#: No credit, a refused key and a used-up cap do not mend in a minute.
DOWN_FOR = {"credit": 600.0, "auth": 600.0, "budget": 600.0, "network": 60.0,
            "busy": 30.0, "other": 30.0, "offline": 0.0, "slow": 0.0, "rate": 0.0,
            "session": 0.0}
#: The read timeout on the screen's path: one slow turn, not a minute per turn.
INTERACTIVE_TIMEOUT = 25.0
LIVE_TIMEOUT = 60.0


class ModelUnavailable(RuntimeError):
    """No model reply can be had (offline and not cached, no key, no credit, no
    network, ledger refused). ``kind`` is one of ``NOTES``; ``note`` is the line
    the user sees; ``str()`` is the technical reason."""

    def __init__(self, reason: str, kind: str = "other"):
        super().__init__(reason)
        self.kind = kind if kind in NOTES else "other"
        self.note = NOTES[self.kind]


#: The last failure the interactive path saw: (until, the exception). One
#: account serves every model, so one state covers them all.
_DOWN: dict[str, tuple[float, ModelUnavailable]] = {}
_DOWN_LOCK = threading.Lock()


def forget_failures() -> None:
    with _DOWN_LOCK:
        _DOWN.clear()


def _remembered(now: float) -> ModelUnavailable | None:
    with _DOWN_LOCK:
        got = _DOWN.get("account")
        if got is None:
            return None
        until, exc = got
        if now >= until:
            _DOWN.pop("account", None)
            return None
        return exc


def _remember(exc: ModelUnavailable, now: float) -> None:
    if DOWN_FOR.get(exc.kind, 0) > 0:
        with _DOWN_LOCK:
            _DOWN["account"] = (now + DOWN_FOR[exc.kind], exc)


def classify(exc: BaseException) -> tuple[str, str, bool]:
    """(kind, technical reason, may have been billed) for a failed HTTPS call.
    An HTTP error status was not billed; a connection that was never made was
    not either; a timeout after sending may have been."""
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        message = ""
        try:
            raw = exc.read() if hasattr(exc, "read") else b""
            message = str(json.loads(raw or b"{}").get("error", {}).get("message", ""))
        except (ValueError, OSError, AttributeError):
            message = ""
        low = message.lower()
        if "credit balance" in low or "billing" in low or code == 402:
            kind = "credit"
        elif code in (401, 403):
            kind = "auth"
        elif code in (408, 429, 500, 502, 503, 504, 529):
            kind = "busy"
        else:
            kind = "other"
        return kind, f"HTTP {code}" + (f": {message[:120]}" if message else ""), False
    reason = getattr(exc, "reason", exc)
    if isinstance(exc, TimeoutError | socket.timeout) or isinstance(
            reason, TimeoutError | socket.timeout):
        return "network", f"no reply in time ({type(exc).__name__})", True
    if isinstance(exc, urllib.error.URLError) or isinstance(reason, OSError):
        return "network", f"could not connect ({type(reason).__name__})", False
    return "other", type(exc).__name__, True


def cache_key(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def body_for(model: str, system: str, tools: list[dict], messages: list[dict], *,
             prompt_cache: bool = False, max_tokens: int = MAX_TOKENS) -> dict:
    """The request body. Tool choice is always ``auto`` (Opus 5.5 and Sonnet 5.5
    refuse a forced tool choice); with no tools, neither is sent.
    ``prompt_cache`` adds the API's top-level ``cache_control`` (the live
    site: a turn's later tool rounds re-read the same prefix)."""
    from ..llm.anthropic_direct import EFFORT_MODELS, PRICES
    if model not in PRICES:
        raise ValueError(f"unknown model {model!r}")
    body = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = {"type": "auto"}
    if model in EFFORT_MODELS:
        body["output_config"] = {"effort": EFFORT}
    if prompt_cache:
        body["cache_control"] = {"type": "ephemeral"}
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
                 cache_dir: Path = CACHE, ledger=None, purpose: str = "A1 advisor turn",
                 remember_failures: bool = False, timeout: float = LIVE_TIMEOUT,
                 clock: Callable[[], float] = time.monotonic, task: str = TASK,
                 prompt_cache: bool = False, turn_budget: float | None = None,
                 max_tokens: int = MAX_TOKENS, offline_kind: str = "offline",
                 system_extra: str = ""):
        """``remember_failures`` (the screen's path, ``/api/assistant/turn``):
        after a failed call, later turns skip the model for ``DOWN_FOR[kind]``
        seconds instead of each waiting on it. Evaluation runners leave it off,
        so one busy reply does not turn a run's next calls into fallbacks.

        ``task`` is the ledger cap charged (the site: ``demo_site``).
        ``turn_budget`` (seconds, from the client's creation): a live call is
        not started after it has passed (``ModelUnavailable`` kind "slow");
        cached replies are still served. ``offline_kind``: the note kind of a
        cache miss when not live (the site's rate limit serves the cache only,
        and a miss says "rate", not "offline"). ``system_extra`` is appended to
        every system prompt sent (the site: ``guard.SAFETY_RULES``)."""
        from ..api.settings import SETTINGS
        self.model = model
        self.live = (SETTINGS.online and bool(SETTINGS.anthropic_key)) if live is None else live
        self.transport = transport
        self.cache_dir = cache_dir
        self.ledger = ledger
        self.purpose = purpose
        self.remember_failures = remember_failures
        self.timeout = timeout
        self.clock = clock
        self.task = task
        self.prompt_cache = prompt_cache
        self.turn_budget = turn_budget
        self.max_tokens = max_tokens
        self.offline_kind = offline_kind
        self.system_extra = system_extra
        self.started = clock()
        self.calls: list[Call] = []

    @property
    def spent_usd(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    def send(self, system: str, tools: list[dict], messages: list[dict]) -> dict:
        if self.system_extra:
            system = system.rstrip() + "\n" + self.system_extra
        body = body_for(self.model, system, tools, messages, prompt_cache=self.prompt_cache,
                        max_tokens=self.max_tokens)
        key = cache_key(body)
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            msg = json.loads(path.read_text(encoding="utf-8"))["response"]
            self.calls.append(Call(msg, True, 0.0))
            return msg
        if not self.live and self.transport is None:
            raise ModelUnavailable("not live and this request is not in the model cache",
                                   self.offline_kind)
        if self.remember_failures and (down := _remembered(self.clock())) is not None:
            raise ModelUnavailable(f"{down} (remembered: not tried again yet)", down.kind)
        if self.turn_budget is not None and self.clock() - self.started > self.turn_budget:
            raise ModelUnavailable(f"the turn passed its {self.turn_budget:g} s budget", "slow")
        try:
            msg, cost = self._live(body)
        except ModelUnavailable as exc:
            if self.remember_failures:
                _remember(exc, self.clock())
            raise
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
            tmp.write_bytes(json.dumps({"model": self.model, "request_sha256": key,
                                        "response": msg}, ensure_ascii=False,
                                       indent=1).encode("utf-8"))
            tmp.replace(path)
        except OSError:
            # A read-only disk (a hosted container) costs the cache, not the reply.
            pass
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
            rid = book.reserve(self.task, ad.estimate(self.model, chars, body["max_tokens"]),
                               model=self.model, purpose=self.purpose, track="A")
        except BudgetError as refusal:
            raise ModelUnavailable(f"refused by the spend ledger: {refusal}",
                                   "budget") from refusal
        try:
            msg = ad._post("/messages", body, timeout=self.timeout)
        except Exception as exc:                                    # noqa: BLE001
            kind, why, billed = classify(exc)
            # An HTTP error status was not billed, nor a connection never made;
            # a timeout after sending may have been.
            book.settle(rid, ad.estimate(self.model, chars, body["max_tokens"]) if billed
                        else 0, note=f"{type(exc).__name__}: {why}"[:200])
            raise ModelUnavailable(f"model call failed: {why}", kind) from exc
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


def site_client(**kw) -> ModelClient:
    """The client every live-site model call uses (3 Dec 2026): ``site_model()``,
    cap ``demo_site``, the site cache, prompt caching, the screen's failure
    memory, a 45 s read timeout, a 90 s budget per turn and the safety rules
    (``guard.SAFETY_RULES``) after every system prompt. Keyword arguments
    override any of these (tests pass ``transport``, ``ledger``, ``cache_dir``)."""
    from .guard import SAFETY_RULES
    task = (os.environ.get("BIMA_SITE_TASK") or "").strip() or SITE_TASK
    opts = {"model": site_model(), "task": task, "cache_dir": SITE_CACHE,
            "system_extra": SAFETY_RULES,
            "prompt_cache": True, "remember_failures": True, "timeout": SITE_TIMEOUT,
            "turn_budget": SITE_TURN_BUDGET, "purpose": "live site"}
    opts.update(kw)
    model = opts.pop("model")
    return ModelClient(model, **opts)
