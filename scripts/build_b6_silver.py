"""B6 step 5 data: silver training labels from the two families' pre-labels.

Per distinct clause text and flag: 1 where both families flag it, 0 where
neither does, masked (-1) where they disagree. Excluded: texts both call
not_a_clause; the 300 gold texts (tools/term_review/gold_sample.json); and
every text that is a near-duplicate (word 5-shingle Jaccard >= 0.8) of a gold
text, so the human test set cannot leak in through another version of the
same wording. The rest is split train / silver-dev (85 / 15) by
near-duplicate cluster, so versions of one clause stay on one side.
Silver-dev only picks the epoch; thresholds and scores use the human labels.

Output: data/benchmarks/b6/silver_{train,dev}.json, gold_texts.json (the 300
texts, for prediction), and results/b6_silver.json (counts, hashes).

    BIMA_DATA_ROOT=<data checkout> python scripts/build_b6_silver.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.neardup import clusters, near_duplicate_pairs  # noqa: E402
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
TEXTS = DATA / "data" / "processed" / "clauses" / "distinct_texts.jsonl"
RUNS = ROOT / "runs" / "b6" / "full"
OUT = ROOT / "data" / "benchmarks" / "b6"


def load(path: Path) -> dict[str, dict]:
    return {r["text_id"]: r for r in map(json.loads, path.read_text("utf-8").splitlines())}


def main() -> None:
    texts = load(TEXTS)
    c, g = load(RUNS / "claude.jsonl"), load(RUNS / "gemini.jsonl")
    gold_ids = {x["text_id"] for x in json.loads(
        (ROOT / "tools" / "term_review" / "gold_sample.json").read_text("utf-8"))["items"]}
    pairs = near_duplicate_pairs({t: v["text"] for t, v in texts.items()}, threshold=0.8)
    groups = clusters(sorted(texts), [(p.a, p.b) for p in pairs])
    cluster_of = {t: min(gr) for gr in groups for t in gr}
    tainted = {t for gr in groups if gold_ids & set(gr) for t in gr}
    rows, dropped = [], Counter()
    for tid, t in texts.items():
        if tid in tainted:
            dropped["gold_or_near_gold"] += 1
            continue
        if tid not in c or tid not in g or not (c[tid]["ok"] and g[tid]["ok"]):
            dropped["unparsed"] += 1
            continue
        if c[tid]["not_a_clause"] and g[tid]["not_a_clause"]:
            dropped["not_a_clause"] += 1
            continue
        labels = {}
        for f in FLAGS:
            x, y = f in c[tid]["flags"], f in g[tid]["flags"]
            labels[f] = int(x) if x == y else -1
        if all(v == -1 for v in labels.values()):
            dropped["no_agreed_flag"] += 1
            continue
        split = ("dev" if int(hashlib.sha256(f"b6s|{cluster_of[tid]}".encode()).hexdigest(), 16)
                 % 100 < 15 else "train")
        rows.append({"text_id": tid, "split": split, "text": t["text"], "labels": labels,
                     "insurer": t["insurers"][0]})
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"near_duplicate_pairs": len(pairs), "dropped": dict(dropped), "splits": {}}
    for s in ("train", "dev"):
        xs = [r for r in rows if r["split"] == s]
        blob = json.dumps(xs, ensure_ascii=False).encode()
        (OUT / f"silver_{s}.json").write_bytes(blob)
        summary["splits"][s] = {
            "texts": len(xs), "sha256": hashlib.sha256(blob).hexdigest(),
            "positives": {f: sum(r["labels"][f] == 1 for r in xs) for f in FLAGS},
            "negatives": {f: sum(r["labels"][f] == 0 for r in xs) for f in FLAGS},
            "masked": {f: sum(r["labels"][f] == -1 for r in xs) for f in FLAGS}}
    gold = [{"text_id": t, "text": texts[t]["text"]} for t in sorted(gold_ids)]
    (OUT / "gold_texts.json").write_text(json.dumps(gold, ensure_ascii=False), encoding="utf-8")
    write_json(ROOT / "results" / "b6_silver.json", summary, script=__file__, inputs=[TEXTS])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
