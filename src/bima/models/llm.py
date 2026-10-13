"""Minimal LLM client for the experiment arms, via OpenRouter.

Deliberately thin. The experiments need three things and nothing else:
a chat call, JSON-mode output, and an accurate record of what each call cost.

**Cost tracking is not optional here.** The budget is $10. A1's full variance
study (7 methods x 500 claims x 5 repeats at temperature 0) would exceed that
on its own, so every call records its token counts and the running spend is
checkable before a sweep is launched rather than after.

Model choice follows from the documents. Policy wordings run to tens of
thousands of tokens, so the cheap million-context models are not a compromise
but the right tool: ``qwen/qwen3.7-flash`` at $0.03/$0.13 per million tokens
handles a full wording for a fraction of a cent.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
BASE_URL = "https://openrouter.ai/api/v1"

#: Cheap, long-context, and adequate for extraction. Prices are $/M tokens as
#: quoted by OpenRouter.
#:
#: **Check whether a model is a reasoning model before costing it.** The
#: cheapest option on the price list, ``qwen/qwen3.7-flash`` at $0.03/$0.13,
#: is unusable here: it spends its entire output budget on hidden reasoning
#: tokens and returns empty ``content`` with ``finish_reason: length``. At
#: 3,000 max_tokens it produced nothing at all while still billing for the
#: tokens. ``gpt-5-nano`` does the same but does finish, burning 2,713 output
#: tokens for a 186-token answer.
#:
#: Measured on one real CIS, same prompt:
#:     qwen3.7-flash          3,000 out, EMPTY content     $0.00042
#:     gpt-5-nano             2,713 out, correct JSON      $0.00128
#:     gemini-2.5-flash-lite    186 out, correct JSON      $0.00050
#:
#: The headline price is not the cost. Flash-Lite is the default.
MODELS = {
    "cheap": "google/gemini-2.5-flash-lite",          # 0.05 / 0.20, 1M ctx
    "reasoning_trap": "qwen/qwen3.7-flash",           # cheap per token, useless here
    "mid": "openai/gpt-5-nano",                       # reasons verbosely
    "strong": "anthropic/claude-sonnet-4.5",          # quality ceiling
}

#: One model per frontier lab, for the cross-provider arm. OpenRouter fronts
#: all three, so a single key and a single client covers Anthropic, OpenAI and
#: Google — no separate accounts, and identical prompting and parsing across
#: providers, which is what makes the comparison fair.
#:
#: Cheap tiers deliberately: A1 runs every method against every claim several
#: times over, and the question is whether *any* LLM does reliable arithmetic,
#: not which flagship is best.
PROVIDERS = {
    "anthropic": "anthropic/claude-haiku-4.5",
    "openai": "openai/gpt-5-nano",
    "google": "google/gemini-2.5-flash-lite",
}


def resolve_provider_models(client_probe=None) -> dict[str, str]:
    """Return the provider map, dropping any id OpenRouter does not serve.

    Model ids move. ``anthropic/claude-3.5-haiku`` was the obvious guess for
    the Anthropic slot and returns 404 — "No endpoints found" — so the map is
    checked against the live catalogue rather than trusted.
    """
    import httpx

    try:
        with httpx.Client(timeout=60, verify=False) as c:
            resp = c.get(f"{BASE_URL}/models",
                         headers={"Authorization": f"Bearer {load_key()}"})
            available = {m["id"] for m in resp.json().get("data", [])}
    except Exception:  # noqa: BLE001 - fall back to the declared map
        return dict(PROVIDERS)

    return {name: model for name, model in PROVIDERS.items()
            if model in available}


def load_key() -> str:
    """Read the key from the environment, falling back to .env."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        return key.strip()
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            if name.strip() == "OPENROUTER_API_KEY" and value.strip():
                return value.strip()
    raise RuntimeError("OPENROUTER_API_KEY not set; see docs/API_KEYS.md")


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0
    failures: int = 0
    cost_usd: float = 0.0

    #: Guards every mutation. Concurrent calls share one Usage, and a lost
    #: update here understates the spend -- the same failure mode as keeping
    #: only the last provider's counter, which reported a 432-call run as 144.
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False,
                                  compare=False)

    def add(self, prompt: int, completion: int, cost: float) -> None:
        with self._lock:
            self.prompt_tokens += prompt
            self.completion_tokens += completion
            self.cost_usd += cost
            self.calls += 1

    def note_failure(self) -> None:
        with self._lock:
            self.failures += 1

    def snapshot(self) -> tuple[int, float]:
        """(calls, cost) read atomically, for a budget check mid-flight."""
        with self._lock:
            return self.calls, self.cost_usd

    def merge(self, other: Usage) -> None:
        """Fold another client's usage into this one.

        One LlmClient per provider means one Usage per provider, and a
        cross-provider run has to add them up. Assigning the last client's
        Usage to a running variable instead reports the last provider's share
        as the whole run: A1's summary line said "144 calls, $0.0581" for a
        run that made 432 calls costing $0.6969, because Google happened to be
        third in the loop and Google is the cheapest of the three.
        """
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.calls += other.calls
        self.failures += other.failures
        self.cost_usd += other.cost_usd

    def format(self) -> str:
        return (f"{self.calls} calls, {self.failures} failed, "
                f"{self.prompt_tokens:,} in / {self.completion_tokens:,} out, "
                f"${self.cost_usd:.4f}")


