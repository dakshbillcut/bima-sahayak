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
