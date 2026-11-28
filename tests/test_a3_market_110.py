"""A3 market flags restated on the 110 standalone hospitalisation specs (L6).

The screen and N-A3T-1 use the 123 in-patient specs of docs/TERM_FLAGS.md §1
(a file-name filter). L6 restates every coverage figure on the 110 of
results/spec_product_lines.json (category == "hospitalisation").
scripts/a3_market_on_110.py computes both, side by side.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LINES = ROOT / "results" / "spec_product_lines.json"
SPECS = ROOT / "data" / "policy_specs" / "wordings"


def _load():
    spec = importlib.util.spec_from_file_location(
        "a3_market_on_110", ROOT / "scripts" / "a3_market_on_110.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_110_are_the_hospitalisation_rows_and_nothing_else(tmp_path):
    rows = [{"spec": "a.json", "category": "hospitalisation"},
            {"spec": "b.json", "category": "add_on"},
            {"spec": "c.json", "category": "hospitalisation"},
            {"spec": "d.json", "category": "narrow_hospitalisation"}]
    lines = tmp_path / "lines.json"
    lines.write_text(json.dumps({"rows": rows}), encoding="utf-8")
    assert _load().standalone_files(lines) == ["a.json", "c.json"]


def test_flag_summary_counts_policies_and_flags():
    m = _load()
    s = m.summarise({"p1": ["co_pay", "room_cap"], "p2": [], "p3": ["co_pay"]})
    assert s["policies"] == 3 and s["with_a_flag"] == 2 and s["flags"] == 3
    assert s["by_term"] == {"co_pay": 2, "room_cap": 1}


@pytest.mark.skipif(not SPECS.exists() or not LINES.exists(), reason="no parsed specs")
def test_the_real_population_is_110_parsed_specs():
    m = _load()
    files = m.standalone_files(LINES)
    assert len(files) == 110
    assert all((SPECS / f).exists() for f in files)
