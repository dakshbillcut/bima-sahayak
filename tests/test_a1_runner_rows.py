"""Silent bug 22: the A1 runner writes each cell's rows as soon as the cell finishes.

Known answer: after two cells, the rows file holds exactly those cells' rows, in
order, each tagged with its arm, and the first cell is still there after the
second is written. Before the fix nothing was written per claim, so an
interruption lost every finished cell.
"""
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal
from pathlib import Path

from bima.models.deduction_a1 import score

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_a1_scaled", ROOT / "scripts" / "run_a1_scaled.py")
a1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a1)


def test_each_cell_is_on_disk_when_it_finishes(tmp_path):
    path = tmp_path / "run.rows.jsonl"
    path.write_text("", encoding="utf-8")
    cell1 = [score("pal", "C1", Decimal("100"), Decimal("100")),
             score("pal", "C2", Decimal("90"), Decimal("100"))]
    a1.append_rows(path, "pal@anthropic", cell1)
    first = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert [(r["arm"], r["claim_id"], r["exact"]) for r in first] == [
        ("pal@anthropic", "C1", True), ("pal@anthropic", "C2", False)]

    cell2 = [score("llm_cot", "C1", None, Decimal("100"), error="no number parsed")]
    a1.append_rows(path, "llm_cot@google", cell2)
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert [(r["arm"], r["claim_id"]) for r in rows] == [
        ("pal@anthropic", "C1"), ("pal@anthropic", "C2"), ("llm_cot@google", "C1")]
    assert rows[2]["predicted"] is None and rows[2]["error"] == "no number parsed"
