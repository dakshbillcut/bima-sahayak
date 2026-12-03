"""A4's default reader for a photographed or scanned bill: Gemini 2.5 Flash-Lite on the image.

**Why this model.** Track B's B7 benchmark (``reports/B7_readers.md``) read
200 synthetic bills, each as a clean, a scanned and a poor image, with five
LLM readers and OCR + rules. Flash-Lite on the image had the best payable-
exact of the full arms, 471 of 600 (163 / 162 / 146 by quality), the best
precision on wrongful deductions (0.86), and the lowest cost: $0.1718 for 600
readings, **$0.00029 a bill** (median 2.6 s, 95th percentile 3.7 s). The
prompt below is B7's, word for word (amendment 2 of ``reports/B7_design.md``),
and the reply is read the way B7 scored it: the model gives descriptions and
amounts; each line's charge head comes from ``bima.bills.lines.classify_head``.
No number the user sees comes from the model unchecked: the lines go to the
confirmation screen, and the reconciliation compares them with the total the
model read off the page.

**When it is not used.** Offline mode (``BIMA_MODE`` is not ``online``), no
OpenRouter key, ``BIMA_BILL_READER=ocr``, the request asks to keep the bill on
this computer (``local_only``), or the call fails or the reply is not usable.
Then ``bima.bills.reader`` falls back to OCR + rules and says why.

**Privacy.** This sends the bill image to OpenRouter, which passes it to
Google. All bills measured are synthetic; a real user's bill needs their
consent and the provider's data terms. Nothing is written to disk, unless an
evaluation sets ``BIMA_BILL_VISION_CACHE`` to a directory for its replies.

**Spend.** Every call goes through the spend ledger. The product charges
``A4A5_claims``; an evaluation sets ``BIMA_BILL_READER_TASK=B7_readers``.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .lines import classify_head

MODEL = "google/gemini-2.5-flash-lite"
READER = "vision_flashlite"
PROVIDER = "OpenRouter, then Google (Gemini 2.5 Flash-Lite)"
#: B7's measured cost per bill and latency, quoted in the response.
MEASURED = {"cost_usd_per_bill": 0.00029, "seconds_median": 2.6, "seconds_p95": 3.7,
            "source": "reports/B7_readers.md (600 synthetic readings, 16 Nov 2026)"}
TEMPERATURE = 0.0
MAX_TOKENS = 4000
TIMEOUT_SECONDS = 30.0
DEFAULT_TASK = "A4A5_claims"

#: B7 amendment 2, word for word. ``tests/test_bill_vision.py`` checks it
#: against ``scripts/run_b7_llm_readers.py``.
PROMPT = (
    "You are reading a hospital bill. List every charge line on it, in order. For each line "
    "give the description exactly as printed and the amount in rupees as a number. Do not "
    "include subtotals, totals, taxes shown as totals, advances, deposits or discounts as "
    "lines. Also give the bill's printed grand total. Reply with JSON only, in this form:\n"
    '{"lines": [{"description": "...", "amount": 1234.50}], "total": 56789.00}\n'
    "If a value cannot be read, leave the line out rather than guess.")


@dataclass
class VisionResult:
    lines: list[dict] = field(default_factory=list)
    total: Decimal | None = None
    cost_usd: float = 0.0
    seconds: float = 0.0
    cached: bool = False
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error and bool(self.lines)


def parse_reply(text: str) -> tuple[list[dict], Decimal | None, str]:
    """Lines and total from a reply; ``([], None, why)`` when it is not usable JSON.

    The same rules as B7's scorer: a line needs a description and a positive
    amount; its head comes from ``classify_head``.
    """
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return [], None, "no JSON object in the reply"
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        return [], None, f"invalid JSON ({exc.msg})"
    lines = []
    for it in obj.get("lines") or []:
        try:
            amount = Decimal(str(it.get("amount")).replace(",", ""))
        except (InvalidOperation, AttributeError):
            continue
        desc = str(it.get("description") or "").strip()
        if desc and amount > 0:
            lines.append({"description": desc, "head": classify_head(desc), "amount": float(amount),
                          "qty": None, "rate": None})
    try:
        total = Decimal(str(obj.get("total")).replace(",", "")) if obj.get("total") is not None else None
    except InvalidOperation:
        total = None
    return lines, total, ""


def has_key() -> bool:
    from ..models.keyfile import load_key
    try:
        return bool(load_key())
    except RuntimeError:
        return False


def status() -> tuple[bool, str]:
    """(usable, why not). Read from the environment on every call."""
    if (os.environ.get("BIMA_BILL_READER") or "").strip().lower() == "ocr":
        return False, "BIMA_BILL_READER=ocr asks for the offline reader"
    if (os.environ.get("BIMA_MODE") or "offline").strip().lower() != "online":
        return False, "offline mode (BIMA_MODE is not online)"
    if not has_key():
        return False, "no OpenRouter key is set"
    return True, ""


def ledger_task() -> str:
    """``BIMA_BILL_READER_TASK`` (an evaluation), else ``A4A5_claims``, or
    ``demo_site`` on the live site (``budget.product_task``)."""
    from ..llm.budget import product_task
    return (os.environ.get("BIMA_BILL_READER_TASK") or product_task(DEFAULT_TASK)).strip()


def client_class(task: str):
    """An ``LlmClient`` class whose every call is reserved and settled on ``task``."""
    from ..llm.ledgered import ledgered_client
    return ledgered_client(task, track="A")


def _cache_path(data: bytes, mime: str) -> Path | None:
    folder = os.environ.get("BIMA_BILL_VISION_CACHE")
    if not folder:
        return None
    key = hashlib.sha256(json.dumps(
        {"model": MODEL, "prompt": PROMPT, "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
         "mime": mime}, sort_keys=True).encode() + hashlib.sha256(data).digest()).hexdigest()
    return Path(folder) / f"{key}.json"


def read_image(data: bytes, mime: str = "image/png") -> VisionResult:
    """One page image to lines. Never raises for a model or network failure."""
    cache = _cache_path(data, mime)
    if cache is not None and cache.exists():
        hit = json.loads(cache.read_text(encoding="utf-8"))
        lines, total, why = parse_reply(hit["text"])
        return VisionResult(lines, total, 0.0, 0.0, True, why or ("" if lines else "no lines read"))
    uri = f"data:{mime};base64," + base64.b64encode(data).decode()
    prompt = [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": uri}}]
    os.environ.setdefault("BIMA_LEDGER_PURPOSE", "A4 bill reading, vision_flashlite")
    t0 = time.perf_counter()
    try:
        with client_class(ledger_task())(model=MODEL, timeout=TIMEOUT_SECONDS, max_retries=2) as c:
            resp = c.complete(prompt, max_tokens=MAX_TOKENS, temperature=TEMPERATURE)
    except Exception as exc:                                      # noqa: BLE001
        return VisionResult(error=f"{type(exc).__name__}: {str(exc)[:120]}",
                            seconds=round(time.perf_counter() - t0, 2))
    seconds = round(time.perf_counter() - t0, 2)
    if not resp.ok:
        return VisionResult(cost_usd=resp.cost_usd, seconds=seconds, error=str(resp.error)[:160])
    if cache is not None and not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"model": MODEL, "text": resp.text, "cost_usd": resp.cost_usd}),
                         encoding="utf-8", newline="\n")
    lines, total, why = parse_reply(resp.text)
    return VisionResult(lines, total, resp.cost_usd, seconds, False,
                        why or ("" if lines else "the reply listed no lines"))
