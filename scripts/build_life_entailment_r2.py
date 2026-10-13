"""R2: fold the recent life awards into the Phase 7 entailment set.

Phase 7 trained on 1,870 examples from the 3,308 distinct life awards in
``awards.jsonl``. ``awards_recent.jsonl`` holds 8,249 more life awards
(2018-2023), unused. This builds the larger set, with three rules fixed before
any model sees it:

1. **The old split does not move.** ``entailment.assign_splits`` ranks
   documents by hash and takes the first 15% as test, so adding documents
   would push some old test documents into training. Old documents keep the
   split they have in ``data/processed/a3_life_entailment/``; only the recent
   documents are assigned, by the same rule applied among themselves.
2. **Deduplicate by text first** (the plan's instruction, and the A3 health
   lesson): a recent award whose whitespace-normalised text equals an old
   award's, or an earlier recent award's, is dropped. Then every test premise
   is checked against the training premises.
3. **Two test sets, reported separately:** ``test_old`` is the 415-example
   Phase 7 test set, byte-for-byte, so before/after is a like-for-like
   comparison; ``test_recent`` is the held-out recent documents, a harder
   test of whether the model carries across seven years of awards.

    python scripts/build_life_entailment_r2.py
        -> data/processed/a3_life_entailment_r2/  (gitignored)
        -> results/r2_life_dataset.json           (counts and integrity)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import bima.eval.entailment as ent  # noqa: E402
from bima.runprov import write_json  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from build_life_entailment import LIFE_GROUNDS  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OLD_SPLIT = DATA / "a3_life_entailment"
OUT = DATA / "a3_life_entailment_r2"
TEST_FRAC, DEV_FRAC = 0.15, 0.10


def _norm(text: str) -> str:
    return " ".join(text.split())


def _read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> None:
    old = {s: _read(OLD_SPLIT / f"{s}.jsonl") for s in ("train", "dev", "test")}
    old_doc_split = {r["source_doc"]: s for s, rows in old.items() for r in rows}

    def awards(name):
        return [json.loads(x) for x in (DATA / name).open(encoding="utf-8") if x.strip()]

    old_awards = [a for a in awards("awards.jsonl") if a.get("line") == "life"]
    recent_all = [a for a in awards("awards_recent.jsonl") if a.get("line") == "life"]
    seen_text = {_norm(a["full_text"]) for a in old_awards}
    seen_ids = {a["award_id"] for a in old_awards}
    recent, dropped = [], Counter()
    for a in recent_all:
        key = _norm(a["full_text"])
        if a["award_id"] in seen_ids:
            dropped["award id already in awards.jsonl"] += 1
            continue
        if key in seen_text:
            dropped["same text as an earlier award"] += 1
            continue
        seen_text.add(key)
        seen_ids.add(a["award_id"])
        recent.append(a)

    original = list(ent.SAMPLEABLE)
    ent.SAMPLEABLE = [g for g in original if g in LIFE_GROUNDS]
    try:
        examples = ent.build(recent, lines=("life",), negatives_per_award=2)
    finally:
        ent.SAMPLEABLE = original

    # Assign the recent documents by the same hash-rank rule, among themselves.
    docs = sorted({e.source_doc for e in examples},
                  key=lambda d: hashlib.sha1(d.encode()).hexdigest())
    overlap_docs = [d for d in docs if d in old_doc_split]
    docs = [d for d in docs if d not in old_doc_split]
    n_test, n_dev = max(int(len(docs) * TEST_FRAC), 1), max(int(len(docs) * DEV_FRAC), 1)
    split_of = {d: "test" for d in docs[:n_test]}
    split_of.update({d: "dev" for d in docs[n_test:n_test + n_dev]})
    for d in docs[n_test + n_dev:]:
        split_of[d] = "train"
    for d in overlap_docs:          # a recent award in an old document: keep its side
        split_of[d] = old_doc_split[d]
    new = {"train": [], "dev": [], "test": []}
    for e in examples:
        e.split = split_of[e.source_doc]
        new[e.split].append(asdict(e))

    out = {"train": old["train"] + new["train"], "dev": old["dev"] + new["dev"],
           "test_old": old["test"], "test_recent": new["test"]}

    # Integrity, run rather than assumed.
    problems = []
    train_prem = {_norm(r["premise"]) for r in out["train"]}
    for name in ("dev", "test_old", "test_recent"):
        leaked = sum(_norm(r["premise"]) in train_prem for r in out[name])
        if leaked:
            problems.append(f"{name}: {leaked} premises also in train")
    doc_sets = {k: {r["source_doc"] for r in v} for k, v in out.items()}
    for a in out:
        for b in out:
            if a < b and doc_sets[a] & doc_sets[b]:
                problems.append(f"{a}/{b} share {len(doc_sets[a] & doc_sets[b])} documents")
    for k, rows in out.items():
        if len({r["example_id"] for r in rows}) != len(rows):
            problems.append(f"{k} repeats example ids")

    OUT.mkdir(parents=True, exist_ok=True)
    for k, rows in out.items():
        with (OUT / f"{k}.jsonl").open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    counts = {k: {"examples": len(v), "awards": len({r["award_id"] for r in v}),
                  "documents": len(doc_sets[k]),
                  "labels": dict(Counter(r["label"] for r in v))} for k, v in out.items()}
    summary = {
        "recent_life_awards": len(recent_all),
        "recent_after_dedup": len(recent),
        "dropped": dict(dropped),
        "recent_awards_yielding_examples": len({e.award_id for e in examples}),
        "recent_documents": len(docs) + len(overlap_docs),
        "recent_documents_already_in_old_split": len(overlap_docs),
        "splits": counts,
        "phase7_for_comparison": {"train": 1870, "dev": 29, "test": 415},
        "integrity_problems": problems,
    }
    write_json(ROOT / "results" / "r2_life_dataset.json", summary, script=__file__,
               seed=0, inputs=[DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
