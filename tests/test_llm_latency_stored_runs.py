"""scripts/llm_latency_stored_runs.py: LLM seconds per call from stored run records only.

The B3 rows carry no timing (Message Batches); the only per-call timings are in the 22 Oct
pilot. The script must find timing fields where they exist, report none where they do not,
and summarise per model and method without inventing a figure.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "llm_latency_stored_runs", ROOT / "scripts" / "llm_latency_stored_runs.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_timing_fields_are_found_by_name_and_only_numeric_ones_count():
    m = _load()
    assert m.timing_fields({"seconds": 1.2, "cost": 0.1, "latency_ms": 5}) == ["latency_ms", "seconds"]
    assert m.timing_fields({"in": 10, "out": 5, "raw": "12 seconds"}) == []
    assert m.timing_fields({"seconds": None}) == []


def test_rows_without_timing_report_none(tmp_path):
    m = _load()
    p = tmp_path / "rows.jsonl"
    p.write_text("\n".join(json.dumps({"model": "x", "method": "pal", "cost": 0.1, "pred": 1})
                           for _ in range(3)), encoding="utf-8")
    s = m.scan_rows(p)
    assert s == {"rows": 3, "rows_with_timing": 0, "timing_fields": []}


def test_summary_per_model_and_method_uses_median_and_range():
    m = _load()
    rows = [{"model": "a", "method": "pal", "seconds": s} for s in (3.0, 1.0, 2.0)]
    rows += [{"model": "a", "method": "llm_direct", "seconds": 4.0}]
    out = m.summarise(rows)
    assert out["a"]["pal"] == {"n": 3, "median": 2.0, "min": 1.0, "max": 3.0}
    assert out["a"]["llm_direct"] == {"n": 1, "median": 4.0, "min": 4.0, "max": 4.0}
    assert out["a"]["all_settlement_methods"]["n"] == 4
