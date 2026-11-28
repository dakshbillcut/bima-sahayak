"""B3 statistics for the examiner review (G1, G2, G3, A4, X13), offline.

    python scripts/review_b3_stats.py

No model is called. Every stored B3 answer (``runs/b3/<label>/rows.jsonl``,
copied read-only from the lead's checkout; the SHA-256 of each file is checked
against the stamp in ``results/b3_rescore_medical.json`` first) is scored on
the three key readings of ``data/benchmarks/b3/keys_v2.json``:

* ``v1``: the frozen keyword keys (what the submitted report used; superseded);
* ``v2_wait``: the waiting-period list matched by cited disease group (current);
* ``v2_both``: sub-limits as well (read with care: the sheets the models saw
  stated a keyword test for sub-limits).

Per reading, on the test set (run 0, default effort):

1. every arm with its exact count, Wilson 95% interval, catastrophic errors,
   mean absolute error and cost per claim (run cost / 300);
2. the pre-specified family: McNemar between models within each method,
   Benjamini-Hochberg over the 50 pairs (reproduces ``results/b3_analysis.json``
   on v1; the script stops otherwise);
3. a second family, added for this review (post hoc): McNemar between methods
   within each model (31 pairs), BH within the family; it holds Fable 5.2 PAL
   v. direct;
4. a third family (post hoc): direct method, effort levels within each model
   (7 pairs), BH within the family; it holds Sonnet 5.5 low v. medium (G3);
5. the claims each of the four top arms got wrong, with the answer-key-audit
   and ambulance flags.

Output: ``results/review_b3_stats.json``. ``--v3`` scores the version-3 keys
too (``data/benchmarks/b3/keys_v3.json``, the wording order; readings v1 to
v3_both) and writes ``results/review_b3_stats_v3.json``. Synthetic claims
throughout.
"""
from __future__ import annotations

import hashlib
import importlib.util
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
KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json"
STAMP = ROOT / "results" / "b3_rescore_medical.json"
OUT = ROOT / "results" / "review_b3_stats.json"
READINGS = ("v1", "v2_wait", "v2_both")
TOP_ARMS = ("claude-fable-5-2|pal", "claude-fable-5-2|llm_direct", "claude-opus-5-5|pal",
            "claude-sonnet-5-5|llm_direct")


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def mcnemar_family(pairs: list[tuple[str, dict, dict]]) -> list[dict]:
    """McNemar on each (label, right_a, right_b) pair, BH across the list."""
    labels, pvals, info = [], [], []
    for label, ra, rb in pairs:
        ids = sorted(ra.keys() & rb.keys())
        res = mcnemar_correctness([ra[i] for i in ids], [rb[i] for i in ids])
        labels.append(label)
        pvals.append(res.p_value)
        info.append({"pair": label, "n": len(ids), "a_right_b_wrong": res.b,
                     "a_wrong_b_right": res.c,
                     "diff": round((sum(ra[i] for i in ids) - sum(rb[i] for i in ids))
                                   / len(ids), 4)})
    return [{**row, "p_raw": round(c.p_raw, 6), "p_bh": round(c.p_adj, 6),
             "significant_bh": c.significant, "family_size": len(pvals)}
            for row, c in zip(info, benjamini_hochberg(pvals, labels), strict=True)]


def arm_table(base: list[dict]) -> dict:
    by = defaultdict(list)
    for r in base:
        by[f"{r['model']}|{r['method']}"].append(r)
    out = {}
    for key, rs in sorted(by.items()):
        k = sum(r["exact"] for r in rs)
        iv = wilson(k, len(rs))
        errs = [r["abs_err"] for r in rs if r["abs_err"] is not None]
        cost = sum(r["cost"] for r in rs)
        out[key] = {"n": len(rs), "exact": k, "rate": round(k / len(rs), 4),
                    "ci": [round(iv.lo, 4), round(iv.hi, 4)],
                    "catastrophic": sum(r["catastrophic"] for r in rs),
                    "mae_rupees": round(sum(errs) / len(errs), 2) if errs else None,
                    "cost_usd": round(cost, 4), "cost_per_claim_usd": round(cost / len(rs), 5)}
    return out


