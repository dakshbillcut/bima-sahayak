"""The reconciliation's helpers, on hand-made ledgers."""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("spend_reconciliation", ROOT / "scripts" / "spend_reconciliation.py")
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)


def settle(utc, task, cost, model="claude-haiku-5-5", **kw):
    return {"event": "settle", "utc": utc, "task": task, "cost_usd": cost, "model": model, "id": utc, **kw}


def test_providers():
    assert sr.provider("anthropic/claude-haiku-4.5", {}) == "OpenRouter"
    assert sr.provider("claude-opus-5-5", {}) == "Anthropic (direct)"
    assert sr.provider("bulbul:v4-flash", {}) == "Sarvam (direct)"
    assert sr.provider("saaras:v4", {}) == "Sarvam (direct)"
    assert sr.provider("claude ladder", {"estimated_outside_ledger": True}) == "Anthropic (estimated, outside ledger)"


def test_a_quoted_total_is_located_and_the_gap_explained():
    st = [settle("2026-11-15T21:00:00", "R5", "10.004"),
          settle("2026-11-15T21:10:00", "oct22", "5.00"),       # running 15.004 -> quoted "$15.00"
          settle("2026-11-15T22:00:00", "A4A5_claims", "2.50"),
          settle("2026-11-15T22:01:00", "B8", "0.50"),          # running 18.004 -> quoted "$18.00"
          settle("2026-11-16T01:00:00", "B7", "1.00")]
    i1, t1 = sr.when_reached(st, Decimal("15.00"))
    i2, t2 = sr.when_reached(st, Decimal("18.00"))
    assert (i1, i2) == (1, 3) and t2 - t1 == Decimal("3.00")
    assert sr.window(st, i1, i2) == {"A4A5_claims": (Decimal("2.50"), 1), "B8": (Decimal("0.50"), 1)}
    assert sr.when_reached(st, Decimal("99.99")) is None
