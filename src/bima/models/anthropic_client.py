"""A native Anthropic client, matching `LlmClient`'s interface.

The existing `LlmClient` reaches Anthropic through OpenRouter, which is right
for cross-provider comparisons but wrong for a study *of* Anthropic models: the
model ids differ, there is a routing layer in between, and a cost figure that
includes someone else's margin cannot be compared with published pricing.

This talks to `api.anthropic.com` directly and returns the same `LlmResponse`
the rest of the A1 harness already consumes, so `deduction_a1.run_llm_method`
works unchanged.

**Cost is reported in tokens, not dollars.** Per-model prices are not hard-coded
here: a stale price table silently produces a confident wrong spend figure, and
this project has been bitten by exactly that class of bug. `usage.cost_usd`
stays 0 and `results/*.json` carries `input_tokens` and `output_tokens`, which
multiply against whatever the published rate is on the day.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .llm import LlmResponse, Usage

API = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"

#: Models this account can reach, confirmed live by
#: `scripts/probe_anthropic_models.py` on 22 October 2026. Grouped by tier so a
#: study can sample the ladder rather than every point on it.
TIERS: dict[str, list[str]] = {
    "haiku": ["claude-haiku-4-5-20251001", "claude-haiku-5-5"],
    "sonnet": ["claude-sonnet-4-6", "claude-sonnet-5", "claude-sonnet-5-5"],
    "opus": ["claude-opus-4-5-20251101", "claude-opus-4-6", "claude-opus-4-7",
             "claude-opus-4-8", "claude-opus-5", "claude-opus-5-5"],
    "fable": ["claude-fable-5", "claude-fable-5-1"],
}

ALL_MODELS = [m for tier in TIERS.values() for m in tier]

#: What `output_config.effort` accepts. Probed live, not remembered: there is
#: no "none", and sending one returns a 400 that lists exactly these.
EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass
class _Spend:
    """Token totals, thread-safe. No dollar figure: see the module docstring."""

    input_tokens: int = 0
    output_tokens: int = 0
    #: Billed inside output_tokens but returned with empty content on the
    #: 5-generation models, so they are paid for and cannot be audited.
    thinking_tokens: int = 0
    calls: int = 0
    failures: int = 0
    by_model: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, model: str, inp: int, out: int, failed: bool = False,
               thinking: int = 0) -> None:
        with self._lock:
            self.calls += 1
            self.input_tokens += inp
            self.output_tokens += out
            self.thinking_tokens += thinking
            if failed:
                self.failures += 1
            row = self.by_model.setdefault(
                model, {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                        "thinking_tokens": 0, "failures": 0})
            row["calls"] += 1
            row["input_tokens"] += inp
            row["output_tokens"] += out
            row["thinking_tokens"] += thinking
            if failed:
                row["failures"] += 1

    def snapshot(self) -> dict:
        with self._lock:
            return {"calls": self.calls, "failures": self.failures,
                    "input_tokens": self.input_tokens,
                    "output_tokens": self.output_tokens,
                    "thinking_tokens": self.thinking_tokens,
                    "by_model": {k: dict(v) for k, v in self.by_model.items()}}


class AnthropicClient:
    """One client per study, so token totals are per-study."""

    def __init__(self, model: str, *, timeout: float = 180.0,
                 max_retries: int = 3, max_tokens_default: int = 1024) -> None:
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_tokens_default = max_tokens_default
        self.spend = _Spend()
        #: Set False the first time the API rejects `temperature`. Reported by
        #: any study using this client, because a model that cannot be pinned
        #: to 0 carries sampling variance the others do not.
        self.sends_temperature = True
        #: What the API actually accepted for reasoning control, as opposed to
        #: what was asked for. A study reports this per cell: an arm labelled
        #: "direct" that silently ran with hidden reasoning is not a direct arm.
        self.thinking_mode = "not yet called"
        #: The temperature actually present in the last request body, or None
        #: if none was sent. `sends_temperature` only records whether the API
        #: ever refused one, which is not the same thing: on the effort path
        #: temperature is never offered, so it is never refused either.
        self.temperature_in_effect: float | None = None
        #: Every parameter the API refused, verbatim, so a run can be audited
        #: for silent degradation rather than trusting the label on the arm.
        self.api_notes: list[str] = []
        self._notes_lock = threading.Lock()
        # Kept so code written against LlmClient still finds `.usage`.
        self.usage = Usage()
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Put it in .env, which is "
                "gitignored; never pass it on a command line.")
        self._headers = {"x-api-key": key, "anthropic-version": VERSION,
                         "content-type": "application/json"}

    # ------------------------------------------------------------------

    def complete(self, prompt: str, *, system: str | None = None,
                 max_tokens: int | None = None, temperature: float = 0.0,
                 json_mode: bool = False,
                 effort: str | None = None) -> LlmResponse:
        """One message. Never raises: a failure is an LlmResponse with .error.

        `json_mode` is accepted and has NO API-level effect. The Messages API
        has no `response_format`, so the structured arm is tested as "the
        prompt asks for JSON" and nothing constrains the decoder.

        This is a real difference from the earlier Google runs, which used
        OpenRouter's native JSON mode, and it has to be carried into any
        comparison: a lower structured score here may be the missing
        constraint rather than the model. The study reports it.

        `effort` controls reasoning, and exists because the 5-generation models
        think by default. Without it, an arm whose prompt says "reply with only
        the number, no explanation" still runs a hidden chain of thought that
        is billed as output tokens and returned with empty content. That would
        make the direct arm a reasoning arm on the newest models only, and the
        direct-versus-CoT contrast would measure the model generation rather
        than the manipulation it is supposed to measure.

        Probed live on 22 October 2026, the off-switches are not
        interchangeable: `{"type": "disabled"}` is accepted only by
        claude-haiku-5-5, `{"type": "between_tools"}` only by
        claude-sonnet-5-5, and both are refused by claude-opus-5-5 and
        claude-fable-5-1. `{"type": "adaptive"}` with `output_config.effort`
        is accepted by all four and drives thinking tokens to zero at "low",
        so that is the one uniform lever and the only one used here.

        Whatever the API refuses is dropped and recorded in `self.api_notes`
        and `self.thinking_mode`, never silently retried into a different
        experiment than the one the caller asked for.
        """
        _ = json_mode
        if effort is not None and effort not in EFFORTS:
            raise ValueError(f"effort must be one of {EFFORTS}, got {effort!r}")
        body: dict = {
            "model": self.model,
            "max_tokens": max_tokens or self.max_tokens_default,
            "messages": [{"role": "user", "content": prompt}],
        }
        # `temperature` and adaptive thinking are mutually exclusive, which is
        # not obvious from either error message:
        #   with both:        `temperature` may only be set to 1 when thinking
        #                     is enabled or in adaptive mode
        #   5-gen, alone:     `temperature` is deprecated for this model
        # Sending both and reacting to the first refusal picked the wrong
        # parameter to drop, and left a 4-generation model that *can* be
        # pinned to 0 running unpinned. So they are never sent together, and
        # `sends_temperature` records which models accept being pinned at all.
        if effort:
            body["thinking"] = {"type": "adaptive"}
            body["output_config"] = {"effort": effort}
            self.thinking_mode = f"adaptive/effort={effort}"
        else:
            if self.sends_temperature:
                body["temperature"] = temperature
            if self.thinking_mode == "not yet called":
                self.thinking_mode = "model default"
        if system:
            body["system"] = system

        # Initialised here, not inside the loop: a 400/404 breaks out early
        # and would otherwise leave it unbound.
        payload: dict | None = None
        last_error = "no attempt made"
        # Dropping a parameter the API refused is not a retry of a failed call,
        # it is a different call, so it gets its own budget. Each negotiation
        # strictly removes a key from the body, so this cannot loop forever.
        negotiations = 0
        attempt = 0
        while attempt < self.max_retries:
            # Reflects the body about to be sent, so after the loop it says
            # what the successful call actually carried.
            self.temperature_in_effect = body.get("temperature")
            req = urllib.request.Request(
                API, data=json.dumps(body).encode(), headers=self._headers,
                method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310
                    payload = json.loads(r.read())
                break
            except urllib.error.HTTPError as exc:
                try:
                    detail = json.loads(exc.read()).get("error", {}).get(
                        "message", "")
                except Exception:                                # noqa: BLE001
                    detail = ""
                # Never include the response headers: they carry the key.
                last_error = f"HTTP {exc.code}: {detail[:160]}"
                low = detail.lower()
                if exc.code == 400 and negotiations < 3:
                    if "temperature" in low and "temperature" in body:
                        self.sends_temperature = False
                        body.pop("temperature", None)
                        self._note(f"temperature refused: {detail[:100]}")
                        negotiations += 1
                        continue
                    if (("thinking" in low or "output_config" in low
                         or "effort" in low) and "thinking" in body):
                        body.pop("thinking", None)
                        body.pop("output_config", None)
                        # Restore the pin that was withheld only to avoid the
                        # conflict above. Dropping adaptive thinking must not
                        # also cost this model its temperature control.
                        if self.sends_temperature:
                            body["temperature"] = temperature
                        self.thinking_mode = (
                            f"effort={effort} REFUSED, ran at model default "
                            f"with temperature={temperature}")
                        self._note(f"effort refused: {detail[:100]}")
                        negotiations += 1
                        continue
                if exc.code in (400, 404):
                    break                   # bad request; retrying will not help
                attempt += 1
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt * 2)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = f"{type(exc).__name__}: {str(exc)[:120]}"
                attempt += 1
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt * 2)

        if payload is None:
            self.spend.record(self.model, 0, 0, failed=True)
            return LlmResponse(text="", model=self.model, error=last_error)

        usage = payload.get("usage", {})
        inp = int(usage.get("input_tokens") or 0)
        out = int(usage.get("output_tokens") or 0)
        think = int((usage.get("output_tokens_details") or {}).get(
            "thinking_tokens") or 0)
        self.spend.record(self.model, inp, out, thinking=think)
        self.usage.prompt_tokens += inp
        self.usage.completion_tokens += out
        self.usage.calls += 1

        text = "".join(b.get("text", "") for b in payload.get("content", [])
                       if b.get("type") == "text")
        return LlmResponse(
            text=text, model=payload.get("model", self.model),
            prompt_tokens=inp, completion_tokens=out, cost_usd=0.0,
            finish_reason=payload.get("stop_reason"))

    def _note(self, message: str) -> None:
        """Record a refused parameter once, thread-safely."""
        with self._notes_lock:
            if message not in self.api_notes:
                self.api_notes.append(message)

    # ------------------------------------------------------------------

    def __enter__(self) -> AnthropicClient:
        return self

    def __exit__(self, *exc) -> None:
        return None