def main() -> None:
    global KEYS, OUT, READINGS
    if "--v3" in sys.argv[1:]:
        # The version-3 keys (wording order, owner 28 Nov 2026) beside v1 and v2.
        KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v3.json"
        OUT = ROOT / "results" / "review_b3_stats_v3.json"
        READINGS = ("v1", "v2_wait", "v2_both", "v3", "v3_both")
    rs = _module("rescore_b3_medical")
    stamp = json.loads(STAMP.read_text(encoding="utf-8"))
    kv2 = json.loads(KEYS.read_text(encoding="utf-8"))
    keys = {cid: k for part in kv2["keys"].values() for cid, k in part.items()}
    labels = [lab for lab in stamp["runs"] if lab != "pilot"]
    runs = {}
    for lab in labels:
        f = RUNS / lab / "rows.jsonl"
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if digest != stamp["runs"][lab]["sha256"]:
            sys.exit(f"{f}: sha256 {digest[:16]} is not the stamped "
                     f"{stamp['runs'][lab]['sha256'][:16]}; stop")
        runs[lab] = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    an = _module("analyse_b3")
    flagged, ambulance = an.exclusions()
    audit = json.loads((ROOT / "results" / "b3_answer_key_audit.json").read_text(encoding="utf-8"))
    audit_kind = {cid: [f for f in fl if f in ("calculus", "accident_carve_out")]
                  for part in ("test", "hard") for cid, fl in audit[part]["claims"].items()}

    out: dict = {"synthetic": True, "keys_sha256": stamp["keys"]["sha256"],
                 "runs_sha256": {lab: stamp["runs"][lab]["sha256"] for lab in labels},
                 "families": {
                     "between_models": "pre-specified (reports/B3_design.md): per method, "
                                       "every model pair, BH over the family",
                     "within_model_methods": "post hoc, added for the 28 Nov review: per model, "
                                             "every method pair, BH over the family",
                     "effort_direct": "post hoc, added for the 28 Nov review: direct method, "
                                      "every effort pair within a model, BH over the family"},
                 "readings": {}}
    for reading in READINGS:
        scored = rs.keyed(runs, keys, reading)
        test = [r for lab, rows in scored.items() if lab != "stress" for r in rows]
        base = [r for r in test if r["run"] == 0 and r["effort"] == "default"]
        arms = arm_table(base)
        right = {key: {r["claim_id"]: r["exact"] for r in base
                       if f"{r['model']}|{r['method']}" == key} for key in arms}
        models = sorted({k.split("|")[0] for k in arms})
        methods = sorted({k.split("|")[1] for k in arms})
        between = mcnemar_family([
            (f"{meth}: {a} v {b}", right[f"{a}|{meth}"], right[f"{b}|{meth}"])
            for meth in methods for a, b in combinations(models, 2)
            if f"{a}|{meth}" in right and f"{b}|{meth}" in right])
        within = mcnemar_family([
            (f"{m}: {x} v {y}", right[f"{m}|{x}"], right[f"{m}|{y}"])
            for m in models for x, y in combinations(methods, 2)
            if f"{m}|{x}" in right and f"{m}|{y}" in right])
        direct = [r for r in test if r["method"] == "llm_direct" and r["run"] == 0]
        eff = defaultdict(dict)
        for r in direct:
            eff[(r["model"], r["effort"])][r["claim_id"]] = r["exact"]
        effort_pairs = []
        for m in models:
            levels = sorted(e for (mm, e) in eff if mm == m)
            for x, y in combinations(levels, 2):
                effort_pairs.append((f"{m} direct: {x} v {y}", eff[(m, x)], eff[(m, y)]))
        effort = mcnemar_family(effort_pairs)
        effort_rates = {f"{m}|{e}": {"n": len(v), "exact": sum(v.values()),
                                      "rate": round(sum(v.values()) / len(v), 4),
                                      "ci": [round(wilson(sum(v.values()), len(v)).lo, 4),
                                             round(wilson(sum(v.values()), len(v)).hi, 4)]}
                        for (m, e), v in sorted(eff.items())}
        wrong = {key: [{"claim_id": cid, "audit_flag": audit_kind.get(cid, []),
                        "ambulance_rule_ambiguous": cid in ambulance}
                       for cid, ok in sorted(right[key].items()) if not ok]
                 for key in TOP_ARMS}
        out["readings"][reading] = {
            "arms": arms, "between_models": between,
            "between_models_significant_bh": sum(r["significant_bh"] for r in between),
            "within_model_methods": within,
            "within_model_methods_significant_bh": sum(r["significant_bh"] for r in within),
            "effort_direct": effort, "effort_direct_rates": effort_rates,
            "top_arm_errors": wrong}
    # The pre-specified family must reproduce what is committed.
    v1 = out["readings"]["v1"]["between_models"]
    committed = json.loads((ROOT / "results" / "b3_analysis.json").read_text(
        encoding="utf-8"))["mcnemar"]
    got = {(r["pair"].split(": ")[0], *r["pair"].split(": ")[1].split(" v ")): r["p_bh"]
           for r in v1}
    want = {(r["method"], r["a"], r["b"]): r["p_bh"] for r in committed}
    if got != want:
        sys.exit("v1 between-model McNemar differs from results/b3_analysis.json; stop")
    for reading in ("v2_wait", "v2_both"):
        n_sig = out["readings"][reading]["between_models_significant_bh"]
        if n_sig != stamp["headline"][reading]["mcnemar_significant_bh"]:
            sys.exit(f"{reading}: {n_sig} significant pairs, the stamp says "
                     f"{stamp['headline'][reading]['mcnemar_significant_bh']}; stop")
    out["reproduces"] = ["results/b3_analysis.json mcnemar (v1, all 50 p_bh)",
                         "results/b3_rescore_medical.json headline.*.mcnemar_significant_bh"]
    out["flag_counts_test"] = {
        "calculus": sum("calculus" in v for c, v in audit_kind.items() if c.startswith("B3-20261111")),
        "accident_carve_out": sum("accident_carve_out" in v for c, v in audit_kind.items()
                                  if c.startswith("B3-20261111")),
        "ambulance_rule_ambiguous": sum(c.startswith("B3-20261111") for c in ambulance)}
    write_json(OUT, out, script=__file__,
               inputs=[KEYS, STAMP, ROOT / "results" / "b3_analysis.json",
                       ROOT / "results" / "b3_answer_key_audit.json",
                       *(RUNS / lab / "rows.jsonl" for lab in labels)])
    for reading in READINGS:
        r = out["readings"][reading]
        print(reading, "between", r["between_models_significant_bh"], "/", len(r["between_models"]),
              "within", r["within_model_methods_significant_bh"], "/",
              len(r["within_model_methods"]))
        for row in r["within_model_methods"]:
            if row["pair"].startswith("claude-fable"):
                print("  ", row)
        for row in r["effort_direct"]:
            print("  ", row)
        for k, v in r["top_arm_errors"].items():
            print("  wrong", k, [(w["claim_id"][-5:], w["audit_flag"], w["ambulance_rule_ambiguous"])
                                 for w in v])


if __name__ == "__main__":
    main()
