"""Suite-wide guard: no test may write to the shared spend ledger.

Each checkout's ``.env`` points ``BIMA_SPEND_LEDGER`` at the one ledger every
worktree on this machine shares. Code that charges it (the voice endpoints,
since 27 Nov 2026) runs under tests against a fake provider; without this
guard each such test would append a real-looking spend line to that file.
Every test gets a ledger of its own under ``tmp_path``; a test that needs
another path sets or deletes the variable itself.
"""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _private_spend_ledger(monkeypatch, tmp_path):
    monkeypatch.setenv("BIMA_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
