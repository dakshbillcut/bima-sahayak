"""B3 test-set grid for the examiner review (Table 7.1): every model x method cell, both key sets.

    python scripts/b3_review_grid.py

No model is called. Reads the stored B3 answers (``runs/b3/<label>/rows.jsonl``,
copied read-only from the lead's checkout; digests in the output) and the
review arms (``runs/b3_review/<label>/rows.jsonl``, ``scripts/run_b3_review.py``),
and scores run 0 at default effort on the 300 test claims against v1 (frozen
keyword keys, what the report used), v2_wait (the current reading) and v2_both
(``data/benchmarks/b3/keys_v2.json``; the models' sheets gave a keyword
sub-limit rule, so v2_both marks wrong a model that followed it).

Per cell: exact within Rs 1 (Wilson 95%), catastrophic (more than 10% off,
or unparsed), MAE over parsed answers, cost and cost per claim, with and
without the 36 ambulance-rule-ambiguous claims. Tests (design:
``reports/review/RP_design_amendment.md``): McNemar per method over every
model pair with Benjamini-Hochberg, (a) the published 50-pair family, which
must reproduce 43 / 45 / 45 significant pairs, (b) the family with the review
arms; PAL v. direct within each model (BH over the six); all method pairs
within Fable 5.2. Outputs ``results/b3_review_grid.json`` and the tables in
``reports/review/RP_tables.md``. Synthetic claims throughout.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from decimal import Decimal
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import benjamini_hochberg, mcnemar_correctness, wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

RUNS = ROOT / "runs" / "b3"
REVIEW = ROOT / "runs" / "b3_review"
KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json"
OUT = ROOT / "results" / "b3_review_grid.json"
TABLES = ROOT / "reports" / "review" / "RP_tables.md"
READINGS = ("v1", "v2_wait", "v2_both")
TOL = Decimal("1.00")
TEST_LABELS = ("main", "others", "others_sonnet46", "reserve_fable52")
MODELS = {"claude-fable-5-2": "Fable 5.2", "claude-opus-5-5": "Opus 5.5",
          "claude-sonnet-5-5": "Sonnet 5.5", "claude-sonnet-4-6": "Sonnet 4.6",
          "claude-haiku-5-5": "Haiku 5.5", "claude-haiku-4-5": "Haiku 4.5"}
METHODS = {"llm_direct": "direct", "llm_cot": "CoT", "llm_structured": "structured JSON",
           "pal": "PAL"}


def rescored(r: dict, truth: Decimal) -> tuple[bool, bool, float | None]:
    """(exact, catastrophic, abs error) by run_b3's rules."""
    pred = None if r["pred"] is None else Decimal(str(r["pred"]))
    err = None if pred is None else abs(pred - truth)
    cat = pred is None or (truth > 0 and err / truth > Decimal("0.10")) or (truth == 0 and err > TOL)
    return pred is not None and err <= TOL, cat, None if err is None else float(err)


def arm_cell(rows: list[dict], keys: dict, reading: str, drop: frozenset = frozenset()) -> dict:
    rows = [r for r in rows if r["claim_id"] not in drop]
    scored = [rescored(r, Decimal(keys[r["claim_id"]][reading])) for r in rows]
    k = sum(s[0] for s in scored)
    iv = wilson(k, len(rows))
    errs = [s[2] for s in scored if s[2] is not None]
    cost = sum(r["cost"] for r in rows)
    out = {"n": len(rows), "exact": k, "rate": round(k / len(rows), 4),
           "ci": [round(iv.lo, 4), round(iv.hi, 4)],
           "catastrophic": sum(s[1] for s in scored),
           "unparsed": sum(r["pred"] is None for r in rows),
           "mae_rupees": round(sum(errs) / len(errs), 2) if errs else None,
           "cost_usd": round(cost, 4), "cost_per_claim_usd": round(cost / len(rows), 5)}
    for s in ("easy", "medium", "hard"):
        x = [sc for r, sc in zip(rows, scored, strict=True) if r["stratum"] == s]
        if x:
            out[f"rate_{s}"] = round(sum(v[0] for v in x) / len(x), 4)
    return out


def paired(rows_a: list[dict], rows_b: list[dict], keys: dict, reading: str) -> dict:
    ra = {r["claim_id"]: rescored(r, Decimal(keys[r["claim_id"]][reading]))[0] for r in rows_a}
    rb = {r["claim_id"]: rescored(r, Decimal(keys[r["claim_id"]][reading]))[0] for r in rows_b}
    ids = sorted(ra.keys() & rb.keys())
    res = mcnemar_correctness([ra[i] for i in ids], [rb[i] for i in ids])
    return {"n": len(ids), "a_right_b_wrong": res.b, "a_wrong_b_right": res.c,
            "diff": round((sum(ra[i] for i in ids) - sum(rb[i] for i in ids)) / len(ids), 4),
            "p_raw": round(res.p_value, 6), "_p": res.p_value}


