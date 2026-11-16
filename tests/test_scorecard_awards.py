"""Known-answer tests for the scorecard's award metrics."""
from __future__ import annotations

import json

import pytest

from bima.scorecard.awards import load_awards, metrics, wilson


def _a(i, insurer, outcome, line="health", text=None, grounds=(), year=2010):
    return {"award_id": str(i), "insurer": insurer, "outcome": outcome, "line": line,
            "full_text": text or f"award text {i}", "denial_grounds": list(grounds),
            "award_year": year}


def test_wilson_known_answer():
    lo, hi = wilson(41, 82)
    assert lo == pytest.approx(0.3942, abs=1e-4) and hi == pytest.approx(0.6058, abs=1e-4)
    assert wilson(0, 0) is None


def test_favour_share_excludes_settled_withdrawn_and_unknown():
    rows = ([_a(i, "Star Health & Allied Ins Co Ltd", "allowed") for i in range(3)]
            + [_a(10 + i, "Star Health", "partially_allowed") for i in range(1)]
            + [_a(20 + i, "Star Health", "dismissed") for i in range(4)]
            + [_a(30, "Star Health", "settled"), _a(31, "Star Health", "unknown"),
               _a(32, "Star Health", "withdrawn")])
    card = metrics(rows)["insurers"]["Star Health"]["lines"]["health"]
    assert card["awards"] == 11
    assert card["determined"] == 8 and card["decided_for_policyholder"] == 4
    assert card["share_for_policyholder"] == 0.5
    assert card["outcomes"]["settled"] == 1


def test_life_and_general_of_one_brand_are_separate_rows():
    rows = [_a(1, "SBI Life Insurance Co Ltd", "allowed", line="life"),
            _a(2, "SBI General Insurance Co Ltd", "dismissed")]
    names = set(metrics(rows)["insurers"])
    assert names == {"SBI Life", "SBI General"}


def test_totals_reconcile_with_unmatched():
    rows = [_a(1, "New India Assurance", "allowed"), _a(2, "Mis-sale", "dismissed"),
            _a(3, None, "dismissed", line="life")]
    m = metrics(rows)
    matched = sum(v["awards"] for c in m["insurers"].values() for v in c["lines"].values())
    assert matched + sum(m["unmatched_by_line"].values()) == len(rows)


def test_duplicate_texts_are_counted_once(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(_a(1, "LIC", "allowed", "life", "same  text")) + "\n", encoding="utf-8")
    b.write_text(json.dumps(_a(2, "LIC", "allowed", "life", "same text")) + "\n", encoding="utf-8")
    rows, dropped = load_awards([a, b])
    assert len(rows) == 1 and dropped == 1


def test_warning_travels_with_the_numbers():
    assert "Only disputed claims reach the Ombudsman" in metrics([])["warning"]


def test_grounds_stored_as_a_json_string_are_counted_as_grounds():
    # awards_recent.jsonl stores the list JSON-encoded; before 16 Nov 2026 the
    # card counted its characters ("[", "]", '"').
    listed = _a(1, "Star Health", "dismissed", grounds=["pre_existing_disease"])
    encoded = _a(2, "Star Health", "dismissed")
    encoded["denial_grounds"] = '["pre_existing_disease", "non_disclosure"]'
    empty = _a(3, "Star Health", "dismissed")
    empty["denial_grounds"] = "[]"
    card = metrics([listed, encoded, empty])["insurers"]["Star Health"]["lines"]["health"]
    assert dict(card["top_grounds"]) == {"pre_existing_disease": 2, "non_disclosure": 1}
