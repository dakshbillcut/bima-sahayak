"""An LlmClient whose every call goes through the spend ledger.

``bima.models.llm.LlmClient`` predates the ledger. This subclass reserves a
conservative estimate before each call, sends it, and settles the cost the
provider reports, so a research runner written against ``LlmClient`` can be
put under a task's cap without editing the runner:

    import bima.models.llm as llm
    llm.LlmClient = ledgered_client("R5", track="B")   # before importing the runner

A refusal by the ledger does not raise out of a worker thread (which would
lose the whole run's results); it comes back as a failed response with the
reason, and the runner records it like any other failure.

Settling a failure: an HTTP status error (402, 429, 4xx/5xx) was not billed,
so it settles at zero; a call that died some other way (timeout, dropped
connection) may have been billed, so it settles at its estimate.
"""
from __future__ import annotations

import os
from decimal import Decimal

from ..models.llm import LlmClient, LlmResponse
from .budget import BudgetError, Ledger, estimate_usd

#: $ per million tokens (input, output), from the providers' published price
#: lists via OpenRouter, used only for the pre-call reservation; the settled
#: figure is always the cost OpenRouter reports for the call.
PRICES: dict[str, tuple[float, float]] = {
    "anthropic/claude-haiku-4.5": (1.00, 5.00),
    "google/gemini-2.5-flash-lite": (0.10, 0.40),
    "openai/gpt-5-nano": (0.05, 0.40),
}
DEFAULT_PRICE = (3.00, 15.00)   # unknown model: assume an expensive one


def _not_billed(error: str | None) -> bool:
    return bool(error) and (error.startswith("HTTP ") or error.startswith("429"))


#: An image part counted as this many characters when estimating (about 2,000
#: tokens at 4 characters a token): a page-sized image is 1,000–1,600 tokens on
#: the models used here, so the estimate stays on the high side.
IMAGE_CHARS = 8_000


def prompt_chars(prompt: str | list) -> int:
    """Characters for the estimate: a plain prompt, or OpenAI-style content parts."""
    if isinstance(prompt, str):
        return len(prompt)
    total = 0
    for part in prompt:
        if part.get("type") == "text":
            total += len(part.get("text", ""))
        elif part.get("type") == "image_url":
            total += IMAGE_CHARS
    return total


def ledgered_client(task: str, *, track: str | None = None,
                    approval: str | None = None, ledger: Ledger | None = None):
    """A drop-in LlmClient class bound to one budget task."""
    book = ledger or Ledger()

    class LedgeredClient(LlmClient):
        def complete(self, prompt: str | list, *, system: str | None = None,
                     max_tokens: int = 2_000, temperature: float = 0.0,
                     json_mode: bool = False) -> LlmResponse:
            price_in, price_out = PRICES.get(self.model, DEFAULT_PRICE)
            chars = prompt_chars(prompt) + len(system or "")
            estimate = estimate_usd(chars, max_tokens, input_per_million=price_in,
                                    output_per_million=price_out)
            try:
                rid = book.reserve(task, estimate, model=self.model,
                                   purpose=os.environ.get("BIMA_LEDGER_PURPOSE", ""),
                                   track=track, approval=approval)
            except BudgetError as refusal:
                self.usage.note_failure()
                return LlmResponse(text="", model=self.model,
                                   error=f"refused by spend ledger: {refusal}")
            try:
                response = super().complete(prompt, system=system, max_tokens=max_tokens,
                                            temperature=temperature, json_mode=json_mode)
            except BaseException:
                book.settle(rid, estimate, note="exception during call")
                raise
            if response.cost_usd and response.cost_usd > 0:
                book.settle(rid, Decimal(str(response.cost_usd)),
                            prompt_tokens=response.prompt_tokens,
                            completion_tokens=response.completion_tokens)
            elif _not_billed(response.error):
                book.settle(rid, 0, note=f"not billed: {response.error[:80]}")
            elif response.error:
                book.settle(rid, estimate, note=f"charged at estimate: {response.error[:80]}")
            else:
                book.settle(rid, 0, note="provider reported no cost")
            return response

    LedgeredClient.__name__ = f"LedgeredClient[{task}]"
    return LedgeredClient
