"""Import two people's answers for a B8 kit and write its report.

    python scripts/import_b8_kits.py a3 tools/b8_a3_labels/b8_a3_alice.csv ..._bob.csv
    python scripts/import_b8_kits.py detectors tools/b8_detectors/b8_detectors_alice.csv ..._bob.csv
    python scripts/import_b8_kits.py relevance tools/b8_relevance/b8_relevance_alice.csv ..._bob.csv

* **a3**: Cohen's kappa between the two people; the dataset's label error
  rate against their agreed labels (Wilson); confusion of dataset v. agreed.
* **detectors**: per detector, kappa and precision = share of agreed-answer
  hits judged correct (Wilson); "can't tell" is reported, not counted.
* **relevance**: kappa on the 0-2 grades; nDCG@10 and Recall@50 per retriever
  computed on the people's mean grade (the pooled top-10 lists; Recall over
  the pooled relevant set).

Writes ``results/b8_<kit>.json``. Needs BIMA_DATA_ROOT for the a3 kit.
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import (  # noqa: E402
    REPLACES,
    cohen_kappa,
    guard_fake,
    read_answers,
    results_dir,
)
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402


def interval(k: int, n: int):
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def a3(a, b) -> dict:
    data = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"
    gold = {r["example_id"]: r["label"] for r in map(json.loads, (data / "test.jsonl").open(encoding="utf-8"))}
    ids = [i for i in a if i in b and a[i]["answer"] and b[i]["answer"]]
    agreed = [i for i in ids if a[i]["answer"] == b[i]["answer"]]
    wrong = [i for i in agreed if gold[i] != a[i]["answer"]]
    return {"n": len(ids), "kappa": cohen_kappa([a[i]["answer"] for i in ids], [b[i]["answer"] for i in ids]),
            "agreed": len(agreed), "dataset_label_errors": len(wrong),
            "label_error_rate": round(len(wrong) / len(agreed), 4) if agreed else None,
            "ci": interval(len(wrong), len(agreed)),
            "confusion_dataset_vs_agreed": dict(Counter(f"{gold[i]}->{a[i]['answer']}" for i in agreed)),
            "errors": wrong}


def detectors(a, b) -> dict:
    kit = json.loads((ROOT / "tools" / "b8_detectors" / "kit.json").read_text(encoding="utf-8"))
    det = {x["id"]: x["detector"] for x in kit["items"]}
    out = {}
    for d in sorted(set(det.values())):
        ids = [i for i in det if det[i] == d and i in a and i in b]
        agreed = [i for i in ids if a[i]["answer"] == b[i]["answer"] and a[i]["answer"] != "cant_tell"]
        k = sum(a[i]["answer"] == "yes" for i in agreed)
        out[d] = {"n": len(ids), "kappa": cohen_kappa([a[i]["answer"] for i in ids],
                                                      [b[i]["answer"] for i in ids]),
                  "agreed": len(agreed), "correct": k,
                  "precision": round(k / len(agreed), 4) if agreed else None,
                  "ci": interval(k, len(agreed)),
                  "cant_tell": sum("cant_tell" in (a[i]["answer"], b[i]["answer"]) for i in ids)}
    return out


def relevance(a, b, short: bool = False) -> dict:
    folder = "b8_relevance_short" if short else "b8_relevance"
    kit = json.loads((ROOT / "tools" / folder / "kit.json").read_text(encoding="utf-8"))
    ids = [i for i in a if i in b and a[i]["answer"] and b[i]["answer"]]
    grade = {i: (int(a[i]["answer"]) + int(b[i]["answer"])) / 2 for i in ids}
    res = {"n": len(ids), "kappa": cohen_kappa([a[i]["answer"] for i in ids], [b[i]["answer"] for i in ids]),
           "retrievers": {}}
    for name in kit["retrievers"]:
        ndcgs, recalls = [], []
        for q in kit["queries"]:
            ranked = q["ranked"][name][:10]
            gains = [grade.get(f"{q['qid']}|{d}", 0) for d in ranked]
            dcg = sum(g / math.log2(r + 2) for r, g in enumerate(gains))
            pool = sorted((grade.get(f"{q['qid']}|{d}", 0) for d in q["pool"]), reverse=True)[:10]
            idcg = sum(g / math.log2(r + 2) for r, g in enumerate(pool))
            ndcgs.append(dcg / idcg if idcg else 0.0)
            rel = {d for d in q["pool"] if grade.get(f"{q['qid']}|{d}", 0) >= 1}
            top50 = set(q["ranked"][name][:50])
            recalls.append(len(rel & top50) / len(rel) if rel else None)
        rr = [r for r in recalls if r is not None]
        res["retrievers"][name] = {"ndcg@10": round(sum(ndcgs) / len(ndcgs), 4),
                                   "recall@50_pooled": round(sum(rr) / len(rr), 4) if rr else None,
                                   "queries_with_relevant": len(rr)}
    return res


def main() -> None:
    kit, p1, p2 = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    fake = guard_fake(ROOT, p1, p2)
    a, b = read_answers(p1), read_answers(p2)
    out = {"a3": a3, "detectors": detectors, "relevance": relevance,
           "relevance_short": lambda x, y: relevance(x, y, short=True)}[kit](a, b)
    out.update(kit=kit, replaces=REPLACES[kit], fake_input=fake)
    write_json(results_dir(ROOT) / f"b8_{kit}.json", out, script=__file__, inputs=[p1, p2])
    print(json.dumps(out, indent=1)[:3000])


if __name__ == "__main__":
    main()
