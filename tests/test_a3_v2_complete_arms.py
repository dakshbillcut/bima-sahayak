"""Silent bug 27: a prompted A3 arm cut short by its budget is not a result.

A3 v2's 3-shot Claude stopped at 165 of 351 examples when its per-arm budget
ran out, and a macro-F1 (0.704) was printed for it; the full arm scored 0.828.
Known answer: an arm covering 165 of 351 with no complete re-run stops the
analysis; with a complete re-run, the re-run is the one used.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("analyse_a3_v2",
                                               ROOT / "scripts" / "analyse_a3_v2.py")
a3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a3)


def _write(path: Path, arms: list[tuple[str, int]]) -> Path:
    path.write_text(json.dumps([{"arm": a, "n": n, "predictions": []} for a, n in arms]),
                    encoding="utf-8")
    return path


def test_an_arm_cut_short_stops_the_analysis(tmp_path):
    main = _write(tmp_path / "main.json", [("zero_shot@anthropic", 351),
                                           ("3_shot@anthropic", 165)])
    with pytest.raises(SystemExit, match="165 of 351"):
        a3.complete_prompted_arms((main, tmp_path / "missing.json"), 351)


def test_a_complete_rerun_replaces_the_cut_arm(tmp_path):
    main = _write(tmp_path / "main.json", [("zero_shot@anthropic", 351),
                                           ("3_shot@anthropic", 165)])
    rerun = _write(tmp_path / "rerun.json", [("3_shot@anthropic", 351)])
    arms = a3.complete_prompted_arms((main, rerun), 351)
    assert sorted(arms) == ["3_shot@anthropic", "zero_shot@anthropic"]
    assert arms["3_shot@anthropic"]["n"] == 351
