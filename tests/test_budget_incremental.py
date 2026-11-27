"""The ledger reads only appended lines (``Ledger._events``) and still sees every event."""
import json

import pytest

from bima.llm.budget import Ledger, LedgerCorrupt


def _line(i):
    return json.dumps({"event": "note", "i": i}) + "\n"


def test_appends_by_another_writer_are_seen(tmp_path):
    p = tmp_path / "spend.jsonl"
    p.write_text(_line(1) + _line(2), encoding="utf-8")
    a, b = Ledger(p), Ledger(p)
    assert [e["i"] for e in a._events()] == [1, 2]
    with p.open("a", encoding="utf-8") as fh:
        fh.write(_line(3))
    assert [e["i"] for e in b._events()] == [1, 2, 3]
    assert [e["i"] for e in a._events()] == [1, 2, 3]


def test_a_rewritten_ledger_is_read_again(tmp_path):
    p = tmp_path / "spend.jsonl"
    p.write_text(_line(1) + _line(2), encoding="utf-8")
    led = Ledger(p)
    assert len(led._events()) == 2
    p.write_text(_line(7) + _line(8) + _line(9), encoding="utf-8")
    assert [e["i"] for e in led._events()] == [7, 8, 9]
    p.write_text(_line(5), encoding="utf-8")
    assert [e["i"] for e in led._events()] == [5]


def test_a_last_line_without_newline_is_counted_once(tmp_path):
    p = tmp_path / "spend.jsonl"
    p.write_text(_line(1) + json.dumps({"event": "note", "i": 2}), encoding="utf-8")
    led = Ledger(p)
    assert [e["i"] for e in led._events()] == [1, 2]
    assert [e["i"] for e in led._events()] == [1, 2]
    with p.open("a", encoding="utf-8") as fh:
        fh.write("\n" + _line(3))
    assert [e["i"] for e in led._events()] == [1, 2, 3]


def test_a_corrupt_line_is_named_by_its_number(tmp_path):
    p = tmp_path / "spend.jsonl"
    p.write_text(_line(1) + "\n" + _line(2), encoding="utf-8")
    led = Ledger(p)
    assert len(led._events()) == 2
    with p.open("a", encoding="utf-8") as fh:
        fh.write("{not json\n")
    with pytest.raises(LedgerCorrupt, match="line 4"):
        led._events()


def test_crlf_lines_parse(tmp_path):
    p = tmp_path / "spend.jsonl"
    p.write_bytes(_line(1).replace("\n", "\r\n").encode() * 2)
    assert len(Ledger(p)._events()) == 2
