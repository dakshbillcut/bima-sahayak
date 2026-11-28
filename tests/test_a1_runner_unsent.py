"""Silent bug 23: calls stopped by ``--budget`` are named as not sent.

R5 PAL v4 showed 39% exact and 54% unparsed; the rows said "stopped: budget
reached", so the calls had never been sent and the arm was not a result.
Known answer: 2 stopped calls in a cell of 5 give a warning naming 2 of 5; a
cell with no stopped call gives none.
"""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

from bima.models.deduction_a1 import score

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_a1_scaled", ROOT / "scripts" / "run_a1_scaled.py")
a1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a1)


def _cell(stopped: int, total: int) -> list:
    rows = [score("pal", f"C{i}", None, Decimal("100"), error="stopped: budget reached")
            for i in range(stopped)]
    rows += [score("pal", f"C{i}", Decimal("100"), Decimal("100"))
             for i in range(stopped, total)]
    return rows


def test_stopped_calls_are_reported_as_not_sent():
    warning = a1.unsent_warning("pal@anthropic#v4", _cell(2, 5), 1.5)
    assert warning is not None
    assert "2 of 5 calls NOT SENT" in warning and "--budget 1.5" in warning
    assert "not results" in warning


def test_a_parse_failure_is_not_a_budget_stop():
    rows = _cell(0, 4) + [score("pal", "C9", None, Decimal("100"), error="no number parsed")]
    assert a1.unsent_warning("pal@anthropic", rows, 1.5) is None
