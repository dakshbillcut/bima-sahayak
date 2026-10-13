"""W1 endpoint: alphabetical, warned, filterable, and honest when data is missing."""
from __future__ import annotations

import json

from bima.api import scorecard as sc


def _write(tmp_path, monkeypatch):
    data = {"warning": "Only disputed claims reach the Ombudsman.", "rules": [],
            "sources_available": {}, "corpus": {},
            "insurers": {
                "Zeta Life": {"entity": "Zeta Life", "sector": "life", "ombudsman_awards":
                              {"life": {"share_for_policyholder": 0.9}}},
                "alpha General": {"entity": "alpha General", "sector": "general",
                                  "ombudsman_awards": {"health": {"share_for_policyholder": 0.1}}},
                "Beta Health": {"entity": "Beta Health", "sector": "health",
                                "ombudsman_awards": {"health": {"share_for_policyholder": 0.5}}}}}
    path = tmp_path / "w1_scorecard.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(sc, "SCORECARD", path)


def test_cards_are_alphabetical_never_ranked(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch)
    status, body = sc.scorecard({})
    assert status == 200
    assert [c["entity"] for c in body["insurers"]] == ["alpha General", "Beta Health", "Zeta Life"]
    assert "no ranking" in body["order"]
    assert "Only disputed claims" in body["warning"]


def test_sector_filter_and_bad_sector(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch)
    assert [c["entity"] for c in sc.scorecard({"sector": "life"})[1]["insurers"]] == ["Zeta Life"]
    assert sc.scorecard({"sector": "best"})[0] == 400


def test_missing_file_says_how_to_build_it(tmp_path, monkeypatch):
    monkeypatch.setattr(sc, "SCORECARD", tmp_path / "nope.json")
    status, body = sc.scorecard({})
    assert status == 503 and "build_scorecard.py" in body["error"]


def test_the_committed_scorecard_loads():
    status, body = sc.scorecard({"sector": "health"})
    assert status == 200 and body["insurers"]
