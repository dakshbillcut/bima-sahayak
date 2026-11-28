"""scripts/make_report_figures.py draws every report figure from the committed result files.

Runs the script into a temporary directory (never into docs/paper/end_sem/figures) and checks that
every expected PNG and PDF and the README are produced, that the README names the key set used,
and that the v3 fallback and a v3 result file are both handled.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_report_figures",
                                               ROOT / "scripts" / "make_report_figures.py")
mrf = importlib.util.module_from_spec(_spec)
sys.modules["make_report_figures"] = mrf  # dataclasses look the module up
_spec.loader.exec_module(mrf)


def test_indian_digit_grouping():
    assert mrf.inr(261000) == "2,61,000"
    assert mrf.inr(148275.0) == "1,48,275"
    assert mrf.inr(-71750) == "−71,750"
    assert mrf.inr(32655) == "32,655"
    assert mrf.inr(999) == "999"
    assert mrf.inr(12345678) == "1,23,45,678"
    assert mrf.inr("148274.50") == "1,48,274.50"


def test_model_names_match_the_house_names():
    assert mrf.model_name("claude-fable-5-2") == "Fable 5.2"
    assert mrf.model_name("claude-haiku-4-5") == "Haiku 4.5"
    ids = ["claude-haiku-4-5", "claude-sonnet-4-6", "claude-opus-5-5", "claude-fable-5-2",
           "claude-sonnet-5-5", "claude-haiku-5-5"]
    assert [mrf.model_name(m) for m in sorted(ids, key=mrf.model_sort_key)] == [
        "Fable 5.2", "Opus 5.5", "Sonnet 5.5", "Sonnet 4.6", "Haiku 5.5", "Haiku 4.5"]


def test_v2_wait_produces_every_expected_file(tmp_path, capsys):
    out = tmp_path / "figs"
    mrf.main(["--keys", "v2_wait", "--out", str(out)])
    produced = sorted(p.name for p in out.iterdir() if p.is_file())
    assert produced == mrf.expected_files()
    assert len(mrf.STEMS) == 12
    for name in produced:
        assert (out / name).stat().st_size > 1000 or name == "README.md"
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "key set used for keyed figures: `v2_wait`" in readme
    for stem in mrf.STEMS:
        assert f"`{stem}.png`" in readme
    assert "results/b3_review_grid.json -> grid.v2_wait" in readme
    assert "NOTE" not in capsys.readouterr().out


def _copy_results(dst: Path) -> None:
    for name in ("review_award_lines.json", "review_rd.json", "paper_tables.json",
                 "b3_review_grid.json", "b3_rescore_medical.json",
                 "gate_interval_position_v1icu.json"):
        shutil.copy(ROOT / "results" / name, dst / name)


def test_v3_falls_back_to_v2_wait_with_a_note(tmp_path, capsys):
    res = tmp_path / "results"
    res.mkdir()
    _copy_results(res)
    src = mrf.resolve_keyset("v3", res, None, None, notes := [])
    assert src.keyset == "v2_wait"
    assert len(notes) == 1 and "v2_wait instead" in notes[0]
    assert "NOTE: key set v3 requested" in capsys.readouterr().out


def test_v3_result_file_is_used_when_present(tmp_path):
    res = tmp_path / "results"
    res.mkdir()
    _copy_results(res)
    grid = json.loads((res / "b3_review_grid.json").read_text(encoding="utf-8"))
    rescore = json.loads((res / "b3_rescore_medical.json").read_text(encoding="utf-8"))
    # A stand-in for AV3's file: the v2_wait scores under the name "v3".
    (res / "b3_keys_v3.json").write_text(json.dumps({
        "grid": {"v3": grid["grid"]["v2_wait"]},
        "headline": {"v3": rescore["headline"]["v2_wait"]}}), encoding="utf-8")
    src = mrf.resolve_keyset("v3", res, None, None, notes := [])
    assert src.keyset == "v3" and not notes
    assert src.grid_file.name == "b3_keys_v3.json" and src.effort_file.name == "b3_keys_v3.json"
    out = tmp_path / "figs"
    mrf.main(["--keys", "v3", "--results-dir", str(res), "--out", str(out), "--only", "5.2,7.4,7.5"])
    assert sorted(p.name for p in out.iterdir()) == sorted(
        f"{s}.{e}" for s in ("fig_5_2_engine_stages", "fig_7_4_test_set_grid",
                             "fig_7_5_gate_perturbations") for e in ("png", "pdf"))


def test_stage_order_follows_the_key_set():
    old = mrf.stage_rows("v2_wait")[1]
    new = mrf.stage_rows("v3")[1]
    assert "Sum-insured" in old[1] and "Deductible" in old[2] and "Co-payment" in old[3]
    assert "Deductible" in new[1] and "Co-payment" in new[2] and "Sum-insured" in new[3]


def test_default_run_follows_the_owners_split(tmp_path, capsys):
    """Owner, 28 Nov: Figure 7.4 leads with v2_wait (the rules the models were given) with v3
    beside it; Figure 5.2 draws the engine's order (v3); Figure 7.5 stays on the settled gate file
    and the README says whether the v3 gate study gives the same counts."""
    out = tmp_path / "figs"
    mrf.main(["--out", str(out)])
    assert sorted(p.name for p in out.iterdir() if p.is_file()) == mrf.expected_files()
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "key set used for keyed figures: `v2_wait`" in readme
    assert "Key set beside (markers in Figure 7.4): `v3`" in readme
    assert "Stage order in Figure 5.2: key set `v3` (wording order" in readme
    assert "results/b3_review_grid_v3.json -> grid.v3" in readme
    assert "v2_wait (bars); v3 beside (markers)" in readme
    assert "results/gate_interval_position_v1icu.json -> summary.caught" in readme
    assert "Figure 7.5 check: results/gate_interval_position_v3.json (wording order) gives the " \
           "same counts as results/gate_interval_position_v1icu.json" in readme
    assert "results/b4_rescore_v3.json -> arms.<arm>.v3" in readme
    assert "NOTE" not in capsys.readouterr().out


def test_figure_7_6_reads_the_v3_rescore_and_falls_back(tmp_path, capsys):
    res = tmp_path / "results"
    res.mkdir()
    _copy_results(res)
    ctx = mrf.Context(res, mrf.load_b3("v2_wait", res), None, notes := [])
    path, summ, keypath, _ = mrf.b4_source(ctx)
    assert path.name == "paper_tables.json" and len(notes) == 1
    assert "NOTE: results/b4_rescore_v3.json not found" in capsys.readouterr().out
    shutil.copy(ROOT / "results" / "b4_rescore_v3.json", res / "b4_rescore_v3.json")
    ctx = mrf.Context(res, mrf.load_b3("v2_wait", res), None, [])
    path, summ, keypath, _ = mrf.b4_source(ctx)
    assert path.name == "b4_rescore_v3.json" and keypath == "arms.<arm>.v3"
    gate = summ["anthropic/deterministic_gate"]
    assert (gate["n_draft_wrong"], gate["flagged_wrong"], gate["false_alarms"]) == (55, 40, 0)
    ctx.b4_keys = "v1"
    assert mrf.b4_source(ctx)[0].name == "paper_tables.json"


def test_beside_key_set_is_optional(tmp_path, capsys):
    res = tmp_path / "results"
    res.mkdir()
    _copy_results(res)
    main = mrf.load_b3("v2_wait", res)
    assert mrf.resolve_beside("none", main, res, notes := []) is None and not notes
    assert mrf.resolve_beside("v2_wait", main, res, notes) is None and not notes
    assert mrf.resolve_beside("v1", main, res, notes).keyset == "v1" and not notes
    # No v3 file in this results directory: the markers are left out, with a note.
    assert mrf.resolve_beside("v3", main, res, notes) is None
    assert len(notes) == 1 and "markers left out" in notes[0]
    assert "NOTE: key set v3 requested beside the bars" in capsys.readouterr().out
