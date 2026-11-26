"""B6 step 4: turn the two labellers' CSVs into kappa and the human gold labels.

    python scripts/import_term_review.py term_labels_owner.csv term_labels_second.csv

Per flag: Cohen's kappa between the two people (all 300, and dev / test
separately), the gold label where they agree, and every disagreement listed
for the owner to adjudicate (``adjudicated.csv`` with the same columns, if
present next to the first file, settles them). Also the pre-labels' accuracy
against the gold labels, per model family. Writes ``results/b6_gold.json``
and ``data/benchmarks/b6/gold.json`` (text id, split, flags).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import REPLACES, guard_fake, results_dir  # noqa: E402
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

ALL = FLAGS + ["not_a_clause"]


def read(path: Path) -> dict[str, dict[str, int]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["text_id"]: {f: int(r[f] or 0) for f in ALL} for r in csv.DictReader(fh)}


def kappa(a: list[int], b: list[int]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else round((po - pe) / (1 - pe), 4)


def main() -> None:
    paths = [Path(x) for x in sys.argv[1:3]]
    single = len(paths) == 1                 # one labeller: gold = their labels, no kappa
    p1 = paths[0]
    fake = guard_fake(ROOT, *paths)
    a = read(p1)
    b = a if single else read(paths[1])
    sample = json.loads((ROOT / "tools" / "term_review" / "gold_sample.json").read_text("utf-8"))
    split = {x["text_id"]: x["split"] for x in sample["items"]}
    ids = [i for i in split if i in a and i in b]
    adj_path = p1.with_name("adjudicated.csv")
    adj = read(adj_path) if adj_path.exists() else {}
    res = {"labelled_by_both": len(ids), "kappa": {}, "kappa_dev": {}, "kappa_test": {},
           "disagreements": [], "prevalence": {}}
    res["readers"] = 1 if single else 2
    for f in ALL:
        if single:
            res["kappa"][f] = res["kappa_dev"][f] = res["kappa_test"][f] = None
            continue
        res["kappa"][f] = kappa([a[i][f] for i in ids], [b[i][f] for i in ids])
        for s in ("dev", "test"):
            sub = [i for i in ids if split[i] == s]
            res[f"kappa_{s}"][f] = kappa([a[i][f] for i in sub], [b[i][f] for i in sub])
    gold = []
    for i in ids:
        lab, open_ = {}, []
        for f in ALL:
            if a[i][f] == b[i][f]:
                lab[f] = a[i][f]
            elif i in adj:
                lab[f] = adj[i][f]
            else:
                open_.append(f)
        if open_:
            res["disagreements"].append({"text_id": i, "flags": open_})
        gold.append({"text_id": i, "split": split[i], "labels": lab, "open": open_})
    for f in ALL:
        known = [g["labels"][f] for g in gold if f in g["labels"]]
        res["prevalence"][f] = round(sum(known) / len(known), 4) if known else None
    for fam in ("claude", "gemini"):
        pre = {r["text_id"]: r for r in map(json.loads, (ROOT / "runs" / "b6" / "full" /
                                                        f"{fam}.jsonl").read_text("utf-8").splitlines())}
        acc = {}
        for f in ALL:
            pairs = [(g["labels"][f], int(f in pre[g["text_id"]]["flags"]) if f != "not_a_clause"
                      else int(pre[g["text_id"]]["not_a_clause"]))
                     for g in gold if f in g["labels"] and g["text_id"] in pre]
            tp = sum(x and y for x, y in pairs)
            fp = sum((not x) and y for x, y in pairs)
            fn = sum(x and not y for x, y in pairs)
            acc[f] = {"precision": round(tp / (tp + fp), 4) if tp + fp else None,
                      "recall": round(tp / (tp + fn), 4) if tp + fn else None, "n": len(pairs)}
        res[f"prelabel_vs_gold_{fam}"] = acc
    res.update(kit="term_review", replaces=REPLACES["term_review"], fake_input=fake)
    out = results_dir(ROOT) if fake else ROOT / "data" / "benchmarks" / "b6"
    out.mkdir(parents=True, exist_ok=True)
    (out / "gold.json").write_text(json.dumps(gold, indent=1), encoding="utf-8")
    write_json(results_dir(ROOT) / "b6_gold.json", res, script=__file__, inputs=paths)
    print(json.dumps({k: v for k, v in res.items() if k != "disagreements"}, indent=1))
    print(f"{len(res['disagreements'])} clauses with an open disagreement")


if __name__ == "__main__":
    main()
