"""paper_tables.json must come out the same however many times it is built.

Silent bug 21: merge_paper_tables.py read the Phase 2 tables out of its own
previous output and moved them under new keys. A second run found nothing left
to move and wrote both Phase 2 blocks as {}. No error; the file the paper is
regenerated from simply lost the B2, A3 and B1 tables.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "merge_paper_tables", ROOT / "scripts" / "merge_paper_tables.py")
merge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(merge)

PHASE2 = {
    "A1": {"n_claims": 12}, "B4": {"n_claims": 26},
    "B2": {"n": 2308}, "A3": {"n": 353}, "B1": {"n_queries": 200},
    "_provenance": {"script": "analyse_phase2.py"},
}


def _setup(tmp_path: Path) -> tuple[Path, Path]:
    results, runs = tmp_path / "results", tmp_path / "runs"
    results.mkdir()
    runs.mkdir()
    (results / merge.PHASE2).write_text(json.dumps(PHASE2), encoding="utf-8")
    return results, runs


def test_phase2_tables_survive_a_second_merge(tmp_path):
    results, runs = _setup(tmp_path)
    first = merge.build(results, runs)
    # The real script writes its output where the next run could read it.
    (results / "paper_tables.json").write_text(json.dumps(first), encoding="utf-8")
    second = merge.build(results, runs)

    assert second == first
    assert second["phase2_underpowered"] == {"A1": {"n_claims": 12},
                                             "B4": {"n_claims": 26}}
    assert set(second["phase2_current"]) == {"B2", "A3", "B1"}


def test_missing_phase2_file_gives_empty_blocks_not_an_error(tmp_path):
    results, runs = tmp_path / "results", tmp_path / "runs"
    results.mkdir()
    runs.mkdir()
    built = merge.build(results, runs)
    assert built["phase2_underpowered"] == {} and built["phase2_current"] == {}


def test_leakage_audit_marks_the_phase2_a3_table(tmp_path):
    results, runs = _setup(tmp_path)
    (results / "a3_leakage_audit.json").write_text(
        json.dumps({"leakage": {"premise_in_train": 212}}), encoding="utf-8")
    built = merge.build(results, runs)
    assert "caveat" in built["phase2_current"]["A3"]
    assert built["A3_leakage_audit"]["leakage"]["premise_in_train"] == 212
