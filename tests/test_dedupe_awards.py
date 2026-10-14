"""Award deduplication: exact duplicates only, a fixed keep rule, nothing lost."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("dd", ROOT / "scripts" / "dedupe_awards.py")
dd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dd)


def _r(aid, text, doc="b.pdf", page=1):
    return {"award_id": aid, "full_text": text, "source_doc": doc, "source_page_start": page}


def test_repeated_rows_and_same_text_under_two_ids():
    files = {"awards.jsonl": [_r("a1", "Award one."), _r("a1", "Award one."),
                              _r("z9", "AWARD   one.", doc="B.pdf"),
                              _r("a2", "Award two, different.")],
             "awards_recent.jsonl": [_r("r1", "award one."), _r("r2", "Recent award.")]}
    kept, dupes = dd.dedupe(files)
    assert [r["award_id"] for r in kept["awards.jsonl"]] == ["z9", "a2"]   # 'B.pdf' sorts first
    assert [r["award_id"] for r in kept["awards_recent.jsonl"]] == ["r2"]
    kinds = sorted((d["dropped_id"], d["kind"], d["kept_id"]) for d in dupes)
    assert kinds == [("a1", "repeated row", "a1"), ("a1", "same text, other id", "z9"),
                     ("r1", "same text, other id", "z9")]


def test_every_input_row_is_kept_or_mapped():
    files = {"awards.jsonl": [_r(f"x{i}", f"text {i % 3}") for i in range(9)],
             "awards_recent.jsonl": [_r("y", "text 1")]}
    kept, dupes = dd.dedupe(files)
    assert sum(len(v) for v in kept.values()) + len(dupes) == 10
    assert len({dd.norm(r["full_text"]) for v in kept.values() for r in v}) == 3


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(dd, "DATA", tmp_path)
    monkeypatch.setattr(dd, "STAMP", tmp_path / "stamp.json")
    return tmp_path


def test_first_run_moves_the_original_aside(tmp_path, monkeypatch):
    d = _setup(tmp_path, monkeypatch)
    (d / "awards.jsonl").write_text("ORIGINAL\n")
    kept = dd.original("awards.jsonl")
    assert kept.read_text() == "ORIGINAL\n" and not (d / "awards.jsonl").exists()


def test_our_own_output_never_replaces_the_original(tmp_path, monkeypatch):
    d = _setup(tmp_path, monkeypatch)
    (d / "awards.with_duplicates.jsonl").write_text("ORIGINAL\n")
    (d / "awards.jsonl").write_text("DEDUPED\n")
    dd.STAMP.write_text(json.dumps({"awards.jsonl": dd._sha(d / "awards.jsonl")}))
    dd.original("awards.jsonl")
    assert (d / "awards.with_duplicates.jsonl").read_text() == "ORIGINAL\n"
    assert (d / "awards.jsonl").read_text() == "DEDUPED\n"


def test_missing_stamp_with_a_kept_original_refuses(tmp_path, monkeypatch):
    """The 14 Oct data loss: no stamp, so the output was taken for a fresh parse."""
    import pytest
    d = _setup(tmp_path, monkeypatch)
    (d / "awards.with_duplicates.jsonl").write_text("ORIGINAL\n")
    (d / "awards.jsonl").write_text("DEDUPED\n")
    with pytest.raises(SystemExit):
        dd.original("awards.jsonl")
    assert (d / "awards.with_duplicates.jsonl").read_text() == "ORIGINAL\n"


def test_a_fresh_parse_keeps_the_old_original_under_a_timestamp(tmp_path, monkeypatch):
    d = _setup(tmp_path, monkeypatch)
    (d / "awards.with_duplicates.jsonl").write_text("ORIGINAL\n")
    (d / "awards.jsonl").write_text("FRESH PARSE\n")
    dd.STAMP.write_text('{"awards.jsonl": "not this file"}')
    dd.original("awards.jsonl")
    assert (d / "awards.with_duplicates.jsonl").read_text() == "FRESH PARSE\n"
    old = [p for p in d.iterdir() if p.name.startswith("awards.with_duplicates.2")]
    assert len(old) == 1 and old[0].read_text() == "ORIGINAL\n"
