"""RENC (review, O1c): the legal encoders beside the shipped ModernBERT-large on the human gold.

    python scripts/score_b6_legal_encoders.py       # no GPU, no API

Design: reports/review/RENC_design.md. Each arm's prediction is the mean of its five seeds'
probabilities at 0.50. InLegalBERT and legal-bert come from the run records of
``scripts/train_b6_legal_encoders.py`` (``runs/b6_legal_v2/``, which hold the 300 gold-text
probabilities); ModernBERT-large is the shipped classifier (``results/a3_clause_probs.json``).
Metrics are ``scripts/score_b6_on_gold.py``'s own ``score_arm`` and ``Boot``. Writes
``results/b6_legal_encoders.json``.
"""
from __future__ import annotations

import importlib.util
import json
import statistics
import sys
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.b6_human import f1_of, macro_flag_set  # noqa: E402
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sg = _load("score_b6_on_gold")
RUNS = ROOT / "runs" / "b6_legal_v2"
MODELS = ROOT / "models" / "b6_legal_v2"
SHIPPED_SUMMARY = ROOT / "results" / "b6_models_v2.json"
OUT = ROOT / "results" / "b6_legal_encoders.json"
LEGAL = ["InLegalBERT", "legal-bert"]
SHIPPED = "ModernBERT-large"
SEEDS = range(5)


def mean_probs(records: list[dict]) -> dict[str, list[float]]:
    """Mean of the seeds' gold-text probabilities (one record per seed, same flags and texts)."""
    seeds = [r["seed"] for r in records]
    if len(set(seeds)) != len(seeds):
        raise ValueError(f"duplicate seeds {seeds}")
    if any(r["flags"] != records[0]["flags"] for r in records):
        raise ValueError("records disagree on the flag order")
    ids = records[0]["gold_predictions"].keys()
    if any(r["gold_predictions"].keys() != ids for r in records):
        raise ValueError("records cover different texts")
    n = len(records)
    return {t: [sum(r["gold_predictions"][t][j] for r in records) / n for j in range(len(records[0]["flags"]))]
            for t in ids}


def binarise(probs: dict[str, list[float]], flags: list[str], cut: float) -> dict[str, dict[str, int]]:
    return {t: {f: int(v[j] >= cut) for j, f in enumerate(flags)} for t, v in probs.items()}


def paired_diff(pred_a: dict, pred_b: dict, rows: list[dict], gold_key, flags: list[str], cboot) -> dict:
    """a minus b: macro-F1 (mean over ``flags``) and micro-F1, point and paired clause-bootstrap 95% interval.

    Both arms are scored on the same replicate weights, so the interval is of the paired difference.
    """
    def arrays(pred):
        G = {f: np.array([gold_key(r).get(f, -1) for r in rows]) for f in flags}
        P = {f: np.array([pred.get(r["text_id"], {}).get(f, 0) for r in rows]) for f in flags}
        return G, P

    def point(pred):
        G, P = arrays(pred)
        counts = []
        for f in flags:
            has = G[f] >= 0
            counts.append((int(((G[f] == 1) & (P[f] == 1) & has).sum()),
                           int(((G[f] == 0) & (P[f] == 1) & has).sum()),
                           int(((G[f] == 1) & (P[f] == 0) & has).sum())))
        macro = sum(f1_of(*c) or 0.0 for c in counts) / len(counts)
        return macro, f1_of(*(sum(c[k] for c in counts) for k in range(3))) or 0.0

    def draws(pred):
        G, P = arrays(pred)
        per = [cboot.counts(G[f], P[f]) for f in flags]
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)     # all-NaN replicates are dropped by pct
            macro = np.nanmean(np.vstack([sg.f1_draws(*c) for c in per]), axis=0)
        micro = sg.f1_draws(*(sum(c[k] for c in per) for k in range(3)))
        return macro, micro

    (ma, mi_a), (mb, mi_b) = point(pred_a), point(pred_b)
    (da, ea), (db, eb) = draws(pred_a), draws(pred_b)
    return {"flags": flags,
            "macro_f1_diff": round(ma - mb, 4), "macro_f1_diff_ci": sg.Boot.pct(da - db),
            "micro_f1_diff": round(mi_a - mi_b, 4), "micro_f1_diff_ci": sg.Boot.pct(ea - eb)}