@dataclass
class LlmResponse:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    error: str | None = None
    #: Why generation stopped, verbatim from the provider. "length" with empty
    #: text is the reasoning trap, and has to be distinguishable from a model
    #: that simply answered nothing.
    finish_reason: str | None = None
    raw: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.error is None

    def json(self) -> dict | None:
        """Parse the reply as JSON, tolerating fenced code blocks.

        Models wrap JSON in ```json fences often enough that failing on it
        would report a schema-validity rate that is really a formatting
        artefact.
        """
        if not self.text:
            return None
        text = self.text.strip()
        fence = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
        if fence:
            text = fence.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Last resort: the outermost {...} span.
            start, end = text.find("{"), text.rfind("}")
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end + 1])
                except json.JSONDecodeError:
                    return None
            return None


class LlmClient:
    """One client per experiment run, so usage totals are per-experiment."""

    def __init__(self, model: str = MODELS["cheap"], *, timeout: float = 180.0,
                 max_retries: int = 3) -> None:
        self.model = model
        self.max_retries = max_retries
        self.usage = Usage()
        self._client = httpx.Client(
            base_url=BASE_URL,
            headers={
                "Authorization": f"Bearer {load_key()}",
                "HTTP-Referer": "https://github.com/bima-sahayak",
                "X-Title": "bima-sahayak research",
                "Content-Type": "application/json",
            },
            timeout=timeout,
            verify=False,
        )

    def complete_many(
        self,
        prompts: Sequence[str],
        *,
        system: str | None = None,
        max_tokens: int = 2_000,
        temperature: float = 0.0,
        json_mode: bool = False,
        workers: int = 8,
        budget_usd: float | None = None,
        on_done: Callable[[int, LlmResponse], None] | None = None,
    ) -> list[LlmResponse]:
        """Run many independent prompts concurrently, preserving order.

        ``workers`` is deliberately modest. These endpoints rate-limit, and a
        429 costs more wall-clock in backoff than the parallelism saves; eight
        is the point where this project stopped seeing them.

        ``budget_usd`` is checked before each dispatch against the live total.
        It is a stop, not a guarantee: calls already in flight when the budget
        is reached will still complete and still be billed. The overshoot is
        bounded by ``workers`` calls, which is why workers stays small.
        """
        results: list[LlmResponse | None] = [None] * len(prompts)
        stopped = threading.Event()

        def run(index: int) -> None:
            if stopped.is_set():
                results[index] = LlmResponse(
                    text="", model=self.model, error="stopped: budget reached")
                return
            if budget_usd is not None:
                _, spent = self.usage.snapshot()
                if spent >= budget_usd:
                    stopped.set()
                    results[index] = LlmResponse(
                        text="", model=self.model,
                        error="stopped: budget reached")
                    return
            response = self.complete(
                prompts[index], system=system, max_tokens=max_tokens,
                temperature=temperature, json_mode=json_mode)
            results[index] = response
            if on_done is not None:
                on_done(index, response)

        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            list(pool.map(run, range(len(prompts))))

        return [r if r is not None
                else LlmResponse(text="", model=self.model, error="no result")
                for r in results]

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> LlmClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 2_000,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LlmResponse:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        body: dict = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            # OpenRouter returns the true upstream cost here, which beats
            # multiplying tokens by a price list that may be stale.
            "usage": {"include": True},
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        last_error = "no attempt"
        for attempt in range(self.max_retries):
            try:
                resp = self._client.post("/chat/completions", json=body)
            except httpx.HTTPError as err:
                last_error = f"{type(err).__name__}: {str(err)[:80]}"
                time.sleep(3 * (attempt + 1))
                continue

            if resp.status_code == 429:
                time.sleep(10 * (attempt + 1))
                last_error = "429 rate limited"
                continue
            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code}: {resp.text[:160]}"
                if resp.status_code in (400, 404):
                    break  # bad model or request; retrying will not help
                time.sleep(3 * (attempt + 1))
                continue

            try:
                payload = resp.json()
                choice = payload["choices"][0]
                text = choice["message"]["content"] or ""
                finish = choice.get("finish_reason")
            except (ValueError, KeyError, IndexError) as err:
                last_error = f"malformed response: {type(err).__name__}"
                continue

            usage = payload.get("usage") or {}
            prompt_tokens = int(usage.get("prompt_tokens", 0))
            completion_tokens = int(usage.get("completion_tokens", 0))
            cost = float(usage.get("cost", 0.0) or 0.0)
            self.usage.add(prompt_tokens, completion_tokens, cost)

            # The reasoning trap, named rather than swallowed. A reasoning
            # model can spend its entire output budget on hidden reasoning
            # tokens and return empty content with finish_reason "length",
            # billing in full. Returning "" silently makes that look like a
            # model that answered nothing, and a whole provider arm then
            # scores 0% for what is really a budget that was set too low.
            if not text.strip() and completion_tokens > 0:
                last_error = (
                    f"empty content after {completion_tokens} completion tokens "
                    f"(finish_reason={finish!r}); the output budget was consumed "
                    f"by hidden reasoning tokens — raise max_tokens or use a "
                    f"non-reasoning model"
                )
                self.usage.note_failure()
                return LlmResponse(
                    text="", model=payload.get("model", self.model),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=cost, error=last_error,
                    finish_reason=finish, raw=payload,
                )

            return LlmResponse(
                text=text, model=payload.get("model", self.model),
                prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
                cost_usd=cost, finish_reason=finish, raw=payload,
            )

        self.usage.note_failure()
        return LlmResponse(text="", model=self.model, error=last_error)


def remaining_credit() -> dict:
    """What the key has left. Check before launching a sweep, not after."""
    with httpx.Client(timeout=60, verify=False) as client:
        resp = client.get(
            f"{BASE_URL}/auth/key",
            headers={"Authorization": f"Bearer {load_key()}"},
        )
        resp.raise_for_status()
        return resp.json().get("data", {})
