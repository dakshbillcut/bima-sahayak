"""A3 health v3 split (November plan, B2; owner decision N5): near-duplicate
dedup across the whole health pool, then a re-split by source book into
train, dev and test, frozen before any model sees it.

What changes from v2 (``scripts/build_a3_health_v2.py``):

* **Near-duplicates removed by text, not by id.** Every health award that
  yields examples is compared with every other on word 5-shingle Jaccard
  (``bima.eval.neardup``; MinHash candidates, exact Jaccard decides,
  threshold 0.8). Each cluster keeps its lowest award id; the others' examples
  are dropped. How many, and from which books, is recorded.
* **More test books.** v2's test set came from only 2 books. Here, books
  holding more than 10% of the pool go to train (so no single book can make
  up the test set); the rest are ordered by sha256 of ``"a3v3|" + book`` and
  fill **test to at least 25%** of examples, then **dev to at least 12%**; the
  remainder is train.
* **Dev is for selection** (learning rate, epoch); test is scored once.

Inputs are the deduplicated corpus and the unchanged example builder
(``bima.eval.entailment.build``); the group is the source book, casefolded, so
the two copies of Book 14 remain one book. It refuses to write if any award
id, normalised premise or near-duplicate pair crosses splits. Output:
``data/processed/a3_entailment_v3/``; manifest with hashes
``results/a3_v3_split.json``, committed before any training.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/build_a3_health_v3.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.entailment import build  # noqa: E402
from bima.eval.neardup import clusters, near_duplicate_pairs  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OUT = DATA / "a3_entailment_v3"
THRESHOLD = 0.8
BIG_BOOK = 0.10
TEST_MIN, DEV_MIN = 0.25, 0.12


def book(source_doc: str) -> str:
    return source_doc.casefold()


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().lower()


def assign(sizes: dict[str, int]) -> dict[str, str]:
    """Book -> split, by the rule in the module docstring."""
    total = sum(sizes.values())
    split = {b: "train" for b, n in sizes.items() if n > BIG_BOOK * total}
    order = sorted((b for b in sizes if b not in split),
                   key=lambda b: hashlib.sha256(f"a3v3|{b}".encode()).hexdigest())
    got = {"test": 0, "dev": 0}
    for b in order:
        if got["test"] < TEST_MIN * total:
            split[b] = "test"
        elif got["dev"] < DEV_MIN * total:
            split[b] = "dev"
        else:
            split[b] = "train"
        if split[b] in got:
            got[split[b]] += sizes[b]
    return split


def main() -> None:
    awards = [json.loads(x) for x in (DATA / "awards.jsonl").open(encoding="utf-8")]
    examples = build(awards, lines=("health",))
    used = {e.award_id for e in examples}
    text = {a["award_id"]: a["full_text"] for a in awards if a["award_id"] in used}
    book_of = {e.award_id: book(e.source_doc) for e in examples}

    pairs = near_duplicate_pairs(text, threshold=THRESHOLD)
    groups = [g for g in clusters(sorted(text), [(p.a, p.b) for p in pairs]) if len(g) > 1]
    dropped = {a for g in groups for a in g[1:]}
    dedup = {
        "threshold": THRESHOLD, "shingle_k": 5, "num_perm": 128, "bands": 32,
        "awards_compared": len(text), "pairs_at_or_above_threshold": len(pairs),
        "clusters": len(groups), "awards_dropped": len(dropped),
        "examples_dropped": sum(e.award_id in dropped for e in examples),
        "pairs_same_book": sum(book_of[p.a] == book_of[p.b] for p in pairs),
        "pairs_across_books": sum(book_of[p.a] != book_of[p.b] for p in pairs),
        "dropped_by_book": dict(Counter(book_of[a] for a in dropped)),
        "pairs": [asdict(p) | {"book_a": book_of[p.a], "book_b": book_of[p.b]} for p in pairs],
    }
    examples = [e for e in examples if e.award_id not in dropped]

    sizes = Counter(book(e.source_doc) for e in examples)
    split_of = assign(dict(sizes))
    for e in examples:
        e.split = split_of[book(e.source_doc)]
    by = {s: [e for e in examples if e.split == s] for s in ("train", "dev", "test")}

    ids = {s: {e.award_id for e in xs} for s, xs in by.items()}
    prem = {s: {norm(e.premise) for e in xs} for s, xs in by.items()}
    split_award = {e.award_id: e.split for e in examples}
    leaks = {f"{a}/{b}": {"award_ids": len(ids[a] & ids[b]), "premises": len(prem[a] & prem[b])}
             for a, b in (("train", "test"), ("train", "dev"), ("dev", "test"))}
    cross_near = sum(1 for p in pairs if p.a in split_award and p.b in split_award
                     and split_award[p.a] != split_award[p.b])
    if any(v["award_ids"] or v["premises"] for v in leaks.values()) or cross_near:
        sys.exit(f"overlap across splits, nothing written: {leaks}, near-dup {cross_near}")

    OUT.mkdir(parents=True, exist_ok=True)
    files = {}
    for s, xs in by.items():
        blob = "".join(json.dumps(asdict(e), ensure_ascii=False) + "\n" for e in xs).encode()
        (OUT / f"{s}.jsonl").write_bytes(blob)
        files[s] = {"rows": len(xs), "awards": len(ids[s]),
                    "books": sorted({book(e.source_doc) for e in xs}),
                    "sha256": hashlib.sha256(blob).hexdigest(),
                    "ids_sha256": hashlib.sha256("\n".join(sorted(e.example_id for e in xs))
                                                 .encode()).hexdigest(),
                    "labels": dict(Counter(e.label for e in xs))}
    out = {"files": files, "near_duplicates": dedup, "overlap_across_splits": leaks,
           "near_duplicate_pairs_across_splits": cross_near,
           "book_sizes": dict(sizes.most_common()),
           "rule": (f"group = source_doc casefolded; books > {BIG_BOOK:.0%} of examples -> "
                    f"train; others by sha256('a3v3|'+book): test to >= {TEST_MIN:.0%}, dev to "
                    f">= {DEV_MIN:.0%}, rest train"),
           "frozen": "written before any model was trained or scored on this split"}
    write_json(ROOT / "results" / "a3_v3_split.json", out, script=__file__,
               inputs=[DATA / "awards.jsonl"])
    print(json.dumps({k: v for k, v in out.items() if k not in ("near_duplicates", "book_sizes")}
                     | {"near_duplicates": {k: v for k, v in dedup.items() if k != "pairs"}},
                     indent=1))


if __name__ == "__main__":
    main()
