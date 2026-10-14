"""Results files must not collide between differently-configured runs.

Two invocations of `run_a1_scaled.py` -- a 150-claim two-provider run and a
five-paraphrase variation study -- both wrote to `runs/a1_scaled/results.json`.
The second replaced the first with no error and no warning, and the only
surviving record of a $5.83 run was its console log.

The fix is that the filename carries the configuration. These tests pin both
halves of it: distinct configurations get distinct names, and identical ones
are refused rather than silently overwritten.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _stem(claims: int, repeats: int, variants: int, providers) -> str:
    """The naming rule, as `run_a1_scaled.py` applies it."""
    return f"n{claims}_r{repeats}_v{variants}_" + "-".join(sorted(providers))


def test_the_two_runs_that_actually_collided_now_get_different_names():
    main = _stem(150, 2, 1, ["anthropic", "google"])
    variation = _stem(150, 1, 5, ["google"])
    assert main != variation
    assert main == "n150_r2_v1_anthropic-google"
    assert variation == "n150_r1_v5_google"


def test_every_configuration_axis_changes_the_name():
    base = _stem(150, 2, 1, ["anthropic", "google"])
    assert _stem(100, 2, 1, ["anthropic", "google"]) != base, "claims"
    assert _stem(150, 3, 1, ["anthropic", "google"]) != base, "repeats"
    assert _stem(150, 2, 5, ["anthropic", "google"]) != base, "variants"
    assert _stem(150, 2, 1, ["google"]) != base, "providers"


def test_provider_order_does_not_change_the_name():
    """The same run named two ways would defeat the overwrite guard."""
    assert (_stem(150, 2, 1, ["google", "anthropic"])
            == _stem(150, 2, 1, ["anthropic", "google"]))


def test_the_runner_refuses_to_overwrite_without_the_flag():
    """Read from the source, so the guard cannot be deleted unnoticed."""
    src = (ROOT / "scripts" / "run_a1_scaled.py").read_text(encoding="utf-8")
    assert "REFUSING TO OVERWRITE" in src
    assert "--overwrite" in src
    assert 'out_path = OUT / f"{stem}.json"' in src


def test_the_naming_rule_in_the_runner_matches_this_one():
    """If the runner's rule drifts from the rule tested here, these tests
    stop protecting anything."""
    src = (ROOT / "scripts" / "run_a1_scaled.py").read_text(encoding="utf-8")
    assert 'f"n{args.claims}_r{args.repeats}_v{variants}_"' in src
    assert '"-".join(sorted(targets))' in src


def test_both_phase5_runs_are_on_disk_under_distinct_names():
    """The recovery itself, pinned: the variation study's data survives and
    the main run's console log was preserved beside it."""
    # runs/ is gitignored; Phase 5's live in the checkout BIMA_DATA_ROOT names.
    import os
    out = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "runs" / "a1_scaled"
    if not out.exists():
        import pytest
        pytest.skip("Phase 5 outputs not present in this checkout")
    names = {p.name for p in out.iterdir()}
    assert "n150_r1_v5_google.json" in names
    assert "results.json" not in names, (
        "the colliding filename is back; two runs will overwrite again")


# ---------------------------------------------------------------------------
# Silent bug 16: the same failure one level up. `run_contamination.py` writes
# one top-level block per probe to a single results file. Run with --recency it
# built a fresh dict holding only that block and wrote the whole file, which
# deleted the guided-completion probe. Nothing errored; the file that came back
# was valid JSON with a fresh provenance stamp, simply missing a $0.85 run.
# ---------------------------------------------------------------------------

def _merge_json():
    from bima.runprov import merge_json
    return merge_json


def test_merge_keeps_blocks_this_run_did_not_produce(tmp_path):
    merge_json = _merge_json()
    out = tmp_path / "r.json"
    merge_json(out, {"guided": {"gap": -0.0037}}, script=__file__, seed=1)
    merge_json(out, {"recency": {"gap": 0.0158}}, script=__file__, seed=1)

    import json
    body = json.loads(out.read_text(encoding="utf-8"))
    assert body["guided"] == {"gap": -0.0037}, (
        "the second run destroyed the first run's block -- this is bug 16")
    assert body["recency"] == {"gap": 0.0158}


def test_merge_replaces_a_block_that_was_rerun(tmp_path):
    """Preserving untouched blocks must not also freeze re-run ones."""
    merge_json = _merge_json()
    out = tmp_path / "r.json"
    merge_json(out, {"guided": {"gap": 0.1}}, script=__file__, seed=1)
    merge_json(out, {"guided": {"gap": 0.2}}, script=__file__, seed=1)

    import json
    assert json.loads(out.read_text(encoding="utf-8"))["guided"] == {"gap": 0.2}


