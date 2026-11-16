"""Source files hold no control characters (silent bug 29, 16 Nov 2026).

A regex written through a shell heredoc once turned word boundaries into
literal backspace bytes, so TRAVEL_TERMS never matched "travel".
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {9, 10, 13}  # tab, newline, carriage return
FILES = sorted(p for d in ("src", "scripts", "tests") for p in (ROOT / d).rglob("*.py"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_no_control_bytes(path):
    data = path.read_bytes()
    bad = sorted({b for b in data if b < 32 and b not in ALLOWED})
    assert not bad, f"control bytes {bad} in {path.name}"
