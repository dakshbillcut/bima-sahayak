"""A3: POST /api/terms (docs/TERM_FLAGS.md)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from bima.api.router import dispatch
from bima.api.terms import LIBRARY

ROOT = Path(__file__).resolve().parents[1]
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
needs_library = pytest.mark.skipif(not LIBRARY.exists(), reason="no term-flag library")


def post(body):
    return dispatch("POST", "/api/terms", body)


def _library():
    return json.loads(LIBRARY.read_text(encoding="utf-8"))


def test_an_unknown_policy_is_refused_with_the_field_named():
    status, body = post({"policy": {"doc_id": "no-such-doc"}})
    assert status == 400 and "policy" in body["error"]


@needs_library
def test_a_library_policy_gets_all_three_kinds():
    doc = next(iter(_library()["documents"]))
    status, body = post({"policy": {"doc_id": doc}})
    assert status == 200, body
    assert body["market"]["population"] == 123
    assert body["wording"]["available"] is True
    assert "not a recommendation" in body["disclaimer"]


@needs_library
def test_every_wording_flag_is_marked_provisional_with_its_threshold():
    lib = _library()
    for doc in list(lib["documents"])[:20]:
        _, body = post({"policy": {"doc_id": doc}})
        for name, f in body["wording"]["flags"].items():
            assert f["provisional"] is True
            chosen = lib["thresholds"][name]["chosen"]
            assert f["threshold"] == (chosen["threshold"] if chosen else None)
            for c in f["flagged"]:
                assert chosen and c["probability"] >= chosen["threshold"]
            for c in f["possible"]:
                assert c["probability"] >= 0.5
                assert not chosen or c["probability"] < chosen["threshold"]


def test_an_uploaded_wording_gets_market_flags_but_no_model_flags():
    spec_path = sorted((ROOT / "data" / "policy_specs" / "wordings").glob("*.json"))[0]
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["doc_id"] = "uploaded-by-user"
    status, body = post({"policy": {"spec": spec}})
    assert status == 200, body
    assert body["wording"]["available"] is False
    assert "uploaded" in body["wording"]["reason"]
    assert isinstance(body["market"]["flags"], list)


@needs_library
@pytest.mark.skipif(not AWARDS.exists(), reason="award corpus not on this machine")
def test_award_excerpts_carry_no_complainant_name():
    """Owner's decision (16 Nov 2026): award text in the app is redacted,
    although the published dataset keeps names."""
    lib = _library()
    wanted = {e["award_id"]: e["excerpt"] for g in lib["grounds"].values()
              for e in g["examples"]}
    assert wanted
    names = {}
    with AWARDS.open(encoding="utf-8") as fh:
        for line in fh:
            a = json.loads(line)
            if a["award_id"] in wanted:
                names[a["award_id"]] = a.get("complainant") or ""
    for aid, text in wanted.items():
        for word in re.findall(r"[A-Z][a-z]{3,}", names.get(aid, "")):
            if word.lower() in {"complaint", "complainant", "insurance", "company",
                                "shri", "smt", "late", "kumari", "master", "baby"}:
                # Honorifics and form words, not part of a name.
                continue
            assert word not in text, (aid, word)
    for g in lib["grounds"].values():
        for e in g["examples"]:
            assert e["names_removed"] is True