def rows_for(gold: list[dict], variant: str, split: str) -> list[dict]:
    """As ``score_b6_on_gold.main``: the split's clauses that the variant did not mark not a clause."""
    out = []
    for r in gold:
        if split != "all" and r["split"] != split:
            continue
        nac = r["not_a_clause"] if variant == "primary" else r["annotators"][variant]["not_a_clause"]
        if not nac:
            out.append(r)
    return out


def main() -> None:
    gold = json.loads(sg.GOLD.read_text(encoding="utf-8"))
    names = list(gold[0]["annotators"])
    golds = {"primary": lambda r: r["labels"]}
    for n in names:
        golds[n] = (lambda r, n=n: r["annotators"][n]["labels"])

    shipped = json.loads(sg.PROBS.read_text(encoding="utf-8"))
    if shipped.get("silver") != "v2":
        raise SystemExit("results/a3_clause_probs.json is not the shipped (silver v2) classifier")
    gold_ids = {r["text_id"] for r in gold}
    probs = {SHIPPED: ({t: v for t, v in shipped["clauses"].items() if t in gold_ids}, shipped["flags"])}
    shipped_meta = json.loads(SHIPPED_SUMMARY.read_text(encoding="utf-8"))
    arms_meta = {SHIPPED: {"model": shipped["model"], "probabilities": str(sg.PROBS.relative_to(ROOT)),
                           "weights_sha256": shipped["weights_sha256"],
                           "silver_dev_macro_f1_mean": shipped_meta["silver_dev_macro_f1_mean"],
                           "silver_dev_macro_f1_sd": shipped_meta["silver_dev_macro_f1_sd"],
                           "silver_dev_macro_f1_per_seed": [shipped_meta["runs"][f"{SHIPPED}-s{s}"]
                                                            ["best_silver_dev_macro_f1"] for s in SEEDS]}}
    seed_probs: dict[str, dict[int, dict]] = {}
    record_paths = []
    for arm in LEGAL:
        recs = []
        for s in SEEDS:
            p = RUNS / f"{arm}-s{s}.json"
            record_paths.append(p)
            recs.append(json.loads(p.read_text(encoding="utf-8")))
        if any(r["model"] != recs[0]["model"] or r.get("revision") != recs[0].get("revision") for r in recs):
            raise SystemExit(f"{arm}: seeds disagree on model or revision")
        probs[arm] = (mean_probs(recs), recs[0]["flags"])
        seed_probs[arm] = {r["seed"]: r["gold_predictions"] for r in recs}
        sd = [r["best_silver_dev_macro_f1"] for r in recs]
        arms_meta[arm] = {
            "model": recs[0]["model"], "revision": recs[0].get("revision"), "silver": "v2",
            "seeds": [r["seed"] for r in recs], "best_epochs": [r["best_epoch"] for r in recs],
            "silver_dev_macro_f1_per_seed": sd, "silver_dev_macro_f1_mean": round(statistics.mean(sd), 4),
            "silver_dev_macro_f1_sd": round(statistics.stdev(sd), 4),
            "train_minutes_total": round(sum(r["train_seconds"] for r in recs) / 60, 1),
            "peak_gpu_mem_mb_max": max(r["peak_gpu_mem_mb"] for r in recs), "device": recs[0]["device"],
            "weights_sha256": {f"s{r['seed']}": r["weights_sha256"] for r in recs},
            "weights_on_disk": any((MODELS / f"{arm}-s{s}" / "model.safetensors").exists() for s in SEEDS),
            "hyperparameters": {k: recs[0][k] for k in ("lr", "batch", "max_len")}}
    preds = {arm: binarise(p, fl, sg.CUT) for arm, (p, fl) in probs.items()}

    res: dict = {"design": "reports/review/RENC_design.md", "cut": sg.CUT,
                 "prediction": "mean of seeds 0-4 sigmoid probabilities, flag if >= 0.50",
                 "gold": "adjudicated primary (data/benchmarks/b6/gold.json) and each annotator alone",
                 "arms": arms_meta, "item1": {}, "paired_vs_modernbert_large": {}, "per_seed_test": {}}
    blocks = [("primary", "test"), ("primary", "dev"), ("primary", "all")] + [(n, "test") for n in names]
    for variant, split in blocks:
        rows = rows_for(gold, variant, split)
        positives = {f: sum(1 for r in rows if golds[variant](r).get(f) == 1) for f in FLAGS}
        mflags = macro_flag_set(positives)
        boot = sg.Boot([r["doc"] for r in rows]) if variant == "primary" else None
        cboot = sg.Boot([r["text_id"] for r in rows], n_boot=sg.N_BOOT_CLAUSE)
        block = {"clauses": len(rows), "positives": positives, "macro_flags": mflags,
                 "owner_macro_flags": sorted(f for f, n in positives.items() if n >= sg.MIN_POS_OWNER),
                 "arms": {arm: sg.score_arm(pr, rows, golds[variant], FLAGS, mflags, boot, cboot)
                          for arm, pr in preds.items()}}
        key = f"{variant}/{split}"
        res["item1"][key] = block
        oflags = block["owner_macro_flags"]
        res["paired_vs_modernbert_large"][key] = {
            arm: paired_diff(preds[arm], preds[SHIPPED], rows, golds[variant], oflags, cboot) for arm in LEGAL}

    test = rows_for(gold, "primary", "test")
    oflags = res["item1"]["primary/test"]["owner_macro_flags"]
    for arm in LEGAL:
        per = {}
        for s, gp in seed_probs[arm].items():
            r = sg.score_arm(binarise(gp, probs[arm][1], sg.CUT), test, golds["primary"], FLAGS, oflags, None)
            per[f"s{s}"] = {"macro_f1": r["owner_averages"]["macro_f1"], "micro_f1": r["owner_averages"]["micro_f1"]}
        ms = [v["macro_f1"] for v in per.values()]
        res["per_seed_test"][arm] = {"seeds": per, "macro_f1_min": min(ms), "macro_f1_max": max(ms)}

    write_json(OUT, res, script=__file__, seed=sg.SEED,
               inputs=[sg.GOLD, sg.PROBS, SHIPPED_SUMMARY, *record_paths,
                       ROOT / "data" / "benchmarks" / "b6" / "silver_train_v2.json",
                       ROOT / "data" / "benchmarks" / "b6" / "silver_dev_v2.json"])

    t = res["item1"]["primary/test"]
    print("primary/test", t["clauses"], "clauses; positives", t["positives"])
    for arm, r in t["arms"].items():
        av = r["owner_averages"]
        per = " ".join(f"{f[:5]} {v['tp']}/{v['fp']}/{v['fn']} F{v['f1']}" for f, v in r["flags"].items())
        print(f"{arm:17s} macro {av['macro_f1']} {av['macro_f1_ci']} micro {av['micro_f1']} {av['micro_f1_ci']} | {per}")
    for arm, d in res["paired_vs_modernbert_large"]["primary/test"].items():
        print(f"{arm} - ModernBERT-large: macro {d['macro_f1_diff']} {d['macro_f1_diff_ci']}, "
              f"micro {d['micro_f1_diff']} {d['micro_f1_diff_ci']}")
    print("per seed", json.dumps(res["per_seed_test"]))


if __name__ == "__main__":
    main()
