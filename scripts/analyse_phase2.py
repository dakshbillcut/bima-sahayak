"""Phase 2: re-analyse every stored prediction. No API spend, no re-running.

Everything here is computed from prediction files already on disk. Nothing is
re-estimated by calling a model, which is what makes the results comparable to
the ones the paper already quotes — the point is to attach intervals to those
numbers, not to produce different ones.

Four conventions, applied everywhere:

**The unit is the cluster.** A1 and B4 cluster by claim, A3 by award, B2 and B1
by source document. Bootstraps resample clusters.

**Comparisons are paired.** Every arm in every experiment answers the same
items, so a comparison is an interval on the per-item difference. Two
overlapping marginal intervals are not evidence of no difference.

**p-values carry their family.** Benjamini-Hochberg within each experiment's
comparison set, with the family size reported next to every adjusted value.

**Every comparison carries an MDE.** At n = 12 a null result usually means the
experiment could not have detected the effect. That is a different statement
from "there is no effect", and the MDE column is what distinguishes them.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.metrics import classification_report  # noqa: E402
from bima.eval.stats import (  # noqa: E402
    benjamini_hochberg,
    cluster_bootstrap,
    design_effect,
    ece_sweep,
    effective_n,
    mcnemar_correctness,
    mde_mcnemar,
    mde_paired_mean,
    paired_bootstrap_diff,
    wilson,
)
from bima.runprov import write_json  # noqa: E402

#: runs/ and data/processed/ are gitignored, so a second worktree has neither;
#: BIMA_DATA_ROOT points at the checkout that does. Output stays in this one.
DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
RUNS = DATA_ROOT / "runs"
#: Its own file, never paper_tables.json: writing the merged file wholesale
#: was half of silent bug 21. merge_paper_tables.py reads this file.
OUT_JSON = ROOT / "results" / "phase2_tables.json"
SEED = 20260924
A3_LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]


def iv(interval) -> dict:
    return {"point": interval.point, "lo": interval.lo, "hi": interval.hi,
            "n": interval.n, "n_clusters": interval.n_clusters,
            "method": interval.method, "fragile": interval.fragile}


def macro_f1_of(gold: np.ndarray, pred: np.ndarray, labels) -> float:
    return classification_report([labels[int(i)] for i in gold],
                                 [labels[int(i)] for i in pred],
                                 labels).macro_f1


# =========================================================== A1
def analyse_a1() -> dict:
    arms = json.loads((RUNS / "a1" / "results.json").read_text(encoding="utf-8"))

    # Per (arm, claim): the mean over that claim's 3 repeats. Repeats are not
    # aligned across arms — they are independent draws — so pairing on
    # (claim, repeat) would pair unrelated samples. Pairing on the claim is
    # the honest unit, and it is also the unit the experiment sampled.
    per_claim: dict[str, dict[str, dict]] = {}
    raw: dict[str, list] = {}
    for s in arms:
        name = s["method"]
        by_claim: dict[str, list] = defaultdict(list)
        for r in s["results"]:
            by_claim[r["claim_id"]].append(r)
        per_claim[name] = {
            cid: {
                "exact": float(np.mean([bool(x["exact"]) for x in rs])),
                "abs_error": float(np.mean(
                    [x["abs_error"] for x in rs if x["abs_error"] is not None]))
                if any(x["abs_error"] is not None for x in rs) else None,
                "catastrophic": float(np.mean([bool(x["catastrophic"]) for x in rs])),
                "unparsed": float(np.mean([x["predicted"] is None for x in rs])),
            } for cid, rs in by_claim.items()
        }
        raw[name] = s["results"]

    claims = sorted(per_claim["deterministic"])
    out: dict = {"n_claims": len(claims), "arms": {}, "comparisons": [],
                 "mde": {}, "notes": []}

    for name, rows in per_claim.items():
        ex = [rows[c]["exact"] for c in claims]
        # Marginal exact rate over all observations, clustered by claim.
        flat = [bool(r["exact"]) for r in raw[name]]
        flat_cl = [r["claim_id"] for r in raw[name]]
        errs = [r["abs_error"] for r in raw[name] if r["abs_error"] is not None]
        err_cl = [r["claim_id"] for r in raw[name] if r["abs_error"] is not None]
        cat = [bool(r["catastrophic"]) for r in raw[name]]

        out["arms"][name] = {
            "n_claims": len(claims),
            "n_observations": len(flat),
            "exact_rate_wilson_over_claims": iv(
                wilson(int(round(sum(ex))), len(claims))),
            "exact_rate_clustered": iv(cluster_bootstrap(
                [float(x) for x in flat], flat_cl, np.mean, seed=SEED,
                method="cluster bootstrap over claims")),
            "catastrophic_rate_clustered": iv(cluster_bootstrap(
                [float(x) for x in cat], flat_cl, np.mean, seed=SEED)),
            "mae_clustered": iv(cluster_bootstrap(errs, err_cl, np.mean,
                                                  seed=SEED)) if errs else None,
            "unparsed_rate": float(np.mean([r["predicted"] is None
                                            for r in raw[name]])),
            "design_effect_exact": float(design_effect(
                [float(x) for x in flat], flat_cl)),
        }

    # --- comparison family: every LLM arm against the deterministic control,
    # plus the two best LLM arms against each other.
    det = per_claim["deterministic"]
    family = []
    for name in per_claim:
        if name == "deterministic":
            continue
        a = [per_claim[name][c]["exact"] for c in claims]
        b = [det[c]["exact"] for c in claims]
        d = paired_bootstrap_diff(a, b, None, np.mean, seed=SEED)
        # McNemar on "exactly right on every repeat" against the control,
        # which is right on every claim by construction.
        a_bin = [per_claim[name][c]["exact"] >= 1.0 for c in claims]
        b_bin = [True] * len(claims)
        mc = mcnemar_correctness(a_bin, b_bin)
        family.append({
            "comparison": f"{name} − deterministic (exact rate)",
            "diff": iv(d), "p_raw": mc.p_value,
            "discordant": mc.n_discordant,
        })

    llm = [(n, v["exact_rate_clustered"]["point"]) for n, v in out["arms"].items()
           if n != "deterministic"]
    llm.sort(key=lambda t: -t[1])
    for i in range(min(3, len(llm) - 1)):
        x, y = llm[i][0], llm[i + 1][0]
        a = [per_claim[x][c]["exact"] for c in claims]
        b = [per_claim[y][c]["exact"] for c in claims]
        mc = mcnemar_correctness(
            [per_claim[x][c]["exact"] >= 1.0 for c in claims],
            [per_claim[y][c]["exact"] >= 1.0 for c in claims])
        family.append({
            "comparison": f"{x} − {y} (exact rate)",
            "diff": iv(paired_bootstrap_diff(a, b, None, np.mean, seed=SEED)),
            "p_raw": mc.p_value, "discordant": mc.n_discordant,
        })

    corrected = benjamini_hochberg([f["p_raw"] for f in family],
                                   [f["comparison"] for f in family])
    for f, c in zip(family, corrected, strict=True):
        f["p_adj"] = c.p_adj
        f["significant_after_bh"] = c.significant
        f["family_size"] = len(family)
    out["comparisons"] = family

    # --- MDE
    psis = [f["discordant"] / len(claims) for f in family if f["discordant"]]
    median_psi = float(np.median(psis)) if psis else 0.5
    sd_diffs = []
    names = [n for n in per_claim if n != "deterministic"]
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            sd_diffs.append(np.std([per_claim[x][c]["exact"]
                                    - per_claim[y][c]["exact"] for c in claims]))
    out["mde"] = {
        "n_claims": len(claims),
        "median_discordant_rate": median_psi,
        "mde_exact_rate_paired_mcnemar": mde_mcnemar(median_psi, len(claims)),
        "mde_exact_rate_at_150_claims": mde_mcnemar(median_psi, 150),
        "mde_exact_rate_at_471_claims": mde_mcnemar(median_psi, 471),
        "median_sd_of_paired_exact_difference": float(np.median(sd_diffs)),
        "mde_mean_paired_difference": mde_paired_mean(
            float(np.median(sd_diffs)), len(claims)),
        "note": "psi is the share of claims on which two arms disagree; with "
                "12 claims one claim is 8.3 percentage points",
    }
    return out


# =========================================================== B4
def analyse_b4() -> dict:
    data = json.loads((RUNS / "b4" / "results.json").read_text(encoding="utf-8"))
    checks = data["checks"]

    by_arm: dict[tuple, dict] = defaultdict(dict)
    for c in checks:
        key = (c["generator"], c["rung"], c["checker"])
        by_arm[key][c["claim_id"]] = c

    claims = sorted({c["claim_id"] for c in checks})
    out: dict = {"n_claims": len(claims), "arms": {}, "comparisons": [], "mde": {}}

    def wrong(c, field):
        v = c.get(field)
        if v is None:
            return True
        return abs(v - c["truth"]) > 1.0

    for key, rows in by_arm.items():
        gen, rung, checker = key
        name = f"{gen.split('/')[0]}/{rung}" + (
            f"@{checker.split('/')[-1]}" if rung == "llm_judge" else "")
        present = [c for c in claims if c in rows]
        before = [not wrong(rows[c], "draft") for c in present]
        after = [not wrong(rows[c], "final") for c in present]
        flagged = [bool(rows[c]["flagged"]) for c in present]
        n_wrong = sum(1 for c in present if wrong(rows[c], "draft"))
        misses = sum(1 for c in present
                     if wrong(rows[c], "draft") and not rows[c]["flagged"])
        false_alarms = sum(1 for c in present
                           if not wrong(rows[c], "draft") and rows[c]["flagged"])
        n_right = len(present) - n_wrong

        out["arms"][name] = {
            "generator": gen, "rung": rung, "checker": checker,
            "n_claims": len(present),
            "exact_before": iv(wilson(sum(before), len(present))),
            "exact_after": iv(wilson(sum(after), len(present))),
            "delta_exact": iv(paired_bootstrap_diff(
                [float(x) for x in after], [float(x) for x in before],
                None, np.mean, seed=SEED)),
            "flag_rate": iv(wilson(sum(flagged), len(present))),
            "n_draft_wrong": n_wrong,
            "miss_rate": iv(wilson(misses, n_wrong)) if n_wrong else None,
            "false_alarm_rate": iv(wilson(false_alarms, n_right)) if n_right else None,
        }

    family = []
    for name, v in out["arms"].items():
        if v["rung"] == "none":
            continue
        gen = v["generator"]
        base_key = (gen, "none", gen)
        if base_key not in by_arm:
            continue
        base = by_arm[base_key]
        arm = by_arm[(gen, v["rung"], v["checker"])]
        present = [c for c in claims if c in arm and c in base]
        a = [float(not wrong(arm[c], "final")) for c in present]
        b = [float(not wrong(base[c], "final")) for c in present]
        mc = mcnemar_correctness([x > 0.5 for x in a],
                                 [x > 0.5 for x in b])
        family.append({
            "comparison": f"{name} − no-verification (exact rate)",
            "diff": iv(paired_bootstrap_diff(a, b, None, np.mean, seed=SEED)),
            "p_raw": mc.p_value, "discordant": mc.n_discordant,
        })

    corrected = benjamini_hochberg([f["p_raw"] for f in family],
                                   [f["comparison"] for f in family])
    for f, c in zip(family, corrected, strict=True):
        f["p_adj"] = c.p_adj
        f["significant_after_bh"] = c.significant
        f["family_size"] = len(family)
    out["comparisons"] = family

    psis = [f["discordant"] / len(claims) for f in family if f["discordant"]]
    psi = float(np.median(psis)) if psis else 0.25
    out["mde"] = {
        "n_claims": len(claims), "median_discordant_rate": psi,
        "mde_exact_rate_paired_mcnemar": mde_mcnemar(psi, len(claims)),
        "mde_at_100_claims": mde_mcnemar(psi, 100),
        "mde_at_471_claims": mde_mcnemar(psi, 471),
    }
    return out


# =========================================================== B2
def analyse_b2() -> dict:
    preds = json.loads((RUNS / "b2" / "predictions.json").read_text(encoding="utf-8"))
    y = np.array(preds["y_true"])
    docs = preds["source_docs"]
    arms = sorted(preds["p_allowed"])

    out: dict = {"n": int(y.size), "n_clusters": len(set(docs)),
                 "arms": {}, "comparisons": [], "calibration": {}, "mde": {}}

    correct = {}
    for name in arms:
        p = np.array(preds["p_allowed"][name])
        pred = (p >= 0.5).astype(int)
        hit = (pred == y)
        correct[name] = hit
        conf = np.where(pred == 1, p, 1 - p)
        pc = np.array(preds["p_allowed_calibrated"][name])
        pred_c = (pc >= 0.5).astype(int)
        conf_c = np.where(pred_c == 1, pc, 1 - pc)

        out["arms"][name] = {
            "accuracy_wilson_naive": iv(wilson(int(hit.sum()), int(y.size))),
            "accuracy_clustered": iv(cluster_bootstrap(
                hit.astype(float), docs, np.mean, seed=SEED)),
            "macro_f1_clustered": iv(cluster_bootstrap(
                np.arange(y.size), docs,
                lambda r, _n=name: macro_f1_of(
                    y[np.asarray(r, dtype=int)],
                    (np.array(preds["p_allowed"][_n])[np.asarray(r, dtype=int)]
                     >= 0.5).astype(int), ["dismissed", "allowed"]),
                seed=SEED)),
            "design_effect": float(design_effect(hit.astype(float), docs)),
            "effective_n": float(effective_n(hit.astype(float), docs)),
        }
        out["calibration"][name] = {
            "raw": [{"n_bins": r.n_bins, "ece": r.ece, "lo": r.lo, "hi": r.hi}
                    for r in ece_sweep(conf, hit, docs, n_boot=2000, seed=SEED)],
            "calibrated": [{"n_bins": r.n_bins, "ece": r.ece, "lo": r.lo,
                            "hi": r.hi}
                           for r in ece_sweep(conf_c, (pred_c == y), docs,
                                              n_boot=2000, seed=SEED)],
        }

    family = []
    ordered = sorted(arms, key=lambda n: -out["arms"][n]["accuracy_clustered"]["point"])
    pairs = [(ordered[i], ordered[j])
             for i in range(len(ordered)) for j in range(i + 1, len(ordered))]
    for x, yname in pairs:
        mc = mcnemar_correctness(correct[x].tolist(),
                                 correct[yname].tolist())
        family.append({
            "comparison": f"{x} − {yname} (accuracy)",
            "diff": iv(paired_bootstrap_diff(
                correct[x].astype(float), correct[yname].astype(float),
                docs, np.mean, seed=SEED)),
            "p_raw": mc.p_value, "discordant": mc.n_discordant,
        })
    corrected = benjamini_hochberg([f["p_raw"] for f in family],
                                   [f["comparison"] for f in family])
    for f, c in zip(family, corrected, strict=True):
        f["p_adj"] = c.p_adj
        f["significant_after_bh"] = c.significant
        f["family_size"] = len(family)
    out["comparisons"] = family

    psi = float(np.median([f["discordant"] / y.size for f in family]))
    eff = out["arms"][ordered[0]]["effective_n"]
    out["mde"] = {
        "n": int(y.size), "effective_n": eff, "median_discordant_rate": psi,
        "mde_paired_naive_n": mde_mcnemar(psi, int(y.size)),
        "mde_paired_effective_n": mde_mcnemar(psi, int(eff)) if eff == eff else None,
    }
    return out


# =========================================================== A3
def analyse_a3() -> dict:
    test = [json.loads(line) for line in
            (DATA_ROOT / "data/processed/a3_entailment/test.jsonl").open(encoding="utf-8")]
    award_of = {r["example_id"]: r["award_id"] for r in test}

    runs = defaultdict(list)
    for f in sorted((RUNS / "a3").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("stage", "").startswith("ombudsman") or d.get("seed") is None:
            continue
        if len(d.get("predictions", [])) != len(test):
            continue
        label = d["model"].split("/")[-1] + (
            " +CNLI" if "after" in d["stage"] else "")
        runs[label].append(d)

    prompted = json.loads((RUNS / "a3_llm" / "results.json").read_text(encoding="utf-8"))

    out: dict = {"n": len(test), "n_clusters": len({r["award_id"] for r in test}),
                 "examples_per_cluster": round(
                     len(test) / len({r["award_id"] for r in test}), 3),
                 "arms": {}, "per_seed_mcnemar": [], "comparisons": [],
                 "mde": {}, "budget": []}

    correct_by_arm: dict[str, np.ndarray] = {}
    clusters_by_arm: dict[str, list] = {}

    for label, ds in sorted(runs.items()):
        ids = ds[0]["example_ids"]
        cl = [award_of.get(i, i) for i in ids]
        # Average correctness across seeds, per example. This uses all three
        # seeds without pretending three seeds are three independent samples.
        hits = np.mean([[p == g for p, g in zip(d["predictions"], d["gold"],
                                                strict=True)] for d in ds], axis=0)
        correct_by_arm[label] = hits
        clusters_by_arm[label] = cl
        f1s = [d["macro_f1"] for d in ds]
        out["arms"][label] = {
            "kind": "fine-tuned", "seeds": sorted(d["seed"] for d in ds),
            "n_seeds": len(ds),
            "macro_f1_mean": float(np.mean(f1s)),
            "macro_f1_sd_across_seeds": float(np.std(f1s)),
            "macro_f1_clustered_seed0": iv(cluster_bootstrap(
                np.arange(len(ids)), cl,
                lambda r, _d=ds[0]: macro_f1_of(
                    np.array([A3_LABELS.index(g) for g in _d["gold"]])[
                        np.asarray(r, dtype=int)],
                    np.array([A3_LABELS.index(p) for p in _d["predictions"]])[
                        np.asarray(r, dtype=int)], A3_LABELS),
                seed=SEED)),
            "accuracy_clustered_seedmean": iv(cluster_bootstrap(
                hits, cl, np.mean, seed=SEED)),
            "design_effect": float(design_effect(hits, cl)),
            "effective_n": float(effective_n(hits, cl)),
            "params_m": round(ds[0]["n_params"] / 1e6, 1),
            "inference_ms_per_example": ds[0]["inference_ms_per_example"],
        }
        out["budget"].append({
            "arm": label, "kind": "fine-tuned",
            "train_examples": ds[0]["train_examples"],
            "hyperparameter_trials": 0,
            "seeds": len(ds), "epochs": ds[0]["epochs"],
            "train_seconds_total": round(sum(d["train_seconds"] for d in ds), 1),
            "inference_ms_per_example": ds[0]["inference_ms_per_example"],
            "tokens": None, "dollars": 0.0,
            "note": "local GPU; no API cost; hyperparameters fixed at argparse "
                    "defaults so no trials were run",
        })

    for a in prompted:
        label = a["arm"]
        ids = [p["example_id"] for p in a["predictions"]]
        cl = [award_of.get(i, i) for i in ids]
        hits = np.array([p["gold"] == p["pred"] for p in a["predictions"]],
                        dtype=float)
        correct_by_arm[label] = hits
        clusters_by_arm[label] = cl
        out["arms"][label] = {
            "kind": "prompted", "seeds": [0], "n_seeds": 1,
            "macro_f1_mean": a["macro_f1"],
            "macro_f1_sd_across_seeds": None,
            "macro_f1_clustered_seed0": iv(cluster_bootstrap(
                np.arange(len(ids)), cl,
                lambda r, _a=a: macro_f1_of(
                    np.array([A3_LABELS.index(p["gold"])
                              for p in _a["predictions"]])[np.asarray(r, dtype=int)],
                    np.array([A3_LABELS.index(p["pred"])
                              for p in _a["predictions"]])[np.asarray(r, dtype=int)],
                    A3_LABELS), seed=SEED)),
            "accuracy_clustered_seedmean": iv(cluster_bootstrap(hits, cl, np.mean,
                                                                seed=SEED)),
            "design_effect": float(design_effect(hits, cl)),
            "effective_n": float(effective_n(hits, cl)),
            "params_m": None,
            "inference_ms_per_example": a["ms_per_example"],
        }
        out["budget"].append({
            "arm": label, "kind": "prompted",
            "train_examples": 3 if "3_shot" in label else 0,
            "hyperparameter_trials": 0, "seeds": 1, "epochs": 0,
            "train_seconds_total": 0.0,
            "inference_ms_per_example": a["ms_per_example"],
            "tokens": None,
            "dollars": round(a["cost_usd"], 4),
            "cost_per_1k_usd": round(a["cost_per_1k_usd"], 3),
            "note": "API; exemplars fixed, no tuning",
        })

    # Per-seed McNemar across every fine-tuned pair, all three seeds.
    ft = sorted(runs)
    for i, x in enumerate(ft):
        for yl in ft[i + 1:]:
            for dx in runs[x]:
                dy = next((d for d in runs[yl] if d["seed"] == dx["seed"]), None)
                if dy is None:
                    continue
                cx = [p == g for p, g in zip(dx["predictions"], dx["gold"],
                                             strict=True)]
                cy = [p == g for p, g in zip(dy["predictions"], dy["gold"],
                                             strict=True)]
                mc = mcnemar_correctness(cx, cy)
                out["per_seed_mcnemar"].append({
                    "pair": f"{x} vs {yl}", "seed": dx["seed"],
                    "p_raw": mc.p_value, "discordant": mc.n_discordant,
                    "b": mc.b, "c": mc.c,
                })

    family = []
    ordered = sorted(correct_by_arm,
                     key=lambda n: -out["arms"][n]["accuracy_clustered_seedmean"]["point"])
    for i, x in enumerate(ordered):
        for yl in ordered[i + 1:]:
            if len(correct_by_arm[x]) != len(correct_by_arm[yl]):
                continue
            d = paired_bootstrap_diff(correct_by_arm[x], correct_by_arm[yl],
                                      clusters_by_arm[x], np.mean, seed=SEED)
            mc = mcnemar_correctness(
                (correct_by_arm[x] > 0.5).tolist(),
                (correct_by_arm[yl] > 0.5).tolist())
            family.append({
                "comparison": f"{x} − {yl} (accuracy, seed-mean)",
                "diff": iv(d), "p_raw": mc.p_value,
                "discordant": mc.n_discordant,
            })
    corrected = benjamini_hochberg([f["p_raw"] for f in family],
                                   [f["comparison"] for f in family])
    for f, c in zip(family, corrected, strict=True):
        f["p_adj"] = c.p_adj
        f["significant_after_bh"] = c.significant
        f["family_size"] = len(family)
    out["comparisons"] = family

    psi = float(np.median([f["discordant"] / len(test) for f in family]))
    eff = np.median([v["effective_n"] for v in out["arms"].values()
                     if v["effective_n"] == v["effective_n"]])
    out["mde"] = {
        "n": len(test), "effective_n": float(eff),
        "median_discordant_rate": psi,
        "mde_paired_naive_n": mde_mcnemar(psi, len(test)),
        "mde_paired_effective_n": mde_mcnemar(psi, int(eff)),
    }
    return out


# =========================================================== B1
def analyse_b1() -> dict:
    arms = json.loads((RUNS / "b1" / "results.json").read_text(encoding="utf-8"))
    out: dict = {"n_queries": arms[0]["n_queries"], "arms": {},
                 "comparisons": [], "note": ""}
    per_q = {a["name"]: np.array(a["per_query_ndcg"]) for a in arms}

    for a in arms:
        v = per_q[a["name"]]
        out["arms"][a["name"]] = {
            "ndcg_at_10": iv(cluster_bootstrap(v, None, np.mean, seed=SEED)),
            "recall_at_50": a["recall_at_50"], "mrr_at_10": a["mrr_at_10"],
        }

    family = []
    base = "random"
    for name, v in per_q.items():
        if name == base:
            continue
        family.append({
            "comparison": f"{name} − {base} (nDCG@10)",
            "diff": iv(paired_bootstrap_diff(v, per_q[base], None, np.mean,
                                             seed=SEED)),
            "p_raw": float(wilcoxon(v, per_q[base]).pvalue),
        })
    if "BGE-M3 (zero-shot)" in per_q and "BM25 + BGE-M3 (RRF)" in per_q:
        family.append({
            "comparison": "BGE-M3 (zero-shot) − BM25 + BGE-M3 (RRF) (nDCG@10)",
            "diff": iv(paired_bootstrap_diff(
                per_q["BGE-M3 (zero-shot)"], per_q["BM25 + BGE-M3 (RRF)"],
                None, np.mean, seed=SEED)),
            "p_raw": float(wilcoxon(per_q["BGE-M3 (zero-shot)"],
                               per_q["BM25 + BGE-M3 (RRF)"]).pvalue),
        })
    corrected = benjamini_hochberg([f["p_raw"] for f in family],
                                   [f["comparison"] for f in family])
    for f, c in zip(family, corrected, strict=True):
        f["p_adj"] = c.p_adj
        f["significant_after_bh"] = c.significant
        f["family_size"] = len(family)
    out["comparisons"] = family
    out["note"] = (
        "The 200 queries come from only 4 held-out source documents. Query-level "
        "intervals treat queries as independent, which they are not; a "
        "document-clustered interval cannot be formed from four clusters. Both "
        "facts are reported and neither is resolvable without more documents."
    )
    return out


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    tables: dict = {}
    for name, fn in (("A1", analyse_a1), ("B4", analyse_b4), ("B2", analyse_b2),
                     ("A3", analyse_a3), ("B1", analyse_b1)):
        print(f"{name} ...", flush=True)
        tables[name] = fn()

    write_json(OUT_JSON, tables, script=__file__, seed=SEED,
               inputs=[RUNS / "a1" / "results.json", RUNS / "b4" / "results.json",
                       RUNS / "b2" / "predictions.json", RUNS / "a3",
                       RUNS / "a3_llm" / "results.json",
                       RUNS / "b1" / "results.json"],
               conventions={
                   "bootstrap_resamples": 10000,
                   "alpha": 0.05, "power": 0.80,
                   "clusters": {"A1": "claim", "B4": "claim",
                                "B2": "source_doc", "A3": "award",
                                "B1": "source_doc (4 only — not usable)"},
                   "correction": "Benjamini-Hochberg within each experiment",
               })
    print(f"\n-> {OUT_JSON}")

    a1 = tables["A1"]
    print(f"\nA1  n={a1['n_claims']} claims")
    for name, v in sorted(a1["arms"].items(),
                          key=lambda kv: -kv[1]["exact_rate_clustered"]["point"]):
        e = v["exact_rate_clustered"]
        w = v["exact_rate_wilson_over_claims"]
        print(f"  {name:<26} exact {e['point']:.3f} "
              f"[{e['lo']:.3f},{e['hi']:.3f}] clustered   "
              f"Wilson/claims [{w['lo']:.3f},{w['hi']:.3f}]")
    m = a1["mde"]
    print(f"  MDE at n=12: {m['mde_exact_rate_paired_mcnemar']:.3f}  |  "
          f"at n=150: {m['mde_exact_rate_at_150_claims']:.3f}  |  "
          f"at n=471: {m['mde_exact_rate_at_471_claims']:.3f}")
    sig = [c for c in a1["comparisons"] if c["significant_after_bh"]]
    print(f"  {len(sig)}/{len(a1['comparisons'])} comparisons survive BH")

    b2 = tables["B2"]
    print(f"\nB2  n={b2['n']} in {b2['n_clusters']} documents")
    for name, v in sorted(b2["arms"].items(),
                          key=lambda kv: -kv[1]["accuracy_clustered"]["point"]):
        a = v["accuracy_clustered"]
        nv = v["accuracy_wilson_naive"]
        print(f"  {name:<30} acc {a['point']:.3f} [{a['lo']:.3f},{a['hi']:.3f}] "
              f"clustered  (naive [{nv['lo']:.3f},{nv['hi']:.3f}])  "
              f"deff {v['design_effect']:.2f}  eff-n {v['effective_n']:.0f}")
    sig = [c for c in b2["comparisons"] if c["significant_after_bh"]]
    print(f"  {len(sig)}/{len(b2['comparisons'])} comparisons survive BH")

    a3 = tables["A3"]
    print(f"\nA3  n={a3['n']} in {a3['n_clusters']} awards "
          f"({a3['examples_per_cluster']}/award)")
    for name, v in sorted(a3["arms"].items(),
                          key=lambda kv: -kv[1]["macro_f1_mean"]):
        f = v["macro_f1_clustered_seed0"]
        print(f"  {name:<30} macroF1 {v['macro_f1_mean']:.3f} "
              f"[{f['lo']:.3f},{f['hi']:.3f}]  deff {v['design_effect']:.2f}  "
              f"eff-n {v['effective_n']:.0f}  ({v['kind']})")
    sig = [c for c in a3["comparisons"] if c["significant_after_bh"]]
    print(f"  {len(sig)}/{len(a3['comparisons'])} comparisons survive BH "
          f"| MDE {a3['mde']['mde_paired_effective_n']:.3f} at effective n")

    b4 = tables["B4"]
    print(f"\nB4  n={b4['n_claims']} claims")
    sig = [c for c in b4["comparisons"] if c["significant_after_bh"]]
    print(f"  {len(sig)}/{len(b4['comparisons'])} comparisons survive BH  | "
          f"MDE {b4['mde']['mde_exact_rate_paired_mcnemar']:.3f} at n=26, "
          f"{b4['mde']['mde_at_100_claims']:.3f} at n=100")

    b1 = tables["B1"]
    print(f"\nB1  n={b1['n_queries']} queries from 4 documents")
    sig = [c for c in b1["comparisons"] if c["significant_after_bh"]]
    print(f"  {len(sig)}/{len(b1['comparisons'])} comparisons survive BH")


if __name__ == "__main__":
    main()
