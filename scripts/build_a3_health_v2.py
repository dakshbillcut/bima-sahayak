"""A3 health re-split (owner's decision, 14 Oct 2026): by source book, after
merging the duplicate PDFs.

The Phase 1 split assigned documents by their exact filename, so the same
book held twice under different casing (``MediClaim-Book14.pdf`` /
``Mediclaim-Book14.pdf``) landed on both sides: 212 of 353 test examples had
premises in train (``results/a3_leakage_audit.json``). This split changes only
what is needed:

* input: the deduplicated corpus (``scripts/dedupe_awards.py``), so each award
  appears once;
* group: the source book, case-insensitively, so casing variants are one book;
* rule: unchanged from Phase 1 (``bima.eval.entailment``): groups ordered by
  sha1 of the group key, first 15% to test, next 10% to dev, the rest to train;
  examples built by the unchanged ``build`` / ``examples_for_award``.

It refuses to write unless no award id and no normalised premise appears in
two splits. Output goes to ``data/processed/a3_entailment_v2/`` (the locked
Phase 1 split is untouched), with a manifest of hashes committed in
``results/a3_v2_split.json`` **before any model is trained or scored on it**.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/build_a3_health_v2.py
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
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OUT = DATA / "a3_entailment_v2"
OLD = DATA / "a3_entailment"
DEV_FRAC, TEST_FRAC = 0.1, 0.15


def group_of(source_doc: str) -> str:
    return source_doc.casefold()


def assign(examples) -> dict[str, list[str]]:
    groups = sorted({group_of(e.source_doc) for e in examples},
                    key=lambda g: hashlib.sha1(g.encode()).hexdigest())
    n = len(groups)
    n_test, n_dev = max(int(n * TEST_FRAC), 1), max(int(n * DEV_FRAC), 1)
    split_of = {g: "test" for g in groups[:n_test]}
    split_of |= {g: "dev" for g in groups[n_test:n_test + n_dev]}
    for e in examples:
        e.split = split_of.get(group_of(e.source_doc), "train")
    return {s: sorted(g for g, v in split_of.items() if v == s) for s in ("test", "dev")}


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().lower()


def main() -> None:
    awards = [json.loads(line) for line in (DATA / "awards.jsonl").open(encoding="utf-8")]
    examples = build(awards, lines=("health",))   # also assigns the Phase 1 split; replaced next
    held = assign(examples)

    by_split = {s: [e for e in examples if e.split == s] for s in ("train", "dev", "test")}
    ids = {s: {e.award_id for e in xs} for s, xs in by_split.items()}
    prem = {s: {norm(e.premise) for e in xs} for s, xs in by_split.items()}
    leaks = {f"{a}/{b}": {"award_ids": len(ids[a] & ids[b]), "premises": len(prem[a] & prem[b])}
             for a, b in (("train", "test"), ("train", "dev"), ("dev", "test"))}
    if any(v["award_ids"] or v["premises"] for v in leaks.values()):
        sys.exit(f"overlap across splits, nothing written: {leaks}")

    OUT.mkdir(parents=True, exist_ok=True)
    files = {}
    for s, xs in by_split.items():
        path = OUT / f"{s}.jsonl"
        blob = "".join(json.dumps(asdict(e), ensure_ascii=False) + "\n" for e in xs).encode("utf-8")
        path.write_bytes(blob)
        files[s] = {"rows": len(xs), "awards": len(ids[s]),
                    "sha256": hashlib.sha256(blob).hexdigest(),
                    "ids_sha256": hashlib.sha256("\n".join(sorted(e.example_id for e in xs))
                                                 .encode()).hexdigest(),
                    "labels": dict(Counter(e.label for e in xs))}

    old_test = [json.loads(x) for x in (OLD / "test.jsonl").open(encoding="utf-8")] \
        if (OLD / "test.jsonl").exists() else []
    new_test_ids = {e.example_id for e in by_split["test"]}
    out = {"files": files, "overlap_across_splits": leaks,
           "groups": {"total": len({group_of(e.source_doc) for e in examples}),
                      "test": held["test"], "dev": held["dev"]},
           "vs_phase1_test": {"phase1_test_examples": len(old_test),
                              "also_in_new_test": sum(r["example_id"] in new_test_ids
                                                      for r in old_test)},
           "rule": "group = source_doc casefolded; groups ordered by sha1; 15% test, 10% dev",
           "frozen": "written before any model was trained or scored on this split"}
    write_json(ROOT / "results" / "a3_v2_split.json", out, script=__file__,
               inputs=[DATA / "awards.jsonl"])
    print(json.dumps({k: v for k, v in out.items() if k != "groups"}, indent=1))
    print("test groups:", held["test"])


if __name__ == "__main__":
    main()
