"""B3 analysis: every completed run on the frozen test and stress sets.

Reads ``runs/b3/<label>/rows.jsonl`` for every label except the dev pilot.
Outputs ``results/b3_analysis.json`` and ``results/figures/b3_ladder.csv``:

* per model x method x stratum on test (run 0, default effort): exact match
  (Wilson), catastrophic errors, mean absolute rupee error, visible and
  hidden tokens, cost; on all cases and excluding answer-key-flagged cases
  (``results/b3_answer_key_audit.json``, calculus and accident flags, post hoc);
  and, by the owner's decision of 27 Nov 2026, also excluding the cases whose
  frozen key the ambulance rule (lead prompt L8(b)) would change
  (``results/engine_rule_impact.json``, ``ambulance_rule_ambiguous``), alone
  and together with the audit flags (``*_excl_ambulance``, ``*_excl_both``);
* pass^3 on the hard stratum for models with runs 0-2;
* the hard stress set, per model x method;
* paired McNemar between models for each method (test, run 0), with
  Benjamini-Hochberg across the whole family;
* M2 (direct, default v. low effort) and M3 (direct, low / medium / high).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import benjamini_hochberg, mcnemar_correctness, wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

RUNS = ROOT / "runs" / "b3"
STRATA = ("all", "easy", "medium", "hard")


def load() -> dict[str, list[dict]]:
    out = {}
    for d in sorted(RUNS.iterdir()):
        f = d / "rows.jsonl"
        if d.name != "pilot" and f.exists():
            out[d.name] = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    return out


def cell(rows: list[dict]) -> dict:
    if not rows:
        return {}
    k = sum(r["exact"] for r in rows)
    iv = wilson(k, len(rows))
    errs = [r["abs_err"] for r in rows if r["abs_err"] is not None]
    return {"n": len(rows), "exact": k, "rate": round(k / len(rows), 4),
            "ci": [round(iv.lo, 4), round(iv.hi, 4)],
            "catastrophic": sum(r["catastrophic"] for r in rows),
            "unparsed": sum(r["pred"] is None for r in rows),
            "errors_api": sum(r["error"] is not None for r in rows),
            "mae_rupees": round(sum(errs) / len(errs), 2) if errs else None,
            "visible_out": sum(r["visible_out"] for r in rows),
            "thinking": sum(r["thinking"] for r in rows),
            "cost_usd": round(sum(r["cost"] for r in rows), 4)}


def exclusions() -> tuple[set, set]:
    """The answer-key-audit flags (calculus, accident) and the ambulance-rule cases."""
    flagged = set()
    audit = ROOT / "results" / "b3_answer_key_audit.json"
    if audit.exists():
        a = json.loads(audit.read_text(encoding="utf-8"))
        for part in ("test", "hard"):
            flagged |= {cid for cid, fl in a[part]["claims"].items()
                        if {"calculus", "accident_carve_out"} & set(fl)}
    ambulance = set()
    impact = ROOT / "results" / "engine_rule_impact.json"
    if impact.exists():
        amb = json.loads(impact.read_text(encoding="utf-8"))["ambulance_rule_ambiguous"]
        ambulance = set(amb["b3_test"]) | set(amb["b3_hard"])
    return flagged, ambulance


def analyse(runs: dict[str, list[dict]], flagged: set, ambulance: set) -> tuple[dict, list[dict]]:
    """Every table of the analysis from the scored rows (``exact`` per row)."""
    both = flagged | ambulance
    test_labels = [k for k in runs if k != "stress"]
    test = [r for k in test_labels for r in runs[k]]
    base = [r for r in test if r["run"] == 0 and r["effort"] == "default"]
    out: dict = {"labels": list(runs), "excluded_flagged": len(flagged), "test": {}, "test_excl": {},
                 "pass3_hard": {}, "stress": {}, "stress_excl": {}, "mcnemar": [], "m2": {}, "m3": {},
                 "excluded_ambulance": len(ambulance), "excluded_both": len(both),
                 "test_excl_ambulance": {}, "test_excl_both": {},
                 "stress_excl_ambulance": {}, "stress_excl_both": {}}
    by = defaultdict(list)
    for r in base:
        by[(r["model"], r["method"])].append(r)
    fig = []
    for (model, method), rs in sorted(by.items()):
        key = f"{model}|{method}"
        out["test"][key] = {s: cell([r for r in rs if s == "all" or r["stratum"] == s]) for s in STRATA}
        out["test_excl"][key] = {s: cell([r for r in rs if (s == "all" or r["stratum"] == s)
                                          and r["claim_id"] not in flagged]) for s in STRATA}
        for name, drop in (("test_excl_ambulance", ambulance), ("test_excl_both", both)):
            out[name][key] = {s: cell([r for r in rs if (s == "all" or r["stratum"] == s)
                                       and r["claim_id"] not in drop]) for s in STRATA}
        for s in STRATA:
            c = out["test"][key][s]
            fig.append({"model": model, "method": method, "stratum": s, "n": c["n"],
                        "exact_rate": c["rate"], "ci_lo": c["ci"][0], "ci_hi": c["ci"][1],
                        "exact_rate_excl_flagged": out["test_excl"][key][s].get("rate"),
                        "exact_rate_excl_ambulance": out["test_excl_ambulance"][key][s].get("rate"),
                        "exact_rate_excl_both": out["test_excl_both"][key][s].get("rate")})
    hard = [r for r in test if r["stratum"] == "hard" and r["effort"] == "default"]
    hb = defaultdict(lambda: defaultdict(dict))
    for r in hard:
        hb[(r["model"], r["method"])][r["claim_id"]][r["run"]] = r["exact"]
    for (model, method), claims in sorted(hb.items()):
        full = {c: v for c, v in claims.items() if set(v) >= {0, 1, 2}}
        if full:
            k = sum(all(v.values()) for v in full.values())
            iv = wilson(k, len(full))
            ex = {c: v for c, v in full.items() if c not in flagged}
            exa = {c: v for c, v in full.items() if c not in ambulance}
            exb = {c: v for c, v in full.items() if c not in both}
            out["pass3_hard"][f"{model}|{method}"] = {
                "claims": len(full), "right_all_3": k, "pass3": round(k / len(full), 4),
                "ci": [round(iv.lo, 4), round(iv.hi, 4)],
                "pass3_excl_flagged": round(sum(all(v.values()) for v in ex.values()) / len(ex), 4)
                if ex else None,
                "pass3_excl_ambulance": round(sum(all(v.values()) for v in exa.values()) / len(exa), 4)
                if exa else None,
                "claims_excl_ambulance": len(exa),
                "pass3_excl_both": round(sum(all(v.values()) for v in exb.values()) / len(exb), 4)
                if exb else None,
                "claims_excl_both": len(exb),
                "any_run_right": sum(any(v.values()) for v in full.values()),
                "run_to_run_disagreements": sum(len(set(v.values())) > 1 for v in full.values())}
    if "stress" in runs:
        sb = defaultdict(list)
        for r in runs["stress"]:
            sb[(r["model"], r["method"])].append(r)
        for (model, method), rs in sorted(sb.items()):
            out["stress"][f"{model}|{method}"] = cell(rs)
            out["stress_excl"][f"{model}|{method}"] = cell([r for r in rs if r["claim_id"] not in flagged])
            out["stress_excl_ambulance"][f"{model}|{method}"] = cell(
                [r for r in rs if r["claim_id"] not in ambulance])
            out["stress_excl_both"][f"{model}|{method}"] = cell(
                [r for r in rs if r["claim_id"] not in both])
    labels, pvals, info = [], [], []
    methods = sorted({m for _, m in by})
    models = sorted({m for m, _ in by})
    for method in methods:
        for a, b in combinations(models, 2):
            ra = {r["claim_id"]: r["exact"] for r in by.get((a, method), [])}
            rb = {r["claim_id"]: r["exact"] for r in by.get((b, method), [])}
            ids = sorted(ra.keys() & rb.keys())
            if len(ids) < 50:
                continue
            res = mcnemar_correctness([ra[i] for i in ids], [rb[i] for i in ids])
            labels.append(f"{method}: {a} v {b}")
            pvals.append(res.p_value)
            info.append({"method": method, "a": a, "b": b, "n": len(ids),
                         "a_right_b_wrong": res.b, "a_wrong_b_right": res.c,
                         "diff": round((sum(ra[i] for i in ids) - sum(rb[i] for i in ids)) / len(ids), 4)})
    for row, corr in zip(info, benjamini_hochberg(pvals, labels), strict=True):
        out["mcnemar"].append({**row, "p_raw": round(corr.p_raw, 6), "p_bh": round(corr.p_adj, 6),
                               "significant_bh": corr.significant, "family_size": len(pvals)})
    _effort(out, test, ambulance, both)
    return out, fig


def _effort(out: dict, test: list[dict], ambulance: set, both: set) -> None:
    direct = [r for r in test if r["method"] == "llm_direct" and r["run"] == 0]
    eff = defaultdict(list)
    for r in direct:
        eff[(r["model"], r["effort"])].append(r)
    for (model, effort), rs in sorted(eff.items()):
        c = cell(rs)
        entry = {"rate": c["rate"], "ci": c["ci"], "n": c["n"], "thinking": c["thinking"],
                 "visible_out": c["visible_out"], "cost_usd": c["cost_usd"],
                 "hard_rate": cell([r for r in rs if r["stratum"] == "hard"]).get("rate"),
                 "rate_excl_ambulance": cell([r for r in rs if r["claim_id"] not in ambulance]).get("rate"),
                 "rate_excl_both": cell([r for r in rs if r["claim_id"] not in both]).get("rate")}
        out["m2" if effort in ("default", "low") else "m3"].setdefault(model, {})[effort] = entry
        if effort in ("default", "low"):
            out["m3"].setdefault(model, {})[effort] = entry


def main() -> None:
    flagged, ambulance = exclusions()
    impact = ROOT / "results" / "engine_rule_impact.json"
    out, fig = analyse(load(), flagged, ambulance)
    fig_path = ROOT / "results" / "figures" / "b3_ladder.csv"
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    with fig_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fig[0]))
        w.writeheader()
        w.writerows(fig)
    write_json(ROOT / "results" / "b3_analysis.json", out, script=__file__,
               inputs=[ROOT / "data" / "benchmarks" / "b3" / "test.json", impact])
    for key, v in out["test"].items():
        print(f"{key:38} " + "  ".join(f"{s} {v[s]['rate']}" for s in STRATA if v[s]))
    for key, v in out["pass3_hard"].items():
        print("pass3", key, v["pass3"], v["ci"], "excl", v["pass3_excl_flagged"])
    for key, v in out["stress"].items():
        print("stress", key, v["rate"], v["ci"])


if __name__ == "__main__":
    main()
