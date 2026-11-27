"""docs/prompts/*.prompt.txt must be the prompts the code sends, word for word.

If this fails after a deliberate prompt change, re-run ``python scripts/extract_prompts.py`` and say in
the run's report that the prompt changed. Never edit a .prompt.txt file by hand.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("extract_prompts", ROOT / "scripts" / "extract_prompts.py")
ep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ep)

PRESENT = [e for e in ep.REGISTRY if (ROOT / e["source"]).exists()]


@pytest.mark.parametrize("entry", PRESENT, ids=[e["id"] for e in PRESENT])
def test_extracted_prompt_matches_the_code(entry):
    path = ep.out_path(entry)
    assert path.exists(), f"{path.name} missing: run scripts/extract_prompts.py"
    head, stored = ep.split_file(path.read_text(encoding="utf-8"))
    body, _ = ep.body_for(entry)
    assert stored == body, f"{entry['source']} changed its prompt; re-run scripts/extract_prompts.py"
    assert f"# Body SHA-256: {ep.body_hash(body)}" in head


def test_every_present_entry_is_in_the_manifest():
    import json
    m = json.loads((ep.OUT / "MANIFEST.json").read_text(encoding="utf-8"))
    assert {e["id"] for e in m["entries"]} == {e["id"] for e in PRESENT}


def test_segments_and_values_on_a_hand_made_module(tmp_path):
    src = ('A = (\n    "one "\n    "two"\n)\n'
           'B: dict[str, list[str]] = {"x": ["p", "q"]}\n'
           'def build(t):\n    return A + t\n')
    segs = ep.segments(src, ["A", "B", "build"])
    assert segs["A"][1:3] == (1, 4)
    assert segs["build"][0] == "def build(t):\n    return A + t"
    assert ep.render_value("A", "one two") == [("A (string)", "one two")]
    assert ep.render_value("B", {"x": ["p", "q"]}) == [("B['x'][0] (string)", "p"), ("B['x'][1] (string)", "q")]


def test_a_changed_prompt_is_caught(tmp_path, monkeypatch):
    (tmp_path / "scripts").mkdir()
    f = tmp_path / "scripts" / "toy.py"
    f.write_text('SYSTEM = "Be exact."\n', encoding="utf-8")
    monkeypatch.setattr(ep, "ROOT", tmp_path)
    monkeypatch.setattr(ep, "OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    entry = {"id": "toy", "title": "toy", "source": "scripts/toy.py", "symbols": ["SYSTEM"], "runs": ["r"]}
    monkeypatch.setattr(ep, "REGISTRY", [entry])
    body, _ = ep.body_for(entry)
    assert body == "===== SYSTEM (string) =====\nBe exact.\n"
    ep.out_path(entry).write_text("# head\n" + ep.SEP + "\n" + body, encoding="utf-8")
    assert ep.check() == []
    f.write_text('SYSTEM = "Be exact. Always."\n', encoding="utf-8")
    assert ep.check() == ["toy: the code's prompt differs from toy.prompt.txt"]
