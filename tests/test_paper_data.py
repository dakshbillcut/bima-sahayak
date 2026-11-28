"""docs/paper/figures_data/*.csv must be what scripts/make_paper_data.py makes from the result files now.

If a result file changes, re-run ``python scripts/make_paper_data.py`` (and say so in the run's report).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_paper_data", ROOT / "scripts" / "make_paper_data.py")
mpd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mpd)


@pytest.mark.parametrize("name", sorted(mpd.TABLES))
def test_csv_matches_the_result_files(name):
    rows, cols, _, _ = mpd.TABLES[name]()
    path = mpd.OUT / name
    assert path.exists(), f"{name} missing: run scripts/make_paper_data.py"
    assert path.read_bytes() == mpd.to_csv(rows, cols), f"{name} is stale: run scripts/make_paper_data.py"


def test_known_values_come_through():
    # Values as published in reports/B3_results.md and reports/B2_A3_v3_results.md.
    b3 = {(r["model"], r["method"]): r for r in mpd.b3_ladder()[0]}
    assert (b3[("Fable 5.2", "pal")]["exact"], b3[("Fable 5.2", "pal")]["n"]) == (297, 300)
    assert b3[("Haiku 4.5", "direct")]["rate"] == 0.08
    v3 = {r["arm"]: r for r in mpd.a3_v3_arms()[0]}
    assert v3["3_shot@claude-opus-5-5"]["macro_f1"] == 0.7932
    assert v3["ModernBERT-large"]["ci_lo"] == 0.6901
    fig2 = {r["test_set"]: r for r in mpd.a3_by_test_set()[0]}
    assert fig2["Phase 2 clean subset"]["best_prompted"] == "zero_shot@anthropic"
    total = next(r for r in mpd.corpus()[0] if r["label"] == "Total")
    assert (total["rows"], total["health"], total["life"], total["other"]) == (15305, 3254, 11441, 610)


def test_b6_human_test_table_reads_the_two_annotator_gold():
    # Values as published in reports/HEADLINE_NUMBERS.md N-B6-9b (shipped classifier, adjudicated gold of the
    # two annotators, test set; results/b6_gold_scores.json). The interim-gold values (N-B6-9) are superseded.
    rows = {(r["arm"], r["flag"]): r for r in mpd.b6_human_test()[0]}
    amb = rows[("classifier", "ambiguous")]
    assert (amb["tp"], amb["fp"], amb["fn"], amb["clauses"]) == (4, 25, 3, 185)
    disc = rows[("classifier", "discretionary")]
    assert (disc["tp"], disc["fp"], disc["fn"], disc["clauses"]) == (5, 5, 2, 186)
    hid = rows[("classifier", "hidden_limitation")]
    assert (hid["tp"], hid["fp"], hid["fn"]) == (2, 11, 5)
    assert ("rule_D1", "undefined_term") in rows and ("rule_D1", "ambiguous") not in rows


def test_csv_writer_on_a_hand_made_table():
    assert mpd.to_csv([{"a": 1, "b": None}, {"a": "x,y", "b": 0.5}], ["a", "b"]) == b'a,b\n1,\n"x,y",0.5\n'
