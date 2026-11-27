"""B6 / C4: the two people's labels -> kappa, the interim gold labels, the adjudication queue.

    python scripts/import_term_review.py tools/term_review/term_labels_Daksh.csv \
        tools/term_review/term_labels_Amey.csv

Rules (pre-registered in reports/B6_dicey_terms.md §1, 27 Nov 2026):

* Cohen's kappa per flag (and ``not_a_clause``), on all clauses and on dev / test, with a
  95% document-cluster bootstrap interval (10,000 resamples, seed 20261127); beside it the
  positive agreement (F1 of the second person against the first, symmetric) with TP / FP / FN
  and a 95% clause bootstrap interval (1,000 resamples; owner's "F1 everywhere", 27 Nov).
* **Interim gold:** per flag, the value both gave; a disagreement excludes the clause for
  that flag only; a clause either person marked ``not_a_clause`` is out of every flag.
  Each person's own labels are kept as the sensitivity gold sets.
* **Adjudication:** every clause with a disagreement goes to
  ``tools/term_review/adjudication_queue.csv`` (label columns pre-filled where the two agree,
  blank where they do not, both people's values, spans and notes beside). Fill the blanks and
  save it as ``adjudicated.csv`` next to the first export; this script then takes the
  adjudicated values and they become the primary gold. ``python scripts/run_b6_human_eval.py``
  re-runs everything.

Writes ``results/b6_gold.json`` and ``data/benchmarks/b6/gold.json``. One export alone is
accepted (gold = that person's labels; no kappa).
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.b6_human import (  # noqa: E402
    NAC,
    bootstrap_f1,
    cohen_kappa,
    f1_of,
    interim_gold,
    kappa_interval,
    positive_agreement,
)
from bima.eval.kits import REPLACES, guard_fake, results_dir  # noqa: E402
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

ALL = FLAGS + [NAC]
SAMPLE = ROOT / "tools" / "term_review" / "gold_sample.json"
TEXTS = ROOT / "data" / "benchmarks" / "b6" / "gold_texts.json"
QUEUE = ROOT / "tools" / "term_review" / "adjudication_queue.csv"


def read_rows(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["text_id"]: r for r in csv.DictReader(fh)}


def labels_of(rows: dict[str, dict]) -> dict[str, dict[str, int]]:
    return {t: {f: int(r.get(f) or 0) for f in ALL} for t, r in rows.items()}


def read_adjudicated(path: Path) -> dict[str, dict]:
    """Label columns; a blank cell is ``None`` (still open)."""
    if not path.exists():
        return {}
    out = {}
    for t, r in read_rows(path).items():
        out[t] = {f: (int(r[f]) if (r.get(f) or "").strip() != "" else None) for f in ALL if f in r}
    return out


def name_of(path: Path, default: str) -> str:
    m = re.match(r"term_labels_(.+)\.csv$", path.name)
    return m.group(1) if m else default


def main() -> None:
    paths = [Path(x) for x in sys.argv[1:3]]
    single = len(paths) == 1
    fake = guard_fake(ROOT, *paths)
    names = [name_of(p, d) for p, d in zip(paths, ("first", "second"), strict=False)]
    if len(names) == 2 and names[0] == names[1]:
        names = [f"{names[0]}_1", f"{names[1]}_2"]
    raw = [read_rows(p) for p in paths]
    labs = [labels_of(r) for r in raw]
    a, b = labs[0], (labs[0] if single else labs[1])
    sample = json.loads(SAMPLE.read_text("utf-8"))
    meta = {x["text_id"]: x for x in sample["items"]}
    ids = [i for i in meta if i in a and i in b]
    doc = {i: meta[i]["clause_id"].split(":")[0] for i in ids}
    adj_path = paths[0].with_name("adjudicated.csv")
    adj = read_adjudicated(adj_path)

    res: dict = {"annotators": names, "readers": 1 if single else 2,
                 "labelled_by_both": len(ids), "documents": len(set(doc.values())),
                 "adjudicated_file": adj_path.name if adj else None,
                 "rule": "reports/B6_dicey_terms.md §1.1: per flag, agreement; a disagreement excludes "
                         "the clause for that flag; either person's not_a_clause excludes the clause",
                 "kappa": {}, "positives": {}, "raw_agreement": {}}
    for f in ALL:
        res["positives"][f] = {n: sum(lab[i][f] for i in ids) for n, lab in zip(names, labs, strict=True)}
        if single:
            res["kappa"][f] = None
            continue
        row = {}
        for s in ("all", "dev", "test"):
            sub = [i for i in ids if s == "all" or meta[i]["split"] == s]
            x, y = [a[i][f] for i in sub], [b[i][f] for i in sub]
            k = cohen_kappa(x, y)
            iv = kappa_interval(x, y, [doc[i] for i in sub]) if k is not None else {"ci95": None}
            pa = positive_agreement(x, y)          # F1 of the second person against the first
            pa["f1_ci"] = bootstrap_f1(x, y) if pa["f1"] is not None else None
            row[s] = {"n": len(sub), "kappa": None if k is None else round(k, 4), **iv,
                      "positive_agreement": pa,
                      "agree": sum(p == q for p, q in zip(x, y, strict=True)),
                      "both_1": sum(p and q for p, q in zip(x, y, strict=True))}
        res["kappa"][f] = row
        res["raw_agreement"][f] = round(row["all"]["agree"] / len(ids), 4)

    primary = interim_gold(a, b, FLAGS, adjudicated=adj)
    per_person = {n: interim_gold(lab, lab, FLAGS) for n, lab in zip(names, labs, strict=True)}
    disagreements = [{"text_id": i, "split": meta[i]["split"],
                      "flags": [f for f in ALL if a[i][f] != b[i][f]]}
                     for i in ids if any(a[i][f] != b[i][f] for f in ALL)]
    res["disagreements"] = disagreements
    res["clauses_with_a_disagreement"] = len(disagreements)
    res["disagreements_by_flag"] = {f: sum(f in d["flags"] for d in disagreements) for f in ALL}
    res["still_open_after_adjudication"] = sum(
        1 for i in ids if primary[i]["excluded"] or primary[i]["not_a_clause_open"])
    res["excluded_not_a_clause"] = {s: sum(primary[i]["not_a_clause"] for i in ids
                                           if s == "all" or meta[i]["split"] == s)
                                    for s in ("all", "dev", "test")}
    res["gold_per_flag"] = {}
    for f in FLAGS:
        row = {}
        for s in ("all", "dev", "test"):
            sub = [i for i in ids if s == "all" or meta[i]["split"] == s]
            known = [primary[i]["labels"][f] for i in sub if f in primary[i]["labels"]]
            row[s] = {"labelled": len(known), "positives": sum(known),
                      "excluded_disagreement": sum(f in primary[i]["excluded"] for i in sub)}
        res["gold_per_flag"][f] = row

    gold = [{"text_id": i, "split": meta[i]["split"], "stratum": meta[i]["stratum"],
             "insurer": meta[i]["insurer"], "doc": doc[i],
             "labels": primary[i]["labels"], "excluded": primary[i]["excluded"],
             "not_a_clause": primary[i]["not_a_clause"],
             "annotators": {n: {"labels": per_person[n][i]["labels"],
                                "not_a_clause": per_person[n][i]["not_a_clause"]} for n in names}}
            for i in ids]

    runs = ROOT / "runs" / "b6" / "full"
    for fam in ("claude", "gemini"):
        path = runs / f"{fam}.jsonl"
        if not path.exists():
            continue
        pre = {r["text_id"]: r for r in map(json.loads, path.read_text("utf-8").splitlines())}
        acc = {}
        for f in FLAGS:
            pairs = [(g["labels"][f], int(f in pre[g["text_id"]]["flags"]))
                     for g in gold if f in g["labels"] and g["text_id"] in pre]
            tp = sum(x and y for x, y in pairs)
            fp = sum((not x) and y for x, y in pairs)
            fn = sum(x and not y for x, y in pairs)
            f1 = f1_of(tp, fp, fn)
            acc[f] = {"precision": round(tp / (tp + fp), 4) if tp + fp else None,
                      "recall": round(tp / (tp + fn), 4) if tp + fn else None,
                      "f1": None if f1 is None else round(f1, 4),
                      "tp": tp, "fp": fp, "fn": fn, "n": len(pairs)}
        res[f"prelabel_vs_gold_{fam}"] = acc

    res.update(kit="term_review", replaces=REPLACES["term_review"], fake_input=fake)
    out = results_dir(ROOT) if fake else ROOT / "data" / "benchmarks" / "b6"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "gold.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(gold, fh, indent=1)
    if not single:
        write_queue(results_dir(ROOT) / QUEUE.name if fake else QUEUE, ids, a, b, raw, names, meta,
                    disagreements)
    write_json(results_dir(ROOT) / "b6_gold.json", res, script=__file__,
               inputs=paths + ([adj_path] if adj else []))
    print(json.dumps({k: v for k, v in res.items() if k not in ("disagreements", "kappa")}, indent=1))
    for f in ALL:
        if res["kappa"][f]:
            k = res["kappa"][f]
            print(f"{f:18s} kappa all {k['all']['kappa']} {k['all'].get('ci95')} | dev {k['dev']['kappa']} "
                  f"| test {k['test']['kappa']}")
    print(f"{len(disagreements)} clauses with a disagreement on at least one flag")


def write_queue(path: Path, ids, a, b, raw, names, meta, disagreements) -> None:
    texts = {r["text_id"]: r["text"] for r in json.loads(TEXTS.read_text("utf-8"))} if TEXTS.exists() else {}
    keep = {d["text_id"] for d in disagreements}
    header = (["text_id", *ALL, "disputed", "split", "clause_id", "text"]
              + [f"{n}_{k}" for n in names for k in ("flags", "spans", "note")])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        for i in ids:
            if i not in keep:
                continue
            row = [i] + [a[i][f] if a[i][f] == b[i][f] else "" for f in ALL]
            row += [" ".join(f for f in ALL if a[i][f] != b[i][f]), meta[i]["split"], meta[i]["clause_id"],
                    texts.get(i, "")]
            for lab, r in zip((a, b), raw, strict=True):
                row += [" ".join(f for f in ALL if lab[i][f]),
                        " | ".join(f"{f}: {r[i].get(f + '_span', '')}" for f in FLAGS
                                   if (r[i].get(f + "_span") or "").strip()),
                        r[i].get("note", "")]
            w.writerow(row)


if __name__ == "__main__":
    main()
