"""Shared labelling-kit helpers."""
from __future__ import annotations

from bima.eval.kits import build_page, cohen_kappa, read_answers


def test_kappa_known_values():
    assert cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0
    assert cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0
    assert cohen_kappa([], []) is None
    assert cohen_kappa(["a", "a"], ["a", "a"]) is None


def test_page_embeds_items_and_choices_and_round_trips_csv(tmp_path):
    p = tmp_path / "k" / "index.html"
    build_page(p, kit="demo", title="Demo <kit>", intro_html="<p>hi</p>",
               items=[{"id": "x1", "html": "<p>clause</p>"}], choices=[("y", "Yes"), ("n", "No")])
    text = p.read_text(encoding="utf-8")
    assert "Demo &lt;kit&gt;" in text and '"x1"' in text and '"Yes"' in text
    csv_path = tmp_path / "demo_a.csv"
    csv_path.write_text('item_id,answer,note\n"x1","y",""\n', encoding="utf-8")
    assert read_answers(csv_path) == {"x1": {"answer": "y", "note": ""}}


def test_hand_check_hub_guideline_copy_matches_the_guideline():
    """tools/handchecks/c4.json carries the C4 guideline; it must be docs/TERM_LABELS.md as it is now
    (only the opening note on who labelled when is left out), Changes section included."""
    import json
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    from build_handcheck_hub import hub_guideline

    guideline = (root / "docs" / "TERM_LABELS.md").read_text(encoding="utf-8")
    embedded = json.loads((root / "tools" / "handchecks" / "c4.json").read_text(encoding="utf-8"))["guideline_md"]
    assert embedded == hub_guideline(guideline)
    assert "Written 11 November" not in embedded and "## Changes" in embedded


def test_hub_guideline_drops_only_the_opening_note():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from build_handcheck_hub import hub_guideline

    md = "# T\n\nWritten 11 November 2026, by people.\nMore.\n\n## Rule\n\nKeep.\n\n## Changes\n\n* 27 Nov: x.\n"
    assert hub_guideline(md) == "# T\n\n## Rule\n\nKeep.\n\n## Changes\n\n* 27 Nov: x.\n"
