"""The A3 health v3 split (near-duplicate dedup, re-split by book; B2, 11 Nov 2026) is locked.

Pinned before any model was trained or scored on it. A changed hash means the
results no longer describe the split they claim to, and no book may sit on two
sides.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPLITS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"

#: (sha256 of the file, rows, sha256 of the sorted example ids) — first 16 hex
LOCKED = {
    "train": ("1ac806076481f85a", 1850, "75c1be3014c758a3"),
    "dev": ("202e4324051f76db", 513, "5438617995a2936d"),
    "test": ("c0012f1f33a19dc4", 794, "67b3a54eb584400d"),
}


def _load(name):
    path = SPLITS / f"{name}.jsonl"
    if not path.exists():
        pytest.skip("A3 v3 splits not present in this checkout")
    raw = path.read_bytes()
    return raw, [json.loads(x) for x in raw.decode("utf-8").splitlines() if x]


@pytest.mark.parametrize("name", list(LOCKED))
def test_v3_split_is_byte_for_byte_locked(name):
    raw, rows = _load(name)
    file_hash, n, ids_hash = LOCKED[name]
    assert hashlib.sha256(raw).hexdigest()[:16] == file_hash
    assert len(rows) == n
    ids = "\n".join(sorted(r["example_id"] for r in rows)).encode()
    assert hashlib.sha256(ids).hexdigest()[:16] == ids_hash


def test_no_book_award_or_premise_on_two_sides():
    splits = {n: _load(n)[1] for n in LOCKED}
    for key in ("source_doc", "award_id", "premise"):
        def norm(r, key=key):
            v = r[key]
            return v.casefold() if key == "source_doc" else " ".join(v.split()).lower()
        sets = {n: {norm(r) for r in rows} for n, rows in splits.items()}
        assert not sets["train"] & sets["test"], key
        assert not sets["train"] & sets["dev"], key
        assert not sets["dev"] & sets["test"], key