def test_merge_records_who_wrote_what(tmp_path):
    """A merged file must still say which run produced the older blocks."""
    merge_json = _merge_json()
    out = tmp_path / "r.json"
    merge_json(out, {"guided": {}}, script=__file__, seed=1)
    merge_json(out, {"recency": {}}, script=__file__, seed=1)

    import json
    body = json.loads(out.read_text(encoding="utf-8"))
    history = body["_provenance_history"]
    assert len(history) == 1
    assert history[0]["wrote"] == ["guided"]
    assert "utc" in history[0] or "timestamp" in history[0] or history[0]


def test_merge_survives_a_corrupt_existing_file(tmp_path):
    """A half-written file must not stop the next run from recording its own."""
    merge_json = _merge_json()
    out = tmp_path / "r.json"
    out.write_text("{not json", encoding="utf-8")
    merge_json(out, {"guided": {"gap": 1}}, script=__file__, seed=1)

    import json
    assert json.loads(out.read_text(encoding="utf-8"))["guided"] == {"gap": 1}


def test_the_contamination_runner_merges_rather_than_replaces():
    """Read from the source, so the fix cannot be reverted unnoticed."""
    src = (ROOT / "scripts" / "run_contamination.py").read_text(encoding="utf-8")
    assert "merge_json(OUT, out," in src, (
        "the contamination runner replaces its whole results file again")
    assert "write_json(OUT, out," not in src


def test_all_three_contamination_probes_are_on_disk_together():
    """The recovery itself, pinned."""
    out = ROOT / "results" / "contamination.json"
    if not out.exists():
        import pytest
        pytest.skip("Phase 4 outputs not present in this checkout")
    import json
    body = json.loads(out.read_text(encoding="utf-8"))
    for block in ("date_split", "guided_completion", "recency_contrast"):
        assert block in body, f"{block} was destroyed by a later probe run"


# ---------------------------------------------------------------------------
# Silent bug 17: an exhausted account looks exactly like a smaller sample.
# The guided probe kept calling for half an hour after the credits ran out.
# Every call returned HTTP 402, every award after the 82nd was dropped, and
# the summary reported n=82 with a confidence interval -- a narrower sample
# and a plausible number, with nothing anywhere saying the run had stopped
# working. The dropout was verified positionally: successes at 0..81, failures
# at 82..119, none before.
# ---------------------------------------------------------------------------

def test_the_probe_abandons_a_leg_that_cannot_make_a_call():
    src = (ROOT / "scripts" / "run_contamination.py").read_text(encoding="utf-8")
    assert "MAX_CONSECUTIVE_FAILURES" in src, (
        "a leg that fails every call will run to the end of the sample again")
    assert "consecutive_failures >= MAX_CONSECUTIVE_FAILURES" in src
    assert "consecutive_failures += 1" in src
    assert "consecutive_failures = 0" in src, (
        "the counter must reset on success, or one blip ends the leg")


def test_the_abort_threshold_is_sane():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_rc", ROOT / "scripts" / "run_contamination.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert 3 <= mod.MAX_CONSECUTIVE_FAILURES <= 25, (
        "too low ends a leg on transient blips; too high is no guard at all")


def test_failure_reasons_reach_the_results_file():
    """n dropping is only interpretable if why is recorded alongside it."""
    src = (ROOT / "scripts" / "run_contamination.py").read_text(encoding="utf-8")
    assert "failure_reasons=dict(errors)" in src
    from bima.eval.contamination import ProbeSummary
    assert "failure_reasons" in ProbeSummary.__dataclass_fields__


def test_the_recorded_run_documents_its_own_dropout():
    """The run that exposed this bug keeps its evidence."""
    out = ROOT / "results" / "contamination.json"
    if not out.exists():
        import pytest
        pytest.skip("Phase 4 outputs not present in this checkout")
    import json
    body = json.loads(out.read_text(encoding="utf-8"))
    runs = body.get("guided_completion_runs")
    assert runs, "guided runs must accumulate, not replace"
    for summary in runs[0]["summaries"]:
        assert summary["n"] + summary["n_failed"] == 120, (
            "every sampled award is either scored or counted as dropped")


def test_contamination_records_its_source_when_data_lives_elsewhere(tmp_path, monkeypatch):
    """R5 guided crashed after all its calls on ``relative_to(ROOT)``."""
    import importlib.util
    monkeypatch.setenv("BIMA_DATA_ROOT", str(tmp_path))
    spec = importlib.util.spec_from_file_location(
        "rc_paths", ROOT / "scripts" / "run_contamination.py")
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)
    assert rc.source_label(rc.AWARDS) == "data/processed/awards.jsonl"
