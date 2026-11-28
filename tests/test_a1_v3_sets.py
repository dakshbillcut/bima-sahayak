"""The A1 v3 sets (reports/A1_v3_prereg.md) load, match their committed hashes,
regenerate identically, and leave the v2 runner as it was."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import a1_step5_scoring as sc  # noqa: E402
import eval_a1_v2 as runner  # noqa: E402
import make_a1_step5_sets as s5  # noqa: E402

BENCH = ROOT / "data" / "benchmarks" / "a1_v3"


def _load(name):
    return json.loads((BENCH / name).read_text(encoding="utf-8"))


def test_v3_sets_load_and_match_the_preregistered_hashes():
    got = runner.check_v3_sets()
    assert got["a1_dialogues.json"] == {"n": 50, "sha256": runner.V3_SHA["a1_dialogues.json"]}
    assert got["a1_explainer_questions.json"]["n"] == 500
    prereg = (ROOT / "reports" / "A1_v3_prereg.md").read_text(encoding="utf-8")
    for sha in runner.V3_SHA.values():
        assert sha in prereg


def test_v3_composition():
    d = _load("a1_dialogues.json")
    assert sum(r["lang"] == "en" for r in d["dialogues"]) == 25
    assert all(r["turns"][-1]["intent"] == "profile" for r in d["dialogues"])
    q = _load("a1_explainer_questions.json")
    assert q["counts"] == {"field": 200, "hindi": 50, "scenario": 200, "unanswerable": 50}
    sx = [x for x in q["items"] if x.get("subset") == "extra"]
    assert len(sx) == 150 and sum(x["complete"] for x in sx) == 75
    for x in sx:
        assert x["expected"] == "ask_for_inputs"
        assert (not x["scenario"]["missing"]) == x["complete"]
        if x["complete"]:
            e = x["scenario"]["engine"]
            assert int(e["policy_pays"]) + int(e["you_pay"]) == int(e["bill"])


def test_sex_is_scored_only_where_the_generator_stated_it():
    for r in _load("a1_dialogues.json")["dialogues"]:
        hows = r["generator"]["sex_stated_by"]
        assert len(hows) == len(r["expected"]["members"])
        for m, how in zip(r["expected"]["members"], hows, strict=True):
            assert ("sex" in m) == (how in ("relation", "grammar", "explicit"))


def test_scenario_inputs_are_read_as_amounts_by_the_scorer():
    for x in _load("a1_explainer_questions.json")["items"]:
        if x["set"] == "scenario":
            want = {v for k, v in x["scenario"]["inputs"].items() if k != "days"}
            got = {int(f.value) for f in sc.figures(x["question"]) if f.kind == "amount"}
            assert want <= got, x["id"]


@pytest.mark.skipif(not s5.LINES.exists(), reason="needs the parsed policy specs")
def test_v3_sets_regenerate_identically():
    import make_a1_v3_sets as v3

    from bima.engine.claims import stage_order
    d = v3.dialogues()
    # The locked set's engine figures were computed in the cap-first stage order
    # (the default until the owner's wording-order decision of 28 Nov).
    with stage_order("cap_first"):
        body = v3.build()
    v3.check_new(body["items"], d["dialogues"])
    assert s5.sha256(d["dialogues"]) == runner.V3_SHA["a1_dialogues.json"]
    assert s5.sha256(body["items"]) == runner.V3_SHA["a1_explainer_questions.json"]


def test_v2_config_is_unchanged():
    assert runner.V2["BENCH"] == ROOT / "data" / "benchmarks" / "a1_v2"
    assert runner.V2["RUNS"] == ROOT / "runs" / "a1_v2"
    assert runner.V2["OUT"] == ROOT / "results" / "a1_v2_eval.json"
    assert runner.SETS["v2"] is runner.V2
    v2q = json.loads((runner.V2["BENCH"] / "a1_explainer_questions.json")
                     .read_text(encoding="utf-8"))
    assert v2q["sha256_of_items"] == s5.sha256(v2q["items"]) == (
        "9ac3ca7cb373121a16cd29706133c1eece0facd792746b832dd43c54850d9649")
