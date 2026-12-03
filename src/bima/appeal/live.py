"""L8(a): the live model client for appeal letters (the template stays the fallback).

`letters.draft` asks its client for ``complete(prompt, system=, max_tokens=)``
and falls back to the template on any error, on two drafts the fact lock or the
argument check rejects, or when there is no client at all. This module is that
client for the product: one model, every paid call reserved and settled in the
shared spend ledger (task ``A4A5_claims``, track A), every response cached on
disk so the same request never pays twice.

**Which model.** ``DEFAULT_MODEL`` is the cheapest model that passed the
pre-registered check in ``reports/A5_live_prereg.md`` (the results are in
``reports/A5_letter_review.md``). ``BIMA_LETTER_MODEL`` overrides it.

**When it is used.** Only when the request asks for a model (``use_model``),
the server runs with ``BIMA_MODE=online`` and an Anthropic key is set
(`bima.api.appeal._model_client`). Offline, and by default, the product serves
the template: correct by construction, free, and what the laptop demo shows.

A refusal by the ledger, a missing key, an HTTP error, a refusal by the model
or a dead network all come back as a response with ``error`` set, never as an
exception, so the drafter can fall back to the template.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from ..llm import anthropic_direct as ad
from ..llm.budget import BudgetError, Ledger
from ..models.llm import LlmResponse

#: Chosen by the pre-registered check (reports/A5_live_prereg.md): Haiku 5.5 passed
#: P1-P6 on 46 letters, $0.0016 a letter (reports/A5_live_letters.md).
DEFAULT_MODEL = "claude-haiku-5-5"
TASK = "A4A5_claims"
TRACK = "A"


def ledger_task() -> str:
    """``TASK``, or ``demo_site`` on the live site (``budget.product_task``)."""
    from ..llm.budget import product_task
    return product_task(TASK)

#: A letter takes tens of seconds to write (about 2,500 output tokens, thinking
#: included, in the 450-letter run); the API's 10-second default for the demo
#: would cut every one off, so letters get their own limit.
LETTER_TIMEOUT_SECONDS = 120.0
ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = ROOT / "data" / "cache" / "appeal_live"

#: ``post(body, timeout, key) -> message``; injected in tests.
Post = Callable[[dict, float, str], dict]


def _default_post(body: dict, timeout: float, key: str) -> dict:
    """The Messages API call, with the key sent only in its header."""
    req = urllib.request.Request(
        f"{ad.API}/messages", data=json.dumps(body).encode(), method="POST",
        headers={"x-api-key": key, "anthropic-version": ad.VERSION,
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def model_from_env() -> str:
    return (os.environ.get("BIMA_LETTER_MODEL") or DEFAULT_MODEL).strip()


class LetterClient:
    """``complete(prompt, *, system, max_tokens)`` for `letters.draft`."""

    def __init__(self, model: str | None = None, *, ledger: Ledger | None = None,
                 cache_dir: Path | None = None, post: Post | None = None,
                 api_key: str | None = None, retries: int = 2,
                 timeout: float = LETTER_TIMEOUT_SECONDS, purpose: str = "appeal letter") -> None:
        self.model = model or model_from_env()
        if self.model not in ad.PRICES:
            raise ValueError(f"no price for {self.model!r}; known: {sorted(ad.PRICES)}")
        self._ledger = ledger
        self.cache_dir = Path(cache_dir) if cache_dir is not None else CACHE_DIR
        self._post = post or _default_post
        self._key = os.environ.get("ANTHROPIC_API_KEY", "") if api_key is None else api_key
        self.retries, self.timeout, self.purpose = retries, timeout, purpose

    @property
    def ledger(self) -> Ledger:
        if self._ledger is None:
            self._ledger = Ledger()
        return self._ledger

    def _cache_path(self, prompt: str, system: str, max_tokens: int) -> Path:
        key = hashlib.sha256(json.dumps([self.model, system, prompt, max_tokens]).encode()).hexdigest()
        return self.cache_dir / f"{key}.json"

    def complete(self, prompt: str, *, system: str | None = None,
                 max_tokens: int = 16000) -> LlmResponse:
        system = system or ""
        path = self._cache_path(prompt, system, max_tokens)
        if path.exists():
            resp = ad.to_response(self.model, json.loads(path.read_text(encoding="utf-8")))
            resp.cost_usd = 0.0            # paid once, when it was cached
            return resp
        if not self._key.strip():
            return LlmResponse(text="", model=self.model, error="no Anthropic key set")
        body = ad.params_for(self.model, prompt, system or None, max_tokens)
        estimate = ad.estimate(self.model, len(prompt) + len(system), max_tokens)
        try:
            rid = self.ledger.reserve(ledger_task(), estimate, model=self.model,
                                      purpose=self.purpose, track=TRACK)
        except BudgetError as refusal:
            return LlmResponse(text="", model=self.model, error=f"refused by spend ledger: {refusal}")
        for attempt in range(self.retries + 1):
            try:
                msg = self._post(body, self.timeout, self._key)
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 529) and attempt < self.retries:
                    time.sleep(min(30, 5 * 2 ** attempt))
                    continue
                self.ledger.settle(rid, 0, note=f"HTTP {e.code}")
                return LlmResponse(text="", model=self.model, error=f"HTTP {e.code}")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if attempt < self.retries:
                    time.sleep(5)
                    continue
                # It may have been billed: charge the estimate, as the ledger does.
                self.ledger.settle(rid, estimate, note=f"network: {e}"[:80])
                return LlmResponse(text="", model=self.model, error=f"network: {e}")
        resp = ad.to_response(self.model, msg)
        self.ledger.settle(rid, resp.cost_usd, prompt_tokens=resp.prompt_tokens,
                           completion_tokens=resp.completion_tokens)
        if not resp.error:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(msg), encoding="utf-8")
        return resp
