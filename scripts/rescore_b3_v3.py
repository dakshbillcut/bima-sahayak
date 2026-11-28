"""B3 re-scored offline on the version-3 keys (owner decision, 28 Nov 2026).

    python scripts/rescore_b3_v3.py

No model is called. Every stored B3 answer (``runs/b3/<label>/rows.jsonl``, the
lead's copy, and the review arm ``runs/b3_review/<label>/rows.jsonl``) is
scored against every reading of ``data/benchmarks/b3/keys_v3.json``:

* ``v1``, ``v2_wait``, ``v2_both``: cap-first keys. They must reproduce the
  committed ``results/b3_rescore_medical.json`` (headline, dev pilot, every
  label) and ``results/b3_review_grid.json`` (grid and every McNemar family)
  exactly; the script stops otherwise.
* ``v3``: the wording order (deductible and co-payment on the admissible
  amount, then the sum-insured cap) with the ``v2_wait`` match. **The main
  reading from 28 Nov 2026.**
* ``v3_both``: the wording order with sub-limits matched by disease group too.

**Read v3 with care.** Every stored B3 prompt carried the cap-first order in
its system prompt ("5. cap at the balance sum insured / 6. subtract the
deductible / 7. apply co-pay to what remains", ``SYSTEM`` in
``bima.models.deduction_a1``). On the claims whose key the order moves, a
model that followed its instructions gives the v2 key and is marked wrong on
v3. ``answers_on_order_moved_claims`` counts, per claim, how many arms gave
the old key, the new key or neither, so the size of that effect is on the
record, and every headline is also given on the claims the order does not
move.

Outputs ``results/b3_rescore_v3.json`` (the B3 analysis: test, stress,
pass^3, M2/M3, the 50-pair McNemar family with Benjamini-Hochberg) and
``results/b3_review_grid_v3.json`` (the review grid, Table 7.1: every model x
method on test, run 0, default effort, the published and extended McNemar
families, PAL v. direct, the Fable 5.2 method pairs), plus
``reports/review/AV3_tables.md``. Synthetic claims throughout.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v3.json"
OUT = ROOT / "results" / "b3_rescore_v3.json"
OUT_GRID = ROOT / "results" / "b3_review_grid_v3.json"
TABLES = ROOT / "reports" / "review" / "AV3_tables.md"
OLD = ("v1", "v2_wait", "v2_both")
READINGS = ("v1", "v2_wait", "v2_both", "v3", "v3_both")
TOL = Decimal("1.00")


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _clean(x):
    return json.loads(json.dumps(x))


def order_moved(keys: dict) -> list[str]:
    return sorted(c for c, k in keys.items() if k["v3"] != k["v2_wait"] or k["v3_both"] != k["v2_both"])


def answers_on_order_moved(runs: dict[str, list[dict]], keys: dict) -> dict:
    """Per order-moved claim, what every stored answer (all runs and efforts)
    gave: the cap-first key (v2_wait), the wording key (v3), or neither."""
    out: dict = {}
    for rows in runs.values():
        for r in rows:
            k = keys[r["claim_id"]]
            if k["v3"] == k["v2_wait"]:
                continue
            pred = None if r["pred"] is None else Decimal(str(r["pred"]))
            tag = ("unparsed" if pred is None else
                   "cap_first_key" if abs(pred - Decimal(k["v2_wait"])) <= TOL else
                   "wording_key" if abs(pred - Decimal(k["v3"])) <= TOL else "other")
            cell = out.setdefault(r["claim_id"], {"v2_wait": k["v2_wait"], "v3": k["v3"],
                                                  "answers": {}, "arms_wording_key": []})
            cell["answers"][tag] = cell["answers"].get(tag, 0) + 1
            if tag == "wording_key":
                cell["arms_wording_key"].append(
                    f"{r['model']}|{r['method']}|{r['effort']}|run{r['run']}")
    total = {t: sum(c["answers"].get(t, 0) for c in out.values())
             for t in ("cap_first_key", "wording_key", "other", "unparsed")}
    return {"claims": out, "total_answers": total}


def main() -> None:
    rs = _module("rescore_b3_medical")
    an = _module("analyse_b3")
    rb3 = _module("run_b3")
    grid = _module("b3_review_grid")
    kv3 = json.loads(KEYS.read_text(encoding="utf-8"))
    keys = {cid: k for part in kv3["keys"].values() for cid, k in part.items()}
    labels = sorted(d.name for d in rs.RUNS.iterdir() if (d / "rows.jsonl").exists())
    runs_all = {lab: [json.loads(x) for x in (rs.RUNS / lab / "rows.jsonl").read_text(
        encoding="utf-8").splitlines()] for lab in labels}
    digests = {lab: {"rows": len(runs_all[lab]), "sha256": hashlib.sha256(
        (rs.RUNS / lab / "rows.jsonl").read_bytes()).hexdigest()} for lab in labels}
    flagged, ambulance = an.exclusions()
    runs = {k: v for k, v in runs_all.items() if k != "pilot"}
    moved = order_moved(keys)
    moved_test = sorted(c for c in moved if c in kv3["keys"]["test"])
    unmoved_test = frozenset(kv3["keys"]["test"]) - set(moved_test)

    # ---- (a) the B3 analysis, every reading -------------------------------
    committed = json.loads((ROOT / "results" / "b3_rescore_medical.json").read_text(encoding="utf-8"))
    out: dict = {"synthetic": True, "owner_decision_28_nov": kv3["owner_decision_28_nov"],
                 "keys": {"file": "data/benchmarks/b3/keys_v3.json",
                          "sha256": hashlib.sha256(KEYS.read_bytes()).hexdigest()},
                 "readings": kv3["readings"], "main_reading": "v3",
                 "caveat": ("Every stored B3 prompt's system prompt gave the cap-first order; a "
                            "model that followed it is marked wrong on v3 on the order-moved "
                            "claims (see answers_on_order_moved_claims and *_unmoved)."),
                 "runs": digests,
                 "order_moved_claims": {p: sorted(c for c in moved if c in kv3["keys"][p])
                                        for p in kv3["keys"]},
                 "headline": {}, "pilot_dev": {}, "per_label": {}, "reproduces": {}}
    for reading in READINGS:
        res = an.analyse(rs.keyed(runs, keys, reading), flagged, ambulance)[0]
        out["headline"][reading] = rs.headline(res)
        pilot = rs.keyed({"pilot": runs_all["pilot"]}, keys, reading)["pilot"]
        out["pilot_dev"][reading] = rb3.summarise(pilot)["cells"]
        for lab, rows in rs.keyed(runs, keys, reading).items():
            out["per_label"].setdefault(lab, {})[reading] = [
                {"model": c["model"], "effort": c["effort"], "method": c["method"],
                 "all": c["strata"]["all"]["rate"], "exact": c["strata"]["all"]["exact"],
                 "n": c["strata"]["all"]["n_rows"],
                 "pass_all_runs": c["strata"]["all"]["pass_all_runs"]}
                for c in rb3.summarise(rows)["cells"]]
    bad = [r for r in OLD if _clean(out["headline"][r]) != committed["headline"][r]
           or _clean(out["pilot_dev"][r]) != committed["pilot_dev"][r]
           or any(_clean(out["per_label"][lab][r]) != committed["per_label"][lab][r]
                  for lab in committed["per_label"])]
    if bad:
        sys.exit(f"readings {bad} do not reproduce results/b3_rescore_medical.json; stop")
    out["reproduces"]["b3_rescore_medical.json"] = list(OLD)
    # test headline on the claims the order does not move (282 of 300)
    test_rows = {lab: [r for r in rows if r["claim_id"] in unmoved_test]
                 for lab, rows in runs.items() if lab in grid.TEST_LABELS}
    out["test_unmoved_claims"] = {"claims": len(unmoved_test), "cells": {}}
    for reading in ("v2_wait", "v3"):
        cells = {}
        for _lab, rows in rs.keyed(test_rows, keys, reading).items():
            for c in rb3.summarise(rows)["cells"]:
                if c["effort"] == "default":
                    a = c["strata"]["all"]
                    cells[f"{c['model']}|{c['method']}"] = {"exact": a["exact"], "n": a["n_rows"],
                                                            "rate": a["rate"]}
        out["test_unmoved_claims"]["cells"][reading] = cells
    if out["test_unmoved_claims"]["cells"]["v2_wait"] != out["test_unmoved_claims"]["cells"]["v3"]:
        sys.exit("v2_wait and v3 differ on claims the order does not move; stop")
    out["arms_whose_test_count_moves_v2_wait_to_v3"] = sorted(
        k for k in out["headline"]["v3"]["test"]
        if out["headline"]["v3"]["test"][k]["all"]["exact"]
        != out["headline"]["v2_wait"]["test"][k]["all"]["exact"])
    review_rows = {p.parent.name: grid._rows(p) for p in sorted(grid.REVIEW.glob("*/rows.jsonl"))}
    out["answers_on_order_moved_claims"] = answers_on_order_moved({**runs, **review_rows}, keys)
    write_json(OUT, out, script=__file__,
               inputs=[KEYS, ROOT / "results" / "b3_rescore_medical.json",
                       *(rs.RUNS / lab / "rows.jsonl" for lab in labels)])

    # ---- (b) the review grid, every reading -------------------------------
    gcommitted = json.loads((ROOT / "results" / "b3_review_grid.json").read_text(encoding="utf-8"))
    tkeys = kv3["keys"]["test"]
    arms, gdig, review = grid.load_arms()
    amb = frozenset(json.loads((ROOT / "results" / "engine_rule_impact.json").read_text(
        encoding="utf-8"))["ambulance_rule_ambiguous"]["b3_test"])
    audit = json.loads((ROOT / "results" / "b3_answer_key_audit.json").read_text(encoding="utf-8"))
    aflag = frozenset(cid for cid, fl in audit["test"]["claims"].items()
                      if {"calculus", "accident_carve_out"} & set(fl))
    published = set(arms) - review
    g: dict = {"synthetic": True, "set": "test (300 claims), run 0, default effort",
               "readings": kv3["readings"], "main_reading": "v3",
               "keys_sha256": hashlib.sha256(KEYS.read_bytes()).hexdigest(),
               "inputs": gdig, "review_arms": sorted(f"{m}|{k}" for m, k in review),
               "order_moved_test_claims": moved_test,
               "grid": {}, "grid_unmoved": {}, "mcnemar_published_family": {},
               "mcnemar_extended_family": {}, "pal_v_direct_within_model": {},
               "fable_method_pairs": {}, "significant": {}, "reproduces": {}}
    for reading in READINGS:
        g["grid"][reading] = {}
        g["grid_unmoved"][reading] = {}
        for key in sorted(arms):
            c = grid.arm_cell(arms[key], tkeys, reading)
            c["excl_ambulance"] = {f: grid.arm_cell(arms[key], tkeys, reading, amb)[f]
                                   for f in ("n", "exact", "rate", "ci", "catastrophic")}
            c["excl_ambulance_and_flags"] = {
                f: grid.arm_cell(arms[key], tkeys, reading, amb | aflag)[f]
                for f in ("n", "exact", "rate", "ci")}
            g["grid"][reading][f"{key[0]}|{key[1]}"] = c
            u = grid.arm_cell(arms[key], tkeys, reading, frozenset(moved_test))
            g["grid_unmoved"][reading][f"{key[0]}|{key[1]}"] = {
                f: u[f] for f in ("n", "exact", "rate", "ci", "catastrophic")}
        g["mcnemar_published_family"][reading] = grid.mcnemar_family(arms, tkeys, reading, published)
        if review:
            g["mcnemar_extended_family"][reading] = grid.mcnemar_family(arms, tkeys, reading,
                                                                        set(arms))
        within = [{"model": m, "a": "pal", "b": "llm_direct",
                   **grid.paired(arms[(m, "pal")], arms[(m, "llm_direct")], tkeys, reading)}
                  for m in grid.MODELS if (m, "pal") in arms and (m, "llm_direct") in arms]
        g["pal_v_direct_within_model"][reading] = grid.family(within)
        fm = sorted(k for (mm, k) in arms if mm == "claude-fable-5-2")
        g["fable_method_pairs"][reading] = grid.family(
            [{"model": "claude-fable-5-2", "a": a, "b": b,
              **grid.paired(arms[("claude-fable-5-2", a)], arms[("claude-fable-5-2", b)],
                            tkeys, reading)}
             for a, b in __import__("itertools").combinations(fm, 2)])
        g["significant"][reading] = {
            fam: sum(t["significant_bh"] for t in g[fam][reading])
            for fam in ("mcnemar_published_family", "mcnemar_extended_family",
                        "pal_v_direct_within_model", "fable_method_pairs")}
        g["significant"][reading]["published_family_size"] = len(
            g["mcnemar_published_family"][reading])
        g["significant"][reading]["extended_family_size"] = len(
            g["mcnemar_extended_family"].get(reading, []))
    gbad = [(fam, r) for r in OLD
            for fam in ("grid", "mcnemar_published_family", "mcnemar_extended_family",
                        "pal_v_direct_within_model", "fable_method_pairs")
            if _clean(g[fam][r]) != gcommitted[fam][r]]
    if gbad:
        sys.exit(f"{gbad} do not reproduce results/b3_review_grid.json; stop")
    g["reproduces"]["b3_review_grid.json"] = list(OLD)
    write_json(OUT_GRID, g, script=__file__,
               inputs=[KEYS, ROOT / "results" / "b3_review_grid.json", *(ROOT / p for p in gdig)])
    TABLES.write_bytes(tables(out, g).encode("utf-8"))
    for key in g["grid"]["v3"]:
        cells = [g["grid"][r][key] for r in ("v1", "v2_wait", "v3")]
        print(f"{key:38} " + " ".join(f"{c['exact']:>4}/{c['n']} {c['rate']:.3f}" for c in cells))
    print("significant", g["significant"])
    print("answers on order-moved claims", out["answers_on_order_moved_claims"]["total_answers"])


MODEL_NAMES = {"claude-fable-5-2": "Fable 5.2", "claude-opus-5-5": "Opus 5.5",
               "claude-sonnet-5-5": "Sonnet 5.5", "claude-sonnet-4-6": "Sonnet 4.6",
               "claude-haiku-5-5": "Haiku 5.5", "claude-haiku-4-5": "Haiku 4.5"}
METHOD_NAMES = {"llm_direct": "direct", "llm_cot": "CoT", "llm_structured": "structured JSON",
                "pal": "PAL"}


def _pct(c: dict) -> str:
    return f"{c['exact']}/{c['n']} ({100 * c['rate']:.1f}%) [{100 * c['ci'][0]:.1f}, {100 * c['ci'][1]:.1f}]"


def tables(out: dict, g: dict) -> str:
    lines = ["# AV3 tables: B3 on keys_v3 (wording order), beside v1 and v2_wait",
             "",
             "Generated by `scripts/rescore_b3_v3.py` from `results/b3_review_grid_v3.json` and "
             "`results/b3_rescore_v3.json`. Synthetic claims. v3 = wording order (deductible and "
             "co-payment on the admissible amount, then the sum-insured cap) with the v2_wait "
             "match; v2_wait = cap first with the medical waiting-period match; v1 = the frozen "
             "keyword keys of the submitted report. Every stored prompt gave the cap-first order.",
             "", f"Order-moved test claims ({len(g['order_moved_test_claims'])}): "
             + ", ".join(f"`{c}`" for c in g["order_moved_test_claims"]), "",
             "## Test set, run 0, default effort (Table 7.1)", "",
             "| Model | Method | v3 exact [95% CI] | v3 catastrophic | v3 MAE (Rs) | v2_wait exact "
             "| v1 exact | v3 on the 282 unmoved claims |", "|---|---|---|---|---|---|---|---|"]
    for key, c in g["grid"]["v3"].items():
        m, meth = key.split("|")
        u = g["grid_unmoved"]["v3"][key]
        lines.append(f"| {MODEL_NAMES.get(m, m)} | {METHOD_NAMES.get(meth, meth)} | {_pct(c)} | "
                     f"{c['catastrophic']} | {c['mae_rupees']:,} | "
                     f"{g['grid']['v2_wait'][key]['exact']}/300 | {g['grid']['v1'][key]['exact']}/300 "
                     f"| {u['exact']}/{u['n']} |")
    lines += ["", "## Significant pairs after Benjamini-Hochberg", "",
              "| Family | v1 | v2_wait | v3 | v3_both |", "|---|---|---|---|---|"]
    for fam in ("mcnemar_published_family", "mcnemar_extended_family",
                "pal_v_direct_within_model", "fable_method_pairs"):
        lines.append(f"| {fam} | " + " | ".join(str(g["significant"][r][fam])
                                                for r in ("v1", "v2_wait", "v3", "v3_both")) + " |")
    lines += ["", "## Stress (hard) and pass^3 (hard stratum)", "",
              "| Arm | stress v3 | stress v2_wait | pass^3 v3 | pass^3 v2_wait |", "|---|---|---|---|---|"]
    h3, h2 = out["headline"]["v3"], out["headline"]["v2_wait"]
    for key in h3["stress"]:
        p3, p2 = h3["pass3_hard"].get(key), h2["pass3_hard"].get(key)
        lines.append(f"| {key} | {h3['stress'][key]['exact']}/{h3['stress'][key]['n']} | "
                     f"{h2['stress'][key]['exact']}/{h2['stress'][key]['n']} | "
                     + (f"{p3['right_all_3']}/{p3['claims']} | {p2['right_all_3']}/{p2['claims']} |"
                        if p3 else "- | - |"))
    t = out["answers_on_order_moved_claims"]["total_answers"]
    lines += ["", "## What the stored answers gave on the order-moved claims", "",
              f"All stored answers (every run, effort and set) on claims whose key the order "
              f"moves: cap-first key {t['cap_first_key']}, wording key {t['wording_key']}, "
              f"other {t['other']}, unparsed {t['unparsed']}.", ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
