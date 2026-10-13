"""Phase 7, re-analysed on the deduplicated life entailment set.

The first run of this ladder was computed against a dataset in which 2,622 of
the 5,930 life award rows were exact duplicates and the negative sampler could
emit the same ground twice (silent bugs 18 and 19). This re-analysis runs on the
rebuilt set and answers three questions with paired tests across all three
seeds, rather than from point estimates:

1. Does ContractNLI pretraining help, per model?
2. Does the Indian legal register beat the non-Indian one?
3. Does the 396M model buy anything over the 109M chain?

Paired McNemar on pooled predictions, plus a per-seed breakdown, because a
single seed of this ladder has previously supported opposite conclusions.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import benjamini_hochberg, mcnemar_correctness  # noqa: E402
from bima.runprov import write_json  # noqa: E402

RUNS = ROOT / "runs" / "a3_life"
OUT = ROOT / "results" / "a3_life.json"

#: The ladder in the order the transfer hypothesis predicts.
ORDER = [
    "bert-base-uncased",
    "legal-bert-base-uncased",
    "InLegalBERT",
    "ModernBERT-large",
]


def load() -> dict[str, dict[int, dict]]:
    """{arm label: {seed: run}}"""
    arms: dict[str, dict[int, dict]] = defaultdict(dict)
    for f in sorted(RUNS.glob("*.json")):
        run = json.loads(f.read_text(encoding="utf-8"))
        if not run.get("stage", "").startswith("ombudsman"):
            continue
        if run.get("seed") is None:
            continue
        label = run["model"].split("/")[-1] + (
            " +CNLI" if "after" in run["stage"] else "")
        arms[label][run["seed"]] = run
    return arms


def correctness(run: dict) -> dict[str, bool]:
    return {eid: p == g for eid, p, g
            in zip(run["example_ids"], run["predictions"], run["gold"],
                   strict=True)}


def _macro_f1(gold: list[str], pred: list[str]) -> float:
    labels = ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")
    scores = []
    for lab in labels:
        tp = sum(1 for g, p in zip(gold, pred, strict=True)
                 if g == lab and p == lab)
        fp = sum(1 for g, p in zip(gold, pred, strict=True)
                 if g != lab and p == lab)
        fn = sum(1 for g, p in zip(gold, pred, strict=True)
                 if g == lab and p != lab)
        denom = 2 * tp + fp + fn
        scores.append(2 * tp / denom if denom else 0.0)
    return float(np.mean(scores))


def macro_f1_diff(a: dict[int, dict], b: dict[int, dict],
                  *, n_boot: int = 10_000, seed: int = 0) -> dict:
    """Paired bootstrap on the macro-F1 *difference*, resampling examples.

    McNemar is a test on per-item correctness, so it answers a question about
    accuracy. It cannot see a macro-F1 gain that comes from redistributing
    errors across classes rather than reducing their number -- and on this
    three-class task, where NOT_MENTIONED is 65% of the test set, that is
    exactly the kind of gain that matters. bert-base +CNLI has *identical*
    accuracy to bert-base (0.757 both, McNemar p=0.92) and +0.043 macro-F1.
    Reporting only McNemar would have called that no difference.
    """
    seeds = sorted(set(a) & set(b))
    rng = np.random.default_rng(seed)
    diffs = []
    point = []
    for s in seeds:
        ra, rb = a[s], b[s]
        ca = dict(zip(ra["example_ids"], ra["predictions"], strict=True))
        cb = dict(zip(rb["example_ids"], rb["predictions"], strict=True))
        gold = dict(zip(ra["example_ids"], ra["gold"], strict=True))
        shared = [e for e in ca if e in cb]
        g = [gold[e] for e in shared]
        pa = [ca[e] for e in shared]
        pb = [cb[e] for e in shared]
        point.append(_macro_f1(g, pa) - _macro_f1(g, pb))
        idx = rng.integers(0, len(shared), size=(n_boot, len(shared)))
        for row in idx:
            gg = [g[i] for i in row]
            diffs.append(_macro_f1(gg, [pa[i] for i in row])
                         - _macro_f1(gg, [pb[i] for i in row]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"delta_macro_f1": float(np.mean(point)),
            "lo": float(lo), "hi": float(hi),
            "excludes_zero": bool(lo > 0 or hi < 0),
            "n_boot": n_boot, "seeds": len(seeds)}


def paired(a: dict[int, dict], b: dict[int, dict]) -> dict:
    """Pool the three seeds, and report each seed separately as well."""
    pooled_a: list[bool] = []
    pooled_b: list[bool] = []
    per_seed = []
    for seed in sorted(set(a) & set(b)):
        ca, cb = correctness(a[seed]), correctness(b[seed])
        shared = [e for e in ca if e in cb]
        xa = [ca[e] for e in shared]
        xb = [cb[e] for e in shared]
        pooled_a += xa
        pooled_b += xb
        r = mcnemar_correctness(xa, xb)
        per_seed.append({"seed": seed, "p": r.p_value,
                         "a_only": r.b, "b_only": r.c})
    pooled = mcnemar_correctness(pooled_a, pooled_b)
    return {
        "pooled_p": pooled.p_value,
        "a_only": pooled.b, "b_only": pooled.c,
        "discordant": pooled.n_discordant,
        "n_pooled": len(pooled_a),
        "per_seed": per_seed,
        "seeds_significant": sum(1 for s in per_seed if s["p"] < 0.05),
    }


def f1s(runs: dict[int, dict]) -> list[float]:
    return [runs[s]["macro_f1"] for s in sorted(runs)]


def main() -> None:
    arms = load()
    if not arms:
        print("no life runs found")
        return

    print(f"{'arm':<32} {'params':>7} {'macro-F1':>15} {'acc':>7} {'seeds':>6}")
    print("-" * 74)
    table = {}
    for label, runs in sorted(arms.items(),
                              key=lambda kv: -float(np.mean(f1s(kv[1])))):
        f = f1s(runs)
        acc = [runs[s]["accuracy"] for s in sorted(runs)]
        any_run = next(iter(runs.values()))
        table[label] = {
            "macro_f1_mean": float(np.mean(f)), "macro_f1_sd": float(np.std(f)),
            "macro_f1_by_seed": f,
            "accuracy_mean": float(np.mean(acc)),
            "params_m": any_run["n_params"] / 1e6,
            "ms_per_example": any_run["inference_ms_per_example"],
            "n_eval": len(any_run["gold"]),
            "seeds": len(runs),
            "per_class_f1": {
                k: float(np.mean([runs[s]["per_class_f1"].get(k, 0.0)
                                  for s in runs]))
                for k in ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")},
        }
        print(f"{label:<32} {any_run['n_params'] / 1e6:>6.0f}M "
              f"{np.mean(f):>8.3f} +-{np.std(f):<5.3f} {np.mean(acc):>7.3f} "
              f"{len(runs):>6}")

    # ---- Q1: does ContractNLI help, per model? -----------------------
    print("\nQ1  ContractNLI pretraining, per model (paired over 3 seeds)")
    print("-" * 74)
    comparisons = []
    cnli = []
    for base in ORDER:
        if base in arms and f"{base} +CNLI" in arms:
            r = paired(arms[f"{base} +CNLI"], arms[base])
            delta = table[f"{base} +CNLI"]["macro_f1_mean"] - \
                table[base]["macro_f1_mean"]
            sd_before = table[base]["macro_f1_sd"]
            sd_after = table[f"{base} +CNLI"]["macro_f1_sd"]
            mf = macro_f1_diff(arms[f"{base} +CNLI"], arms[base])
            cnli.append({"model": base, "delta_macro_f1": delta,
                         "sd_before": sd_before, "sd_after": sd_after,
                         "macro_f1_bootstrap": mf, **r})
            comparisons.append((f"CNLI:{base}", r["pooled_p"]))
            star = "*" if mf["excludes_zero"] else " "
            print(f"  {base:<26} macro-F1 {delta:+.3f} "
                  f"[{mf['lo']:+.3f}, {mf['hi']:+.3f}]{star}  "
                  f"acc McNemar p={r['pooled_p']:.4f}  "
                  f"sd {sd_before:.3f}->{sd_after:.3f}")
    helped = sum(1 for c in cnli if c["delta_macro_f1"] > 0)
    print(f"  -> ContractNLI improves macro-F1 on {helped}/{len(cnli)} models")
    sd_down = sum(1 for c in cnli if c["sd_after"] < c["sd_before"])
    print(f"  -> and lowers seed variance on {sd_down}/{len(cnli)}")

    # ---- Q2: Indian legal register vs non-Indian ---------------------
    print("\nQ2  Indian legal register (InLegalBERT) vs non-Indian (legal-bert)")
    print("-" * 74)
    register = []
    for suffix in ("", " +CNLI"):
        a, b = f"InLegalBERT{suffix}", f"legal-bert-base-uncased{suffix}"
        if a in arms and b in arms:
            r = paired(arms[a], arms[b])
            delta = table[a]["macro_f1_mean"] - table[b]["macro_f1_mean"]
            mf = macro_f1_diff(arms[a], arms[b])
            register.append({"arms": [a, b], "delta_macro_f1": delta,
                             "macro_f1_bootstrap": mf, **r})
            comparisons.append((f"register{suffix or ' (plain)'}",
                                r["pooled_p"]))
            star = "*" if mf["excludes_zero"] else " "
            print(f"  {a:<22} - {b:<30} {delta:+.3f} "
                  f"[{mf['lo']:+.3f}, {mf['hi']:+.3f}]{star}")

    # ---- Q3: 396M vs the best 109M -----------------------------------
    print("\nQ3  396M vs the best 109M arm")
    print("-" * 74)
    size = []
    best_109 = max((lbl for lbl in table if table[lbl]["params_m"] < 200),
                   key=lambda lbl: table[lbl]["macro_f1_mean"])
    for big in ("ModernBERT-large +CNLI", "ModernBERT-large"):
        if big in arms:
            r = paired(arms[big], arms[best_109])
            delta = table[big]["macro_f1_mean"] - table[best_109]["macro_f1_mean"]
            mf = macro_f1_diff(arms[big], arms[best_109])
            size.append({"arms": [big, best_109], "delta_macro_f1": delta,
                         "macro_f1_bootstrap": mf, **r})
            comparisons.append((f"size:{big}", r["pooled_p"]))
            star = "*" if mf["excludes_zero"] else " "
            print(f"  {big:<24} - {best_109:<22} {delta:+.3f} "
                  f"[{mf['lo']:+.3f}, {mf['hi']:+.3f}]{star}  "
                  f"acc p={r['pooled_p']:.4f}")

    # ---- multiplicity -------------------------------------------------
    corrected = benjamini_hochberg([p for _, p in comparisons],
                                   [lbl for lbl, _ in comparisons])
    print(f"\nBenjamini-Hochberg over this family of {len(comparisons)}")
    print("-" * 74)
    for c in corrected:
        mark = "*" if c.significant else " "
        print(f" {mark} {c.label:<34} raw p={c.p_raw:.4f}  "
              f"adjusted={c.p_adj:.4f}")

    sds = [v["macro_f1_sd"] for v in table.values() if v["seeds"] > 1]
    means = [v["macro_f1_mean"] for v in table.values()]
    print(f"\nlargest within-model sd {max(sds):.3f}; "
          f"between-model spread {max(means) - min(means):.3f}")

    write_json(OUT, {
        "dataset": "a3_life_entailment (rebuilt after silent bugs 18 and 19)",
        "n_eval": table[next(iter(table))]["n_eval"],
        "arms": table,
        "contractnli": cnli,
        "register": register,
        "size": size,
        "family_corrected": [
            {"label": c.label, "p_raw": c.p_raw, "p_adjusted": c.p_adj,
             "significant": c.significant} for c in corrected],
        "largest_within_model_sd": max(sds),
        "between_model_spread": max(means) - min(means),
    }, script=__file__, seed=None,
        inputs=sorted(RUNS.glob("*ombudsman*.json")))
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
