"""Owner decision L6 (27 Nov 2026): 130 specs stay parsed on disk; the demo
library leaves out the 8 that are not hospitalisation products and labels the
8 add-ons as riders; V1's headline summary is on the 110 standalone products."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bima import library
from bima.personal import policy

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "data" / "policy_specs" / "wordings"
LINES = json.loads((ROOT / "results" / "spec_product_lines.json").read_text(encoding="utf-8"))
#: The 8, from Track B's verdicts (scripts/check_spec_product_lines.py).
NOT_HOSPITALISATION = {
    "f51eba4384f42273",  # Star Accident Trauma Care (PA)
    "4c5439cf92ec43d6",  # Care Group Secure (PA)
    "a4735bee7caea6dc",  # Care Secure (PA)
    "60e1958726019987",  # Niva Bupa Saral Suraksha Bima (PA)
    "2d6e5c42a7a2faff",  # Oriental drone policy
    "5746b6b0730da2e3",  # Star Out Patient Care
    "e23b442094d63eb5",  # Star Group OPD Care (CIS)
    "88228777c86faaa7",  # Star Group OPD Care (wording)
}


def test_all_130_specs_stay_on_disk_and_are_classified():
    ids = {json.loads(p.read_text(encoding="utf-8"))["doc_id"] for p in SPECS.glob("*.json")}
    assert len(ids) == 130
    assert {library.product_line(i) for i in ids} <= set(LINES["by_category"])
    assert sum(library.is_standalone(i) for i in ids) == 110
    assert sum(library.is_rider(i) for i in ids) == 8


def test_exactly_the_eight_leave_the_demo_library():
    hidden = {r["doc_id"] for r in policy._index() if not r["shown"]}
    assert hidden == NOT_HOSPITALISATION


@pytest.mark.parametrize("query", ["secure", "accident trauma", "opd", "drone", "saral"])
def test_search_does_not_return_a_hidden_spec(query):
    assert not {h["doc_id"] for h in policy.search_library(query, 50)} & NOT_HOSPITALISATION


def test_a_hidden_spec_is_not_searchable_but_still_loads_by_its_exact_id():
    # Listed nowhere, but the A2 evaluation and the term-flag library hold
    # these ids and must keep working.
    assert not any(h["doc_id"] == "a4735bee7caea6dc" for h in policy.search_library("care", 200))
    assert policy.load_spec("a4735bee7caea6dc") is not None


def test_add_ons_are_labelled_riders_in_search():
    hits = policy.search_library("extra protect", 20)
    assert hits and all(h["rider"] and h["product_line"] == "add_on" for h in hits)
    assert "rider" in hits[0]["product_line_label"]


def test_an_unclassified_spec_is_shown_not_hidden():
    assert library.in_demo_library("0000000000000000")
    assert library.product_line("0000000000000000") == "unclassified"


def test_v1_listing_leaves_out_the_eight_and_labels_riders():
    from bima.api import policies
    body = policies.listing({})
    if not body.get("available"):
        pytest.skip("run scripts/run_policy_scores.py first")
    ids = {r["doc_id"] for r in body["policies"]}
    assert not ids & NOT_HOSPITALISATION
    assert len(ids) == 122
    assert sum(r["rider"] for r in body["policies"]) == 8


def test_v1_headline_summary_is_on_the_110():
    path = ROOT / "results" / "v1_scores.json"
    if not path.exists():
        pytest.skip("run scripts/run_policy_scores.py first")
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["summary"]["n_specs"] == 110 and body["summary"]["n_parsed"] == 130
    assert body["summary_all_parsed"]["n_specs"] == 130
    assert all("product_line" in p for p in body["policies"])