def family(tests: list[dict]) -> list[dict]:
    """BH over ``tests``, from the unrounded p-values (``_p``) where present."""
    corr = benjamini_hochberg([t.get("_p", t["p_raw"]) for t in tests])
    return [{**{k: v for k, v in t.items() if k != "_p"}, "p_bh": round(c.p_adj, 6),
             "significant_bh": c.significant, "family_size": len(tests)}
            for t, c in zip(tests, corr, strict=True)]


def _rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def load_arms() -> tuple[dict, dict, set]:
    """{(model, method): rows} for run 0, default effort, test; digests; review arm keys."""
    arms: dict = defaultdict(list)
    digests, review = {}, set()
    sources = [(RUNS / lab / "rows.jsonl", False) for lab in TEST_LABELS]
    sources += [(p, True) for p in sorted(REVIEW.glob("*/rows.jsonl"))]
    for path, is_review in sources:
        rows = _rows(path)
        digests[str(path.relative_to(ROOT)).replace("\\", "/")] = {
            "rows": len(rows), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for r in rows:
            if r["run"] == 0 and r["effort"] == "default":
                arms[(r["model"], r["method"])].append(r)
                if is_review:
                    review.add((r["model"], r["method"]))
    for k, v in arms.items():
        if len(v) != 300 or len({r["claim_id"] for r in v}) != 300:
            sys.exit(f"{k}: {len(v)} rows, expected 300 distinct test claims; stop")
    return dict(arms), digests, review


def mcnemar_family(arms: dict, keys: dict, reading: str, include: set) -> list[dict]:
    tests = []
    methods = sorted({m for _, m in include})
    models = sorted({m for m, _ in include})
    for method in methods:
        for a, b in combinations(models, 2):
            if (a, method) in include and (b, method) in include:
                tests.append({"method": method, "a": a, "b": b,
                              **paired(arms[(a, method)], arms[(b, method)], keys, reading)})
    return family(tests)


def main() -> None:
    kv2 = json.loads(KEYS.read_text(encoding="utf-8"))
    keys = kv2["keys"]["test"]
    arms, digests, review = load_arms()
    amb = frozenset(json.loads((ROOT / "results" / "engine_rule_impact.json").read_text(
        encoding="utf-8"))["ambulance_rule_ambiguous"]["b3_test"])
    audit = json.loads((ROOT / "results" / "b3_answer_key_audit.json").read_text(encoding="utf-8"))
    flagged = frozenset(cid for cid, fl in audit["test"]["claims"].items()
                        if {"calculus", "accident_carve_out"} & set(fl))
    published = set(arms) - review
    out: dict = {"synthetic": True, "set": "test (300 claims), run 0, default effort",
                 "readings": kv2["readings"], "keys_sha256": hashlib.sha256(KEYS.read_bytes()).hexdigest(),
                 "inputs": digests, "review_arms": sorted(f"{m}|{k}" for m, k in review),
                 "excluded_ambulance": len(amb), "excluded_audit_flags": len(flagged),
                 "grid": {}, "mcnemar_published_family": {}, "mcnemar_extended_family": {},
                 "pal_v_direct_within_model": {}, "fable_method_pairs": {}, "checks": {}}
    for reading in READINGS:
        out["grid"][reading] = {}
        for key in sorted(arms):
            c = arm_cell(arms[key], keys, reading)
            c["excl_ambulance"] = {f: arm_cell(arms[key], keys, reading, amb)[f]
                                   for f in ("n", "exact", "rate", "ci", "catastrophic")}
            c["excl_ambulance_and_flags"] = {f: arm_cell(arms[key], keys, reading, amb | flagged)[f]
                                             for f in ("n", "exact", "rate", "ci")}
            out["grid"][reading][f"{key[0]}|{key[1]}"] = c
        pub = mcnemar_family(arms, keys, reading, published)
        out["mcnemar_published_family"][reading] = pub
        if review:
            out["mcnemar_extended_family"][reading] = mcnemar_family(arms, keys, reading, set(arms))
        within = [{"model": m, "a": "pal", "b": "llm_direct",
                   **paired(arms[(m, "pal")], arms[(m, "llm_direct")], keys, reading)}
                  for m in MODELS if (m, "pal") in arms and (m, "llm_direct") in arms]
        out["pal_v_direct_within_model"][reading] = family(within)
        fm = sorted(k for (mm, k) in arms if mm == "claude-fable-5-2")
        out["fable_method_pairs"][reading] = family(
            [{"model": "claude-fable-5-2", "a": a, "b": b,
              **paired(arms[("claude-fable-5-2", a)], arms[("claude-fable-5-2", b)], keys, reading)}
             for a, b in combinations(fm, 2)])
    # Checks against what is committed: v1 cells = b3_analysis; published family counts.
    an = json.loads((ROOT / "results" / "b3_analysis.json").read_text(encoding="utf-8"))
    bad = [k for k in an["test"] if any(an["test"][k]["all"][f] != out["grid"]["v1"][k][f]
                                        for f in ("exact", "catastrophic", "mae_rupees", "cost_usd"))]
    rs = json.loads((ROOT / "results" / "b3_rescore_medical.json").read_text(encoding="utf-8"))
    sig = {r: sum(t["significant_bh"] for t in out["mcnemar_published_family"][r]) for r in READINGS}
    want = {r: rs["headline"][r]["mcnemar_significant_bh"] for r in READINGS}
    pv = {f"{t['method']}|{t['a']}|{t['b']}": t["p_bh"] for t in an["mcnemar"]}
    pv_bad = [k for t in out["mcnemar_published_family"]["v1"]
              if pv.get(k := f"{t['method']}|{t['a']}|{t['b']}") != t["p_bh"]]
    v2 = [k for k in rs["headline"]["v2_wait"]["test"]
          if rs["headline"]["v2_wait"]["test"][k]["all"]["exact"] != out["grid"]["v2_wait"][k]["exact"]]
    out["checks"] = {"v1_cells_equal_b3_analysis": not bad, "mismatched": bad,
                     "published_family_size": len(out["mcnemar_published_family"]["v1"]),
                     "published_significant": sig, "expected_significant": want,
                     "v1_p_bh_equal_b3_analysis": not pv_bad,
                     "v2_wait_counts_equal_b3_rescore_medical": not v2}
    if bad or sig != want or pv_bad or v2:
        sys.exit(f"reproduction failed: {out['checks']}; stop")
    write_json(OUT, out, script=__file__,
               inputs=[KEYS, ROOT / "results" / "b3_analysis.json",
                       ROOT / "results" / "b3_rescore_medical.json",
                       *(ROOT / p for p in digests)])
    TABLES.write_text(tables(out), encoding="utf-8", newline="\n")
    print(f"checks {out['checks']}; review arms {out['review_arms']}; tables -> {TABLES}")


def _name(key: str) -> tuple[str, str]:
    m, k = key.split("|")
    return MODELS[m], METHODS[k]


def _pct(c: dict) -> str:
    return f"{c['rate']:.3f} [{c['ci'][0]:.3f}, {c['ci'][1]:.3f}]"


def _p(p: float) -> str:
    return "<0.000001" if p < 1e-6 else f"{p:.4f}" if p >= 1e-4 else f"{p:.2e}"


def tables(out: dict) -> str:
    g1, g2, g3 = (out["grid"][r] for r in READINGS)
    order = sorted(g2, key=lambda k: (list(MODELS).index(k.split("|")[0]),
                                      list(METHODS).index(k.split("|")[1])))
    new = set(out["review_arms"])
    L = ["# B3 test-set grid (generated by scripts/b3_review_grid.py; do not edit by hand)", "",
         "300 synthetic test claims, run 0, default effort. Exact = within Rs 1 of the reference "
         "answer. Catastrophic = more than 10% off, or no parseable answer. MAE over parsed "
         "answers. Cost per claim = run cost / 300 (Message Batches, half price). v1 = original "
         "keyword keys (the submitted report); v2_wait = waiting-period list matched by cited "
         "ICD-10 disease group (current). * = arm run for the review (28 Nov 2026).", "",
         "## Grid", "",
         "| Model | Method | v1 exact [95% CI] | v1 catastrophic | v1 MAE (Rs) | v2_wait exact [95% CI] "
         "| v2_wait catastrophic | v2_wait MAE (Rs) | v2_both exact | Cost per claim ($) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k in order:
        m, meth = _name(k)
        a, b, c = g1[k], g2[k], g3[k]
        star = "*" if k in new else ""
        L.append(f"| {m} | {meth}{star} | {_pct(a)} | {a['catastrophic']} | {a['mae_rupees']:,.0f} "
                 f"| {_pct(b)} | {b['catastrophic']} | {b['mae_rupees']:,.0f} | {c['rate']:.3f} "
                 f"| {a['cost_per_claim_usd']:.4f} |")
    L += ["", "## Proposed Table 7.1 (paper format: percent, Rs with international grouping)", "",
          "| Model | Method | Keyword reading (v1) [95% CI] | Disease-group reading (v2) [95% CI] "
          "| Catastrophic errors (v2) | Mean absolute error, Rs (v2) | Cost per claim, US$ |",
          "|---|---|---|---|---|---|---|"]

    def pc(c: dict) -> str:
        return f"{100 * c['rate']:.1f}% [{100 * c['ci'][0]:.1f}, {100 * c['ci'][1]:.1f}]"
    for mk in MODELS:
        for kk in METHODS:
            k = f"{mk}|{kk}"
            if k not in g2:
                L.append(f"| {MODELS[mk]} | {METHODS[kk]} | not run | not run | | | |")
                continue
            a, b = g1[k], g2[k]
            L.append(f"| {MODELS[mk]} | {METHODS[kk]}{'*' if k in new else ''} | {pc(a)} | {pc(b)} "
                     f"| {b['catastrophic']} | {b['mae_rupees']:,.0f} | {a['cost_per_claim_usd']:.4f} |")
    L += ["", "## Without the 36 ambulance-rule-ambiguous claims (n 264)", "",
          "| Model | Method | v1 [95% CI] | v2_wait [95% CI] | v2_wait catastrophic |", "|---|---|---|---|---|"]
    for k in order:
        m, meth = _name(k)
        L.append(f"| {m} | {meth}{'*' if k in new else ''} | {_pct(g1[k]['excl_ambulance'])} "
                 f"| {_pct(g2[k]['excl_ambulance'])} | {g2[k]['excl_ambulance']['catastrophic']} |")
    for fam, title in (("mcnemar_published_family", "McNemar, published family (22 arms)"),
                       ("mcnemar_extended_family", "McNemar, family with the review arms")):
        if not out[fam]:
            continue
        sig = {r: sum(t["significant_bh"] for t in out[fam][r]) for r in READINGS}
        n = len(out[fam]["v1"])
        L += ["", f"## {title}: {n} pairs; significant after BH: v1 {sig['v1']}, "
                  f"v2_wait {sig['v2_wait']}, v2_both {sig['v2_both']}", "",
              "| Method | A | B | v1 A-B | v1 p_BH | v2_wait A-B | v2_wait p_BH |", "|---|---|---|---|---|---|---|"]
        for t1, t2 in zip(out[fam]["v1"], out[fam]["v2_wait"], strict=True):
            L.append(f"| {METHODS[t1['method']]} | {MODELS[t1['a']]} | {MODELS[t1['b']]} "
                     f"| {t1['diff']:+.3f} | {_p(t1['p_bh'])} | {t2['diff']:+.3f} | {_p(t2['p_bh'])} |")
    L += ["", "## PAL v. direct within each model (paired McNemar, BH over the six)", "",
          "| Model | v1 PAL-direct | b/c | v1 p_raw | v1 p_BH | v2_wait PAL-direct | b/c | v2_wait p_raw "
          "| v2_wait p_BH | cost ratio PAL/direct |", "|---|---|---|---|---|---|---|---|---|---|"]
    for t1, t2 in zip(out["pal_v_direct_within_model"]["v1"], out["pal_v_direct_within_model"]["v2_wait"],
                      strict=True):
        m = t1["model"]
        ratio = g1[f"{m}|pal"]["cost_usd"] / g1[f"{m}|llm_direct"]["cost_usd"]
        L.append(f"| {MODELS[m]} | {t1['diff']:+.3f} | {t1['a_right_b_wrong']}/{t1['a_wrong_b_right']} "
                 f"| {_p(t1['p_raw'])} | {_p(t1['p_bh'])} | {t2['diff']:+.3f} "
                 f"| {t2['a_right_b_wrong']}/{t2['a_wrong_b_right']} | {_p(t2['p_raw'])} "
                 f"| {_p(t2['p_bh'])} | {ratio:.2f} |")
    L += ["", "b/c = claims PAL right and direct wrong / the reverse.", "",
          f"## Fable 5.2: every pair of its methods (BH over {len(out['fable_method_pairs']['v1'])})", "",
          "| A | B | v1 A-B | b/c | v1 p_BH | v2_wait A-B | b/c | v2_wait p_BH |", "|---|---|---|---|---|---|---|---|"]
    for t1, t2 in zip(out["fable_method_pairs"]["v1"], out["fable_method_pairs"]["v2_wait"], strict=True):
        L.append(f"| {METHODS[t1['a']]} | {METHODS[t1['b']]} | {t1['diff']:+.3f} "
                 f"| {t1['a_right_b_wrong']}/{t1['a_wrong_b_right']} | {_p(t1['p_bh'])} "
                 f"| {t2['diff']:+.3f} | {t2['a_right_b_wrong']}/{t2['a_wrong_b_right']} | {_p(t2['p_bh'])} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
