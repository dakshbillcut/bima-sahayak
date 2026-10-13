"""The A3 health splits are locked. These tests notice if they move.

The brief's rule is that nothing is tuned on the 353-example test split or any
other locked split. The quiet way to break that rule is not to tune on it --
it is to *rebuild* it, so that the split a result was computed against is no
longer the split on disk, and nothing anywhere says so.

That is not hypothetical here. Fixing the negative sampler (silent bug 19)
changed which grounds become NOT_MENTIONED examples. The health splits were
deliberately left untouched, so every existing A3 result still refers to the
data it was computed on -- but a well-meaning `build()` re-run would now
silently produce a different test set carrying the same filename.

B2 already demonstrated the cost of not having this test: its stored results
claimed n = 2,209 against a corpus state that no longer existed, matching
neither the current corpus (2,308) nor its backup (2,204), and the results file
recorded no input digest.

These hashes are not magic numbers to be updated when they fail. A failure
means the locked data changed, and the question to answer is *why*, not what
the new hash is.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

SPLITS = ROOT / "data" / "processed" / "a3_entailment"

#: (sha256 of the file, row count, sha256 of the sorted example ids)
LOCKED = {
    "train": ("ddab9cfc9b84db8e", 2812, "0dc080f0c3f655b5"),
    "dev": ("ab2bc8797ea6b9f4", 254, "cd361c54fc466ab1"),
    "test": ("5b9f40ebf2822d53", 353, "b576a8a633d6cfac"),
}


def _rows(name: str):
    path = SPLITS / f"{name}.jsonl"
    if not path.exists():
        pytest.skip("A3 health splits not present in this checkout")
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line]
    return raw, rows


@pytest.mark.parametrize("name", ["train", "dev", "test"])
def test_the_locked_split_is_byte_for_byte_what_the_results_were_computed_on(name):
    expected_file, expected_n, expected_ids = LOCKED[name]
    raw, rows = _rows(name)

    assert len(rows) == expected_n, (
        f"{name} has {len(rows)} rows, not {expected_n}: the locked split "
        f"was rebuilt or edited")
    got_ids = hashlib.sha256(
        "\n".join(sorted(r["example_id"] for r in rows)).encode()).hexdigest()[:16]
    assert got_ids == expected_ids, (
        f"{name} contains a different set of examples than the one every A3 "
        f"result was computed against")
    assert hashlib.sha256(raw).hexdigest()[:16] == expected_file, (
        f"{name} has the same examples but different content -- a field or "
        f"the ordering changed")


def test_the_three_splits_remain_disjoint():
    ids = {}
    for name in ("train", "dev", "test"):
        _, rows = _rows(name)
        ids[name] = {r["example_id"] for r in rows}
    for a, b in (("train", "dev"), ("train", "test"), ("dev", "test")):
        assert not (ids[a] & ids[b]), f"{a} and {b} share examples"


def test_no_split_repeats_itself():
    """Within-split duplication is what bugs 18 and 19 produced on the life
    line; health must stay clean."""
    for name in ("train", "dev", "test"):
        _, rows = _rows(name)
        example_ids = [r["example_id"] for r in rows]
        assert len(example_ids) == len(set(example_ids)), (
            f"{name} repeats {len(example_ids) - len(set(example_ids))} "
            f"example ids")


def test_documents_do_not_straddle_splits():
    """The split is by source document, which is the whole reason the
    clustered intervals mean anything."""
    docs = {}
    for name in ("train", "dev", "test"):
        _, rows = _rows(name)
        docs[name] = {r["source_doc"] for r in rows}
    for a, b in (("train", "dev"), ("train", "test"), ("dev", "test")):
        shared = docs[a] & docs[b]
        assert not shared, f"{a} and {b} share source documents: {sorted(shared)[:3]}"
