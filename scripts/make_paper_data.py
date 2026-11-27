"""Write the data behind every figure and results table of the working paper as CSV, from the result JSONs.

    python scripts/make_paper_data.py      ->  docs/paper/figures_data/*.csv, MANIFEST.json, README.md

Every value is read from a committed result file; nothing is typed in. MANIFEST.json records, per CSV, the
source files with their SHA-256, the git commit each source file says produced it (its ``_provenance``), the
commit this script ran at, the command and the date. README.md lists the columns and compares the two
hand-typed figure arrays in ``docs/paper/build_paper.py`` with the CSVs, so a stale figure is visible.

The October figure CSVs (B2 reliability, gate, A1 complexity, B4 ladder) stay where they are, in
``results/figures/`` (``scripts/make_paper_figures.py``, which needs ``runs/``); README.md points to them.
Spend (Table 9) is written by ``scripts/spend_reconciliation.py`` into this folder.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "paper" / "figures_data"

MODEL_NAMES = {"claude-fable-5-2": "Fable 5.2", "claude-opus-5-5": "Opus 5.5", "claude-sonnet-5-5": "Sonnet 5.5",
               "claude-sonnet-4-6": "Sonnet 4.6", "claude-haiku-5-5": "Haiku 5.5", "claude-haiku-4-5": "Haiku 4.5"}
METHOD_NAMES = {"llm_direct": "direct", "llm_cot": "cot", "llm_structured": "structured", "pal": "pal"}
FINE_TUNED_V2 = ("bert-base-uncased", "legal-bert-base-uncased", "InLegalBERT", "InLegalBERT +CNLI", "ModernBERT-large")


def load(name: str) -> dict:
    return json.loads((RES / name).read_text(encoding="utf-8"))


def r4(x):
    return None if x is None else round(float(x), 4)


def ci(pair):
    return (None, None) if not pair else (r4(pair[0]), r4(pair[1]))


def git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------- tables
# Each builder returns (rows, columns, sources, description).

def b3_ladder():
    d = load("b3_analysis.json")
    rows = []
    for key, cell in d["test"].items():
        model, method = key.split("|")
        a, ex = cell["all"], d["test_excl"][key]["all"]
        lo, hi = ci(a["ci"])
        elo, ehi = ci(ex["ci"])
        rows.append({"model": MODEL_NAMES.get(model, model), "model_id": model, "method": METHOD_NAMES[method],
                     "n": a["n"], "exact": a["exact"], "rate": r4(a["rate"]), "ci_lo": lo, "ci_hi": hi,
                     "catastrophic": a["catastrophic"], "unparsed": a["unparsed"], "errors_api": a["errors_api"],
                     "hard_rate": r4(cell["hard"]["rate"]), "n_excl_flagged": ex["n"], "rate_excl_flagged": r4(ex["rate"]),
                     "ci_excl_lo": elo, "ci_excl_hi": ehi, "thinking_tokens": a["thinking"],
                     "visible_out_tokens": a["visible_out"], "cost_usd": a["cost_usd"], "synthetic_bills": 1})
    rows.sort(key=lambda r: (-r["rate"], r["model"]))
    return (rows, list(rows[0]), ["b3_analysis.json"],
            "Figure 1. B3 exact-rupee match on the 300 synthetic test claims, run 0, default effort; Wilson 95%. "
            "`rate_excl_flagged` drops the claims the post-hoc answer-key audit flagged.")


def b3_hard_stress():
    d = load("b3_analysis.json")
    rows = []
    for key, h in d["pass3_hard"].items():
        model, method = key.split("|")
        s, t = d["stress"].get(key, {}), d["test"][key]["all"]
        lo, hi = ci(h["ci"])
        slo, shi = ci(s.get("ci"))
        rows.append({"model": MODEL_NAMES.get(model, model), "method": METHOD_NAMES[method],
                     "test_rate": r4(t["rate"]), "test_catastrophic": t["catastrophic"],
                     "hard_claims": h["claims"], "hard_right_all_3": h["right_all_3"], "hard_pass3": r4(h["pass3"]),
                     "hard_pass3_ci_lo": lo, "hard_pass3_ci_hi": hi, "hard_pass3_excl_flagged": r4(h["pass3_excl_flagged"]),
                     "hard_any_run_right": h["any_run_right"], "run_to_run_disagreements": h["run_to_run_disagreements"],
                     "stress_n": s.get("n"), "stress_exact": s.get("exact"), "stress_rate": r4(s.get("rate")),
                     "stress_ci_lo": slo, "stress_ci_hi": shi, "synthetic_bills": 1})
    rows.sort(key=lambda r: (-r["hard_pass3"], r["model"]))
    return (rows, list(rows[0]), ["b3_analysis.json"],
            "Table 2. Hard stratum (100 claims, 3 runs; pass^3 = right on all three, Wilson 95%) and stress set (100).")


def b3_effort():
    d = load("b3_analysis.json")
    rows = []
    for stage in ("m2", "m3"):
        for model, efforts in d[stage].items():
            for effort, c in efforts.items():
                lo, hi = ci(c.get("ci"))
                rows.append({"stage": stage, "model": MODEL_NAMES.get(model, model), "effort": effort,
                             "n": c.get("n"), "rate": r4(c.get("rate")), "ci_lo": lo, "ci_hi": hi,
                             "hard_rate": r4(c.get("hard_rate")), "thinking_tokens": c.get("thinking"),
                             "visible_out_tokens": c.get("visible_out"), "cost_usd": c.get("cost_usd"),
                             "synthetic_bills": 1})
    return (rows, list(rows[0]), ["b3_analysis.json"],
            "Table 3. Direct method by reasoning effort; `m2` = low vs default, `m3` = medium/high vs default "
            "(the stages of reports/B3_design.md); 300 test claims.")


def a3_by_test_set():
    leak, v2, v3 = load("a3_leakage_audit.json"), load("a3_v2.json"), load("a3_v3.json")
    rows = []

    def add(test_set, n, awards, enc_name, enc, enc_ci, pr_name, pr, pr_ci, source):
        rows.append({"test_set": test_set, "examples": n, "awards": awards, "best_encoder": enc_name,
                     "encoder_macro_f1": r4(enc), "encoder_ci_lo": enc_ci[0], "encoder_ci_hi": enc_ci[1],
                     "best_prompted": pr_name, "prompted_macro_f1": r4(pr), "prompted_ci_lo": pr_ci[0],
                     "prompted_ci_hi": pr_ci[1], "source": source})

    arms = leak["arms"]
    enc = {k: v for k, v in arms.items() if "@" not in k}
    pr = {k: v for k, v in arms.items() if "@" in k}
    for subset, label in (("full", "Phase 2 (leaky)"), ("clean", "Phase 2 clean subset")):
        e = max(enc, key=lambda k: enc[k][subset]["macro_f1"])
        p = max(pr, key=lambda k: pr[k][subset]["macro_f1"])
        add(label, enc[e][subset]["n"], leak["leakage"]["test_awards" if subset == "full" else "clean_awards"],
            e, enc[e][subset]["macro_f1"], ci(enc[e][subset].get("macro_f1_ci")),
            p, pr[p][subset]["macro_f1"], ci(pr[p][subset].get("macro_f1_ci")), "a3_leakage_audit.json")
    a = v2["arms"]
    e = max(FINE_TUNED_V2, key=lambda k: a[k]["macro_f1"])
    p = max((k for k in a if "@" in k), key=lambda k: a[k]["macro_f1"])
    add("v2 by book", v2["test"]["examples"], v2["test"]["awards"], e, a[e]["macro_f1"], ci(a[e]["macro_f1_ci"]),
        p, a[p]["macro_f1"], ci(a[p]["macro_f1_ci"]), "a3_v2.json")
    a = v3["arms"]
    ft = [k for k, v in a.items() if v["kind"] == "fine-tuned"]
    e = max(ft, key=lambda k: a[k]["macro_f1"])
    p = v3["best_prompted"]
    add("v3 by book", v3["test"]["examples"], v3["test"]["awards"], e, a[e]["macro_f1"], ci(a[e]["ci"]),
        p, a[p]["macro_f1"], ci(a[p]["ci"]), "a3_v3.json")
    h = "3_shot@claude-haiku-5-5"
    add("v3 by book (continuity arm)", v3["test"]["examples"], v3["test"]["awards"], e, a[e]["macro_f1"],
        ci(a[e]["ci"]), h, a[h]["macro_f1"], ci(a[h]["ci"]), "a3_v3.json")
    return (rows, list(rows[0]), ["a3_leakage_audit.json", "a3_v2.json", "a3_v3.json"],
            "Figure 2. Best fine-tuned encoder against the best prompted arm on each A3 health test set (macro-F1, "
            "award-clustered bootstrap 95%; empty interval = not in the source file). The last row is 3-shot Haiku "
            "5.5, the best prompted arm before the L10 Sonnet/Opus arms.")


def a3_v3_arms():
    v3 = load("a3_v3.json")
    books = v3["test"]["books"]
    rows = []
    for arm, a in v3["arms"].items():
        lo, hi = ci(a["ci"])
        row = {"arm": arm, "kind": a["kind"], "runs": a["runs"], "macro_f1": r4(a["macro_f1"]), "ci_lo": lo, "ci_hi": hi,
               "f1_entailed": r4(a["per_class_f1"]["ENTAILED"]), "f1_contradicted": r4(a["per_class_f1"]["CONTRADICTED"]),
               "f1_not_mentioned": r4(a["per_class_f1"]["NOT_MENTIONED"]), "run_or_seed_sd": r4(a.get("seed_sd")),
               "item_sd": r4(a.get("item_sd")), "pass_k": r4(a.get("pass_k")), "v2_macro_f1": r4(a.get("v2_macro_f1"))}
        for b in books:
            row["book_" + b.split("-book")[-1].removesuffix(".pdf")] = r4(a.get("by_book", {}).get(b))
        rows.append(row)
    rows.sort(key=lambda r: -r["macro_f1"])
    return (rows, list(rows[0]), ["a3_v3.json"],
            "Table 4. A3 health v3 test (794 examples, 229 awards, 5 books), every arm; " + v3["method"] + ".")


def a3_v3_comparisons():
    v3 = load("a3_v3.json")
    rows = []
    for fam, label in (("comparisons", "primary: fine-tuned - best prompted (3-shot Opus 5.5)"),
                       ("comparisons_vs_haiku55_3shot", "continuity: fine-tuned - 3-shot Haiku 5.5"),
                       ("comparisons_frontier_vs_haiku55", "secondary: Sonnet/Opus 5.5 - 3-shot Haiku 5.5")):
        for c in v3[fam]:
            lo, hi = ci(c["ci"])
            rows.append({"family": label, "a": c["a"], "b": c["b"], "diff": r4(c["diff"]), "ci_lo": lo, "ci_hi": hi,
                         "p_boot": c["p_boot"], "p_bh": c["p_bh"], "significant_bh": int(c["significant_bh"]),
                         "family_size": c["family_size"]})
    return (rows, list(rows[0]), ["a3_v3.json"],
            "A3 v3 paired differences (award-clustered bootstrap, 10,000), Benjamini-Hochberg within each family.")


def a3_v2_arms():
    v2 = load("a3_v2.json")
    books = v2["test"]["books"]
    rows = []
    for arm, a in v2["arms"].items():
        lo, hi = ci(a["macro_f1_ci"])
        m = a.get("minus_zero_shot@anthropic") or {}
        dlo, dhi = ci(m.get("ci"))
        row = {"arm": arm, "n_seeds_or_runs": a["n_seeds"], "macro_f1": r4(a["macro_f1"]), "ci_lo": lo, "ci_hi": hi,
               "minus_zero_shot_claude": r4(m.get("diff")), "minus_ci_lo": dlo, "minus_ci_hi": dhi}
        for b in books:
            row["book_" + b.split("-book")[-1].removesuffix(".pdf")] = r4(a.get("by_book", {}).get(b))
        rows.append(row)
    rows.sort(key=lambda r: -r["macro_f1"])
    return (rows, list(rows[0]), ["a3_v2.json"],
            "A3 health v2 test (351 examples, 107 awards, books 17 and 3); " + v2["method"] + ". Claude = Haiku 4.5.")


def a3_phase2_clean():
    leak = load("a3_leakage_audit.json")
    rows = []
    for arm, a in leak["arms"].items():
        lo, hi = ci(a["clean"].get("macro_f1_ci"))
        rows.append({"arm": arm, "full_n": a["full"]["n"], "full_macro_f1": r4(a["full"]["macro_f1"]),
                     "clean_n": a["clean"]["n"], "clean_macro_f1": r4(a["clean"]["macro_f1"]), "clean_ci_lo": lo,
                     "clean_ci_hi": hi, "leaked_macro_f1": r4(a.get("leaked", {}).get("macro_f1"))})
    return (rows, list(rows[0]), ["a3_leakage_audit.json"],
            "A3 Phase 2 health test: full (353, of which 212 premises are in train) and the clean 141 (39 awards).")


def b6_dispute_grounds():
    d = load("b6_dispute_evidence.json")
    rows = []
    for g in d["grounds"]:
        lo, hi = ci(g["ci"])
        rows.append({"ground": g["ground"], "complaints": g["complaints"], "decided": g["decided"],
                     "for_policyholder": g["for_policyholder"], "share_for_policyholder": r4(g["share_for_policyholder"]),
                     "ci_lo": lo, "ci_hi": hi, "settled": g["settled"], "withdrawn": g["withdrawn"], "unknown": g["unknown"],
                     "term_flags_proposed": ";".join(g.get("term_flags_proposed") or [])})
    rows.append({"ground": "(baseline: all decided health awards)", "complaints": d["health_awards"],
                 "decided": d["baseline_decided"], "for_policyholder": None,
                 "share_for_policyholder": r4(d["baseline_share_for_policyholder"]), "ci_lo": None, "ci_hi": None,
                 "settled": None, "withdrawn": None, "unknown": None, "term_flags_proposed": ""})
    return (rows, list(rows[0]), ["b6_dispute_evidence.json"],
            "Table 5. Health awards by denial ground mentioned (regex mention, not the ground relied on), share "
            "decided for the policyholder, Wilson 95%. Caveats: " + "; ".join(d["caveats"]) + ".")


def corpus():
    d = load("award_dedup.json")
    rows = []
    for f, label in (("awards.jsonl", "2003-2017 books"), ("awards_recent.jsonl", "2018-2023 books")):
        for stage in ("before", "after"):
            s = d[f][stage]
            rows.append({"file": f, "label": label, "stage": stage, "rows": s["rows"], "ids": s["ids"],
                         "distinct_texts": s["texts"], "health": s["by_line"].get("health"),
                         "life": s["by_line"].get("life"), "other": s["by_line"].get("other")})
    after = [r for r in rows if r["stage"] == "after"]
    rows.append({"file": "both", "label": "Total", "stage": "after", "rows": sum(r["rows"] for r in after),
                 "ids": sum(r["ids"] for r in after), "distinct_texts": sum(r["distinct_texts"] for r in after),
                 "health": sum(r["health"] for r in after), "life": sum(r["life"] for r in after),
                 "other": sum(r["other"] for r in after)})
    return (rows, list(rows[0]), ["award_dedup.json"],
            "Table 1. Award corpus before and after deduplication (" + d["rule"] + "). The outcome-known shares "
            "in the paper's Table 1 come from `scripts/b1_facts/counts.py`, not from a result file, and are not here.")


def b6_human_test():
    """B6 on the human test set, two annotators (lead/b6, 27 Nov): every arm, every flag."""
    d = load("b6_gold_scores.json")
    t = d["item1"]["primary/test"]
    rows = []
    for arm, a in t["arms"].items():
        for flag, v in a["flags"].items():
            plo, phi = ci(v.get("precision_ci"))
            rlo, rhi = ci(v.get("recall_ci"))
            flo, fhi = ci(v.get("f1_ci_clause") or v.get("f1_ci"))
            rows.append({"set": "primary/test", "arm": arm, "flag": flag, "clauses": v["n"],
                         "positives": v["positives"], "predicted": v["predicted"],
                         "tp": v["tp"], "fp": v["fp"], "fn": v["fn"],
                         "precision": r4(v["precision"]), "precision_ci_lo": plo, "precision_ci_hi": phi,
                         "recall": r4(v["recall"]), "recall_ci_lo": rlo, "recall_ci_hi": rhi,
                         "f1": r4(v["f1"]), "f1_ci_lo": flo, "f1_ci_hi": fhi})
    arms = t["arms"]
    return (rows, list(rows[0]), ["b6_gold_scores.json"],
            f"B6 on the human test set ({t['clauses']} clauses; gold: {d['gold']}; annotators "
            f"{' and '.join(d['annotators'])}; cut {d['cut']}). Per flag, with Wilson 95% intervals for "
            f"precision and recall and a clause bootstrap for F1. Pre-registered macro-F1 over "
            f"{', '.join(t['macro_flags'])}: shipped classifier {arms['classifier']['macro_f1']}, "
            f"Sonnet 5.5 zero-shot {arms['zeroshot_sonnet55']['macro_f1']}. Superseded one-reader macro: "
            f"{d['old_macro_f1_superseded']}.")


def b6_silver_dev():
    d = load("b6_models_silver_dev.json")
    rows = []
    for arm, v in d.items():
        if not isinstance(v, dict) or "per_flag_mean" not in v:
            continue
        row = {"arm": arm, "seeds": v["runs"], "macro_f1_mean": v["silver_dev_macro_f1_mean"],
               "macro_f1_seed_sd": v["silver_dev_macro_f1_seed_sd"]}
        for f, m in v["per_flag_mean"].items():
            row[f"f1_{f}"] = m
            row[f"sd_{f}"] = v["per_flag_sd"][f]
        row["train_minutes_total"] = v["train_minutes_total"]
        rows.append(row)
    return (rows, list(rows[0]), ["b6_models_silver_dev.json"], "B6 classifiers on silver-dev (1,311 texts). " + d["note"])


def b7_readers():
    d = load("b7_readers_v2.json")
    rows = []
    for arm, a in d["arms"].items():
        for quality, cell in [("all", a["all"])] + sorted(a.get("by_quality", {}).items()):
            def kn(name, c=cell):
                x = c.get(name) or {}
                lo, hi = ci(x.get("wilson95"))
                return x.get("k"), x.get("n"), lo, hi
            pk, pn, plo, phi = kn("payable_exact")
            lk, ln, llo, lhi = kn("bills_all_lines_found")
            w = cell.get("wrongful_deductions") or {}
            rows.append({"arm": arm, "quality": quality, "readings": cell.get("readings"), "unread": cell.get("unread"),
                         "payable_exact_k": pk, "payable_exact_n": pn, "payable_exact_ci_lo": plo, "payable_exact_ci_hi": phi,
                         "all_lines_found_k": lk, "all_lines_found_n": ln, "all_lines_ci_lo": llo, "all_lines_ci_hi": lhi,
                         "line_recall": r4(cell.get("line_recall")),
                         "wrongful_flagged_true": w.get("flagged_true"), "wrongful_flagged_false": w.get("flagged_false"),
                         "wrongful_missed": w.get("missed"), "wrongful_precision": r4(w.get("precision")),
                         "wrongful_recall": r4(w.get("recall")), "cost_usd_per_bill": cell.get("cost_usd_per_bill"),
                         "synthetic_bills": 1})
    return (rows, list(rows[0]), ["b7_readers_v2.json"],
            "B7 bill readers on 200 synthetic letters x 3 image qualities (letters v2); Wilson 95%. Before the 27 Nov "
            "OCR word-join fixes; the re-scores are in results/b7_rescore_after_wordjoin*.json.")


TABLES = {
    "fig1_b3_ladder.csv": b3_ladder,
    "fig2_a3_by_test_set.csv": a3_by_test_set,
    "tab1_corpus.csv": corpus,
    "tab2_b3_hard_stress.csv": b3_hard_stress,
    "tab3_b3_effort.csv": b3_effort,
    "tab4_a3_v3_arms.csv": a3_v3_arms,
    "tab4b_a3_v3_comparisons.csv": a3_v3_comparisons,
    "tab5_b6_dispute_grounds.csv": b6_dispute_grounds,
    "a3_v2_arms.csv": a3_v2_arms,
    "a3_phase2_full_and_clean.csv": a3_phase2_clean,
    "b6_human_test_per_flag.csv": b6_human_test,
    "b6_silver_dev.csv": b6_silver_dev,
    "b7_readers.csv": b7_readers,
}


def to_csv(rows: list[dict], cols: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="raise")
    w.writeheader()
    for r in rows:
        w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in cols})
    return buf.getvalue().encode("utf-8")


def source_info(name: str) -> dict:
    p = RES / name
    data = p.read_bytes()
    prov = json.loads(data).get("_provenance", {})
    g = prov.get("git", {})
    return {"file": f"results/{name}", "sha256": hashlib.sha256(data).hexdigest(),
            "produced_at_commit": g.get("commit"), "produced_from_dirty_tree": g.get("dirty"),
            "produced_by": prov.get("script"), "produced_utc": prov.get("utc")}


def figure_checks(tables: dict[str, list[dict]]) -> list[str]:
    """Compare build_paper.py's hand-typed figure arrays with the CSVs (3 decimals)."""
    spec = importlib.util.spec_from_file_location("build_paper", ROOT / "docs" / "paper" / "build_paper.py")
    bp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bp)
    out = []
    by = {(r["model"], r["method"]): r for r in tables["fig1_b3_ladder.csv"]}
    bad = []
    for model, method, v, lo, hi in bp.B3:
        r = by.get((model, method))
        if r is None:
            bad.append(f"{model} {method}: not in the CSV")
        elif (round(r["rate"], 3), round(r["ci_lo"], 3), round(r["ci_hi"], 3)) != (v, lo, hi):
            bad.append(f"{model} {method}: figure {v} [{lo}, {hi}], CSV {r['rate']} [{r['ci_lo']}, {r['ci_hi']}]")
    out.append("Figure 1 (`B3` in build_paper.py): " + (f"{len(bp.B3)} of {len(bp.B3)} points match" if not bad
                                                         else "differs: " + "; ".join(bad)))
    rows = tables["fig2_a3_by_test_set.csv"]
    labels = ["Phase 2 (leaky)", "Phase 2 clean subset", "v2 by book", "v3 by book"]
    bad = []
    for (_lab, enc, pr), name in zip(bp.A3, labels, strict=True):
        r = next(x for x in rows if x["test_set"] == name)
        if round(r["encoder_macro_f1"], 3) != enc:
            bad.append(f"{name} encoder: figure {enc}, CSV {r['encoder_macro_f1']} ({r['best_encoder']})")
        if round(r["prompted_macro_f1"], 3) != pr:
            bad.append(f"{name} prompted: figure {pr}, CSV {r['prompted_macro_f1']} ({r['best_prompted']})")
    out.append("Figure 2 (`A3` in build_paper.py): " + ("all 8 points match" if not bad else "differs: " + "; ".join(bad)))
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    head = git("rev-parse", "--short=12", "HEAD")
    dirty = bool(git("status", "--porcelain", "--", "results", "scripts/make_paper_data.py"))
    manifest = {"generated_by": "scripts/make_paper_data.py", "command": "python scripts/make_paper_data.py",
                "generator_commit": head, "generator_tree_dirty": dirty,
                "utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "tables": {}}
    built: dict[str, list[dict]] = {}
    readme = ["# Data behind the working paper's figures and tables", "",
              "Written by `python scripts/make_paper_data.py` from the result JSONs; do not edit by hand. "
              "`MANIFEST.json` gives, per CSV, each source file's SHA-256 and the commit that source file says "
              "produced it. Rates and F1 are rounded to 4 decimals; counts are exact. Empty cell = not in the "
              "source file. Results on synthetic bills carry `synthetic_bills = 1`.", ""]
    for name, fn in TABLES.items():
        rows, cols, sources, desc = fn()
        built[name] = rows
        (OUT / name).write_bytes(to_csv(rows, cols))
        manifest["tables"][name] = {"description": desc, "rows": len(rows), "columns": cols,
                                    "sources": [source_info(s) for s in sources]}
        readme += [f"## {name}", "", desc, "",
                   f"Rows: {len(rows)}. Columns: " + ", ".join(f"`{c}`" for c in cols) + ".", "",
                   "Source: " + ", ".join(f"`results/{s}`" for s in sources) + ".", ""]
    checks = figure_checks(built)
    manifest["figure_checks"] = checks
    readme += ["## Checks against the figures as drawn", "",
               "The two figures in `docs/paper/build_paper.py` are drawn from hand-typed arrays. Compared with the "
               "CSVs:", ""] + [f"- {c}" for c in checks] + [
        "", "## Elsewhere", "",
        "- `results/figures/` (`scripts/make_paper_figures.py`, needs `runs/`): B2 reliability bins, gate "
        "detection and interval widths, A1 accuracy by complexity, B4 ladder; see its README.",
        "- `spend_by_task.csv` (Table 9 spend): written by `scripts/spend_reconciliation.py` from the shared ledger.", ""]
    (OUT / "MANIFEST.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    (OUT / "README.md").write_bytes("\n".join(readme).encode("utf-8"))
    print(f"wrote {len(TABLES)} CSVs to {OUT}")
    print("\n".join(checks))


if __name__ == "__main__":
    sys.exit(main())
