"""Plotted data for the paper's figures, as CSV, computed from files on disk.

Every row written here is recomputed from a run artefact or from the
deterministic synthetic corpus plus the engine. Nothing is typed in by hand,
and every number the README and the failure-example note quote is produced by
this script, so the prose cannot drift from the data.

Outputs (all under ``results/``):

    figures/b2_reliability.csv          B2 reliability, raw and isotonic
    figures/gate_detection.csv          gate catch rate vs mis-payment size
    figures/gate_interval_width.csv     per-claim width of the gate's interval
    figures/a1_by_complexity.csv        A1 correctness vs claim complexity (n=150)
    figures/a1_n12_by_complexity.csv    the same for the n=12 three-provider run
    figures/b4_ladder.csv               B4 verification ladder, per rung
    figures/b4_ladder_per_claim.csv     B4 per-claim correctness after each rung
    figures/README.md                   columns, sources, exact n, checks
    failure_examples.md                 qualitative failure cases, with refs

Large run outputs (``runs/``) are gitignored and may live in another checkout;
point ``BIMA_DATA_ROOT`` at it. Nothing is ever written there.

Offline, no API calls. Run:

    PYTHONPATH=src python scripts/make_paper_figures.py
    BIMA_DATA_ROOT="/path/to/main/checkout" PYTHONPATH=src python scripts/make_paper_figures.py
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.models.verification_b4 import deterministic_gate as old_gate  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
spec_for = _demo.spec_for

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", str(ROOT)))
RUNS = DATA_ROOT / "runs"
FIG = ROOT / "results" / "figures"
FAILURES = ROOT / "results" / "failure_examples.md"

SEED = 11
EXEMPT = ["pharmacy", "consumables", "implant"]
TOL = Decimal("1.00")          # EXACT_TOLERANCE in bima.models.deduction_a1
PERTURBATIONS = [-100, -50, -25, -10, -5, -1, 1, 5, 10, 25, 50, 100]
FOCUS_ARM = "lightgbm (metadata + tfidf)"

B2_FILE = RUNS / "b2" / "predictions.json"
GATE_JSON = ROOT / "results" / "gate_study.json"
A1_SCALED = RUNS / "a1_scaled" / "n150_r1_v5_google.json"
A1_SMALL = RUNS / "a1" / "results.json"
B4_FILE = RUNS / "b4_scaled" / "results.json"


def rel(p: Path) -> str:
    """Path as the README cites it: relative to whichever root holds it."""
    for base in (ROOT, DATA_ROOT):
        try:
            return p.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return p.as_posix()


def write_csv(name: str, header: list[str], rows: list[list]) -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    with open(FIG / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows)} rows")
    return len(rows)


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def fmt(x: float, nd: int = 4) -> str:
    return f"{x:.{nd}f}"


def rs(x) -> str:
    return f"Rs {Decimal(str(x)):,.2f}"


def corpus(n: int):
    """(bill, spec, adjudication) for the synthetic corpus every run used."""
    out = []
    for bill in generate_corpus(n, seed=SEED, version=1):
        spec = spec_for(bill.sum_insured, exempt=EXEMPT)
        out.append((bill, spec, adjudicate(spec, bill.claim)))
    return out


def complexity(bill, adj) -> dict:
    rules = [s.rule_id for s in adj.steps]
    return {"n_lines": len(bill.claim.lines), "n_steps": len(adj.steps),
            "proportionate": int("room_rent_proportionate" in rules),
            "room_breach": int("room_rent_cap" in rules),
            "repudiated": int(bool(adj.repudiation_grounds))}


# ================================================================ 1. B2
def ece_bins(conf: np.ndarray, hit: np.ndarray, k: int = 10):
    """Equal-mass bins, as ``bima.eval.stats.ece_equal_mass`` builds them."""
    order = np.argsort(conf, kind="stable")
    bins, ece = [], 0.0
    for i, ch in enumerate(np.array_split(order, k)):
        c, a = float(conf[ch].mean()), float(hit[ch].mean())
        ece += ch.size / conf.size * abs(c - a)
        bins.append((i, int(ch.size), c, a))
    return ece, bins


def fig_b2(notes: dict) -> None:
    d = load(B2_FILE)
    y = np.asarray(d["y_true"])
    rows, info = [], {}
    for arm in sorted(d["p_allowed"]):
        for cal, key in ((0, "p_allowed"), (1, "p_allowed_calibrated")):
            p = np.asarray(d[key][arm], dtype=float)
            pred = (p >= 0.5).astype(int)
            conf = np.where(pred == 1, p, 1 - p)
            hit = pred == y
            ece, bins = ece_bins(conf, hit)
            for b, n, c, a in bins:
                rows.append([arm, cal, b, n, fmt(c, 6), fmt(a, 6)])
            # The report's "0.8-0.9 bin" is an equal-width bin; recompute it.
            m = (conf >= 0.8) & (conf < 0.9)
            info[(arm, cal)] = {
                "ece": ece, "mean_conf": float(conf.mean()),
                "acc": float(hit.mean()), "w89_n": int(m.sum()),
                "w89_conf": float(conf[m].mean()) if m.any() else float("nan"),
                "w89_acc": float(hit[m].mean()) if m.any() else float("nan"),
                "overconf_all_bins": all(c > a for _, _, c, a in bins)}
    n = write_csv("b2_reliability.csv",
                  ["arm", "calibrated", "bin", "n", "mean_confidence", "accuracy"], rows)
    notes["b2"] = {"rows": n, "n": int(y.size), "info": info,
                   "n_docs": len(set(d["source_docs"]))}


# ================================================================ 2-3. gate
def fig_gate(notes: dict) -> None:
    cases = corpus(200)
    payable = [(b, s, a) for b, s, a in cases if a.payable_amount > 0]
    breach = {b.claim.claim_id: complexity(b, a)["room_breach"] for b, s, a in payable}
    agree = sum(1 for b, s, a in payable
                if bool(breach[b.claim.claim_id]) == bool(b.breaches_typical_room_cap))

    rows, by_pct = [], {}
    for pct in PERTURBATIONS:
        factor = Decimal(100 + pct) / Decimal(100)
        tally = defaultdict(lambda: [0, 0])          # (gate, subset) -> [n, caught]
        for b, s, a in payable:
            cand = (a.payable_amount * factor).quantize(Decimal("0.01"))
            hit_old = bool(old_gate(s, b.claim, cand))
            hit_new = gate(s, b.claim, cand).flagged
            sub = "room_breach" if breach[b.claim.claim_id] else "no_breach"
            for g, h in (("old", hit_old), ("new", hit_new)):
                for subset in ("all", sub):
                    tally[(g, subset)][0] += 1
                    tally[(g, subset)][1] += int(h)
        for g in ("old", "new"):
            for subset in ("all", "room_breach", "no_breach"):
                n, c = tally[(g, subset)]
                rows.append([pct, g, subset, n, c, fmt(c / n if n else float("nan"), 6)])
        by_pct[pct] = {g: tally[(g, "all")][1] for g in ("old", "new")}
    n_rows = write_csv("gate_detection.csv",
                       ["perturbation_pct", "gate", "subset", "n", "caught", "rate"], rows)

    # consistency with results/gate_study.json
    checks = []
    if GATE_JSON.exists():
        gs = load(GATE_JSON)
        for r in gs["perturbation"]:
            pct = r["perturbation_pct"]
            mine = by_pct.get(pct)
            ok = (mine is not None and mine["old"] == r["caught_old"]
                  and mine["new"] == r["caught_new"] and r["n"] == len(payable))
            checks.append((pct, r["caught_old"], r["caught_new"],
                           mine["old"] if mine else None,
                           mine["new"] if mine else None, ok))

    # ---- interval width per payable claim
    wrows, widths = [], []
    for b, s, a in payable:
        g = gate(s, b.claim, a.payable_amount)
        w = g.relative_width
        widths.append(w)
        wrows.append([b.claim.claim_id, f"{b.claim.gross_amount:.2f}",
                      f"{g.p_lo:.2f}", f"{g.p_hi:.2f}", f"{w:.8f}",
                      breach[b.claim.claim_id]])
    n_w = write_csv("gate_interval_width.csv",
                    ["claim_id", "gross", "p_lo", "p_hi", "relative_width",
                     "room_breach"], wrows)
    q1, med, q3 = np.percentile(widths, [25, 50, 75])
    notes["gate"] = {
        "rows": n_rows, "n_claims": len(cases), "n_payable": len(payable),
        "n_breach": sum(breach.values()), "breach_agree": agree,
        "checks": checks, "width_rows": n_w,
        "width": {"median": float(med), "q1": float(q1), "q3": float(q3),
                  "max": max(widths), "mean": statistics.mean(widths),
                  "median_breach": statistics.median(
                      [w for w, r in zip(widths, wrows, strict=True) if r[5]]) if any(r[5] for r in wrows) else None,
                  "median_nobreach": statistics.median(
                      [w for w, r in zip(widths, wrows, strict=True) if not r[5]])},
        "gs_width": load(GATE_JSON)["interval_width"] if GATE_JSON.exists() else None,
    }


# ================================================================ 4. A1
def a1_rows(results_by_method: dict, comp: dict, variant_of) -> list[list]:
    rows = []
    for key, results in results_by_method.items():
        method, _, rest = key.partition("@")
        if not rest:
            continue                                      # deterministic arm
        provider, variant = variant_of(rest)
        seen = defaultdict(int)
        for r in results:
            c = comp[r["claim_id"]]
            rep = seen[r["claim_id"]]
            seen[r["claim_id"]] += 1
            rows.append([r["claim_id"], c["n_lines"], c["n_steps"],
                         c["proportionate"], method, provider, variant, rep,
                         int(bool(r["exact"])), c["repudiated"]])
    return rows


def acc_table(rows: list[list], key_idx: int, methods: list[str]) -> dict:
    """Accuracy per (method, complexity value) from a1 rows."""
    t = defaultdict(lambda: [0, 0])
    for r in rows:
        if r[4] in methods:
            t[(r[4], r[5], r[key_idx])][0] += 1
            t[(r[4], r[5], r[key_idx])][1] += r[8]
    return dict(t)


def fig_a1(notes: dict) -> None:
    header = ["claim_id", "n_lines", "n_steps", "proportionate", "method",
              "provider", "variant", "repeat", "correct", "repudiated"]
    d = load(A1_SCALED)
    cases = corpus(d["n_claims"])
    comp = {b.claim.claim_id: complexity(b, a) for b, s, a in cases}
    res = {s["method"]: s["results"] for s in d["summaries"]
           if s["method"].endswith("#v0")}
    # exact_rate cross-check before writing anything
    checks = [(k, s["exact_rate"], sum(r["exact"] for r in s["results"]) / s["n"])
              for k, s in ((s["method"], s) for s in d["summaries"])
              if k.endswith("#v0")]
    joined = all(r["claim_id"] in comp for v in res.values() for r in v)
    rows = a1_rows(res, comp,
                   lambda rest: (rest.split("#")[0], rest.split("#")[1]))
    n = write_csv("a1_by_complexity.csv", header, rows)

    small = load(A1_SMALL)
    cases12 = corpus(small[0]["n"])
    comp12 = {b.claim.claim_id: complexity(b, a) for b, s, a in cases12}
    res12 = {s["method"]: s["results"] for s in small}
    joined12 = all(r["claim_id"] in comp12 for v in res12.values() for r in v)
    rows12 = a1_rows(res12, comp12, lambda rest: (rest, "v0"))
    n12 = write_csv("a1_n12_by_complexity.csv", header, rows12)
    checks12 = [(s["method"], s["exact_rate"],
                 sum(r["exact"] for r in s["results"]) / len(s["results"]))
                for s in small if "@" in s["method"]]

    def dist(cc, key):
        counts = defaultdict(int)
        for c in cc.values():
            counts[c[key]] += 1
        return dict(sorted(counts.items()))
    notes["a1"] = {
        "rows": n, "rows12": n12, "n_claims": d["n_claims"],
        "provider_model": d["providers"], "checks": checks, "checks12": checks12,
        "joined": joined, "joined12": joined12,
        "steps_dist": dist(comp, "n_steps"), "prop_n": sum(c["proportionate"] for c in comp.values()),
        "repud_n": sum(c["repudiated"] for c in comp.values()),
        "lines_range": (min(c["n_lines"] for c in comp.values()),
                        max(c["n_lines"] for c in comp.values()),
                        statistics.median(c["n_lines"] for c in comp.values())),
        "by_steps": acc_table(rows, 2, ["pal", "llm_cot", "llm_direct", "llm_structured"]),
        "by_prop": acc_table(rows, 3, ["pal", "llm_cot", "llm_direct", "llm_structured"]),
        "by_steps12": acc_table(rows12, 2, ["pal", "llm_cot"]),
        "providers12": sorted({r[5] for r in rows12}),
        "n_cases12": len(cases12),
    }


# ================================================================ 5. B4
def fig_b4(notes: dict) -> None:
    d = load(B4_FILE)
    rows = []
    for s in d["summaries"]:
        gen, _, rung = s["arm"].partition("/")
        rows.append([gen, rung, s["n"], s["n_draft_wrong"],
                     fmt(s["exact_before"]), fmt(s["exact_after"]), fmt(s["delta"]),
                     fmt(s["delta_lo"]), fmt(s["delta_hi"]),
                     "" if s["miss_rate"] is None else fmt(s["miss_rate"]),
                     "" if s["false_alarm_rate"] is None else fmt(s["false_alarm_rate"]),
                     fmt(s["flag_rate"]),
                     "" if s["reconciled_rate"] is None else fmt(s["reconciled_rate"])])
    n = write_csv("b4_ladder.csv",
                  ["generator", "rung", "n", "n_draft_wrong", "exact_before",
                   "exact_after", "delta", "delta_ci_lo", "delta_ci_hi",
                   "miss_rate", "false_alarm_rate", "flag_rate",
                   "reconciled_rate"], rows)

    def ok(v, t):
        return v is not None and abs(Decimal(str(v)) - Decimal(str(t))) <= TOL

    prow, recheck = [], []
    by_arm = {s["arm"]: s for s in d["summaries"]}
    for arm, recs in d["checks"].items():
        gen, _, rung = arm.partition("/")
        after = [int(ok(r["final"], r["truth"])) for r in recs]
        for r, a in zip(recs, after, strict=True):
            prow.append([r["claim_id"], gen, rung, int(ok(r["draft"], r["truth"])),
                         a, int(r["flagged"])])
        recheck.append((arm, by_arm[arm]["exact_after"], sum(after) / len(after)))
    n2 = write_csv("b4_ladder_per_claim.csv",
                   ["claim_id", "generator", "rung", "correct_before",
                    "correct_after", "flagged"], prow)
    notes["b4"] = {"rows": n, "rows_pc": n2, "n": d["n_claims"],
                   "providers": d["providers"], "recheck": recheck}


# ================================================================ failures
STRUCT_FIELDS = {
    "non_payable_deduction": "non_payable_items",
    "room_rent_excess": "room_rent_cap",
    "proportionate_deduction": "room_rent_proportionate",
    "sub_limit_deduction": "sub_limit",
    "sum_insured_cap_deduction": "sum_insured_cap",
    "deductible": "deductible",
    "copay": "co_pay",
}


def parse_json(raw: str) -> dict | None:
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def engine_amounts(adj) -> dict:
    out = defaultdict(Decimal)
    for s in adj.steps:
        out["sub_limit" if s.rule_id.startswith("sub_limit") else s.rule_id] += s.amount
    return out


def failures(notes: dict) -> None:
    out: list[str] = []
    a1 = load(A1_SCALED)
    cases = {b.claim.claim_id: (b, s, a) for b, s, a in corpus(a1["n_claims"])}
    st = next(s for s in a1["summaries"] if s["method"] == "llm_structured@google#v0")
    model = a1["providers"]["google"]

    # ---- (a) structured JSON settlement, compared field by field
    mism = defaultdict(int)
    wrong_parsed, chosen = 0, None
    for r in st["results"]:
        if r["exact"]:
            continue
        j = parse_json(r["raw"])
        if j is None:
            continue
        wrong_parsed += 1
        b, s, adj = cases[r["claim_id"]]
        eng = engine_amounts(adj)
        diffs = {}
        for f, rule in STRUCT_FIELDS.items():
            mv = Decimal(str(j.get(f, 0) or 0))
            if abs(mv - eng.get(rule, Decimal(0))) > TOL:
                diffs[f] = (mv, eng.get(rule, Decimal(0)))
                mism[f] += 1
        if (chosen is None and "proportionate_deduction" in diffs
                and diffs["proportionate_deduction"][0] == 0
                and diffs["proportionate_deduction"][1] > 0):
            chosen = (r, j, adj, b, diffs)
    out.append("# Failure examples for the qualitative section\n")
    out.append(
        "Generated by `scripts/make_paper_figures.py`; every figure below is "
        "read or recomputed from the cited file. The claims are synthetic "
        "(`bima.synth.bills.generate_corpus`, seed 11) and contain no personal "
        "data. The engine trace is `bima.engine.claims.adjudicate` with "
        "`spec_for(sum_insured, exempt=[pharmacy, consumables, implant])` from "
        "`scripts/demo_synthetic_bills.py`, the policy every run used.\n")
    out.append("## (a) A structured-JSON settlement that skips a deduction\n")
    if chosen:
        r, j, adj, b, diffs = chosen
        out.append(
            f"**Source:** `{rel(A1_SCALED)}` -> `summaries[method="
            f"\"llm_structured@google#v0\"].results[claim_id=\"{r['claim_id']}\"]` "
            f"(model `{model}`, original prompt v0).\n")
        out.append(
            f"The model returned a JSON settlement of {rs(r['predicted'])}; the "
            f"engine pays {rs(r['truth'])} (absolute error {rs(r['abs_error'])}). "
            f"Field by field against the engine's audit trail:\n")
        out.append("| Field | Model | Engine |\n|---|---:|---:|")
        eng = engine_amounts(adj)
        for f, rule in STRUCT_FIELDS.items():
            mv = Decimal(str(j.get(f, 0) or 0))
            ev = eng.get(rule, Decimal(0))
            mark = " **(differs)**" if f in diffs else ""
            out.append(f"| {f} | {rs(mv)} | {rs(ev)}{mark} |")
        out.append(f"| final_payable | {rs(j.get('final_payable'))} | "
                   f"{rs(adj.payable_amount)} |\n")
        prop = next(s for s in adj.steps if s.rule_id == "room_rent_proportionate")
        out.append(
            f"The engine's step {prop.order} is *{prop.label}* of "
            f"{rs(prop.amount)}: \"{prop.explanation}\". The model reports "
            f"`proportionate_deduction: {j.get('proportionate_deduction')}`"
            + (f" and `room_rent_excess: {j.get('room_rent_excess')}`: it did not "
               f"notice the room breached its cap at all, so both room-rent steps "
               f"are missing and the co-pay is then taken on too large a base. "
               if "room_rent_excess" in diffs else
               ": it capped the room but never scaled the associated charges. ") +
            f"Claim facts: {len(b.claim.lines)} bill lines, gross "
            f"{rs(b.claim.gross_amount)}, room {rs(b.claim.room_rate_charged)}/day "
            f"x {b.claim.length_of_stay_days} days against a 1%-of-sum-insured "
            f"entitlement on {rs(b.sum_insured)}.\n")
    else:
        out.append("No wrong structured answer that zeroes a fired proportionate "
                   "deduction was found (not found).\n")
    out.append(
        f"Across all {st['n']} v0 structured answers, {wrong_parsed} are wrong "
        f"and parse as JSON. Fields that disagree with the engine by more than "
        f"Rs 1 among those: " + ", ".join(
            f"{f} {mism[f]}" for f in STRUCT_FIELDS if mism[f]) + ".\n")
    notes["fail_a"] = {"wrong_parsed": wrong_parsed, "mism": dict(mism),
                       "chosen": chosen[0]["claim_id"] if chosen else None}

    # ---- (b) LLM judge (Claude Haiku) approving a wrong draft
    b4 = load(B4_FILE)
    b4cases = {b.claim.claim_id: (b, s, a) for b, s, a in corpus(b4["n_claims"])}
    out.append("## (b) An LLM judge approving a wrong settlement\n")
    judge_model = b4["providers"]["anthropic"]
    lines = []
    for arm in ("anthropic/llm_judge@anthropic", "google/llm_judge@anthropic"):
        recs = b4["checks"][arm]
        wrong = [r for r in recs if r["draft"] is None
                 or abs(Decimal(str(r["draft"])) - Decimal(str(r["truth"]))) > TOL]
        passed = [r for r in wrong if not r["flagged"]]
        lines.append((arm, len(recs), len(wrong), len(passed), passed, wrong))
    arm, n_all, n_wrong, n_pass, passed, wrong = lines[0]
    # Prefer a repudiated claim (engine pays 0 on admissibility grounds): the
    # error is categorical, so no tolerance argument can excuse it.
    rep = [r for r in passed
           if b4cases[r["claim_id"]][2].repudiation_grounds and r["draft"]]
    rep.sort(key=lambda r: -r["draft"])
    n_rep_wrong = sum(1 for r in wrong if b4cases[r["claim_id"]][2].repudiation_grounds)
    if rep:
        r = rep[0]
        adj = b4cases[r["claim_id"]][2]
        out.append(
            f"**Source:** `{rel(B4_FILE)}` -> `checks[\"{arm}\"]"
            f"[claim_id=\"{r['claim_id']}\"]` (generator and judge both "
            f"`{judge_model}`).\n")
        out.append(
            f"The engine repudiates this claim: \"{adj.repudiation_grounds[0]}\", "
            f"so the payable is {rs(r['truth'])}. The draft settled it at "
            f"{rs(r['draft'])}, i.e. it ignored the pre-existing-disease waiting "
            f"period. The judge returned "
            f"no flag (`flagged: false`, `reasons: []`, `checker_answer` "
            f"{rs(r['checker_answer'])}), so the final answer stayed "
            f"{rs(r['final'])}.\n")
        out.append(
            f"In this arm {n_rep_wrong} of the {n_wrong} wrong drafts are "
            f"repudiated claims paid as if admissible; the judge passed "
            f"{len(rep)} of them. The judge's own reasoning text is not stored "
            f"in the file (only the verdict-derived `flagged`/`reasons`).\n")
    else:
        out.append("No judge-approved wrong draft on a repudiated claim (not found).\n")
    notes["fail_b_rep"] = (n_rep_wrong, len(rep), rep[0]["claim_id"] if rep else None)
    for arm, n_all, n_wrong, n_pass, _, _ in lines:
        out.append(f"- `{arm}`: {n_wrong} of {n_all} drafts wrong; the judge "
                   f"passed {n_pass} of those {n_wrong}.")
    out.append("")
    notes["fail_b"] = [(a, n_all, nw, npass) for a, n_all, nw, npass, _, _ in lines]

    # ---- (c) line-item answer contradicting its own working
    out.append("## (c) A line-item answer whose total contradicts its own working\n")
    pat_allowed = re.compile(r"allowed heads sum to ([\d,\.]+) but the stated payable is ([\d,\.]+)")
    pat_bill = re.compile(r"line items bill ([\d,\.]+), the claim bills ([\d,\.]+)")

    def num(s):
        return Decimal(s.replace(",", ""))
    contra, transc, recorded_claims = [], [], defaultdict(set)
    for gen in ("anthropic", "google"):
        for r in b4["checks"][f"{gen}/lineitem_gate"]:
            for reason in r["reasons"]:
                m = pat_allowed.search(reason)
                if m:
                    contra.append((abs(num(m.group(1)) - num(m.group(2))), gen, r,
                                   num(m.group(1)), num(m.group(2))))
                m = pat_bill.search(reason)
                if m:
                    transc.append((abs(num(m.group(1)) - num(m.group(2))), gen, r,
                                   num(m.group(1)), num(m.group(2))))
                    recorded_claims[gen].add(r["claim_id"])
    contra.sort(key=lambda t: -t[0])
    target = [r for r in b4["checks"]["google/lineitem_gate"]
              if r["checker_answer"] == 41555.0]
    if target:
        r = target[0]
        out.append(
            f"**Source:** `{rel(B4_FILE)}` -> `checks[\"google/lineitem_gate\"]"
            f"[claim_id=\"{r['claim_id']}\"]` (generator `{b4['providers']['google']}`).\n")
        out.append(
            f"Report 05 cites a stated payable of Rs 41,555 against allowed heads "
            f"summing to Rs 58,525 (a Rs 16,970 contradiction). The file confirms "
            f"the stated payable: `checker_answer` = {rs(r['checker_answer'])}, "
            f"engine truth {rs(r['truth'])}. Its recorded reasons are:\n")
        for reason in r["reasons"]:
            out.append(f"- \"{reason}\"")
        out.append(
            "\nThe Rs 58,525 allowed-heads sum is **not found** in the file: "
            "`scripts/run_b4_scaled.py` stores only the first three gate "
            "violations per claim (`reasons[i][:3]`), and this claim had at "
            "least three before the reconciliation-of-total check. The Rs 16,970 "
            "figure therefore cannot be re-derived from disk (no console log of "
            "the B4 scaled run is on disk either).\n")
    else:
        out.append("The Rs 41,555 answer cited in report 05: not found.\n")
    if contra:
        g, r, a_sum, stated = contra[0][1], contra[0][2], contra[0][3], contra[0][4]
        out.append(
            f"The largest contradiction that *is* recorded: `checks[\"{g}/lineitem_gate\"]"
            f"[claim_id=\"{r['claim_id']}\"]`, \"allowed heads sum to {a_sum:,.2f} "
            f"but the stated payable is {stated:,.2f}\", a gap of "
            f"{rs(contra[0][0])} (engine truth {rs(r['truth'])}). Recorded "
            f"contradictions: {len(contra)} (anthropic "
            f"{sum(1 for c in contra if c[1] == 'anthropic')}, google "
            f"{sum(1 for c in contra if c[1] == 'google')}); a lower bound, "
            f"because of the three-reason truncation.\n")
    notes["fail_c"] = {"max_recorded": (str(contra[0][0]), contra[0][2]["claim_id"])
                       if contra else None, "n_recorded": len(contra),
                       "rs41555_found": bool(target)}

    # ---- (d) mis-transcription of the bill
    out.append("## (d) A model mis-transcribing the bill\n")
    if transc:
        transc.sort(key=lambda t: t[0])
        gaps = [t[0] for t in transc]
        med = statistics.median(gaps)
        typ = next(t for t in transc if t[0] >= med)          # first at/above median
        big = transc[-1]
        for label, t in (("A typical case (gap at the median of recorded gaps)", typ),
                         ("The largest recorded case", big)):
            b = b4cases[t[2]["claim_id"]][0]
            out.append(
                f"{label}. **Source:** `{rel(B4_FILE)}` -> `checks[\"{t[1]}/lineitem_gate\"]"
                f"[claim_id=\"{t[2]['claim_id']}\"]`, generator `{b4['providers'][t[1]]}`. "
                f"The model's per-head restatement of the bill sums to {rs(t[3])}; "
                f"the bill it was given totals {rs(t[4])} (regenerated gross "
                f"{rs(b.claim.gross_amount)}, {len(b.claim.lines)} lines): a "
                f"transcription error of {rs(t[0])} before any policy rule is applied.\n")
        for gen in ("anthropic", "google"):
            gg = [t[0] for t in transc if t[1] == gen]
            if gg:
                out.append(f"- {gen}: {len(gg)} recorded, gap {rs(min(gg))} to "
                           f"{rs(max(gg))}, median {rs(statistics.median(gg))}.")
        out.append("")
        out.append(
            f"Recorded `line items bill X, the claim bills Y` violations: "
            f"{len(transc)} (anthropic {len(recorded_claims['anthropic'])} claims, "
            f"google {len(recorded_claims['google'])} claims, of {b4['n_claims']} "
            f"each). Gap range {rs(min(gaps))} to {rs(max(gaps))}, median "
            f"{rs(statistics.median(gaps))}. Report 05 states Rs 20 to Rs 870 "
            f"\"on nearly every claim\"; the recorded range does **not** match "
            f"that statement (the recorded maximum and median both exceed Rs 870)"
            f". Counts are a lower bound because "
            f"of the same three-reason truncation.\n")
        notes["fail_d"] = {"n": len(transc), "min": str(min(gaps)), "max": str(max(gaps)),
                           "claims": {k: len(v) for k, v in recorded_claims.items()}}
    else:
        out.append("not found\n")
    b3 = RUNS / "b3"
    out.append(
        f"B3 (bill transcription from documents): "
        f"{'run directory exists, not analysed here' if b3.exists() else 'no run data on disk (`runs/b3/` does not exist)'}; "
        "the transcription evidence above comes from the B4 line-item rung only.\n")
    FAILURES.write_text("\n".join(out), encoding="utf-8")
    print(f"  {rel(FAILURES)} written")


# ================================================================ README
def readme(notes: dict) -> None:
    b2, g, a1, b4 = notes["b2"], notes["gate"], notes["a1"], notes["b4"]
    L = ["# Figure data\n",
         "Written by `scripts/make_paper_figures.py`. Every row is recomputed "
         "from the source named below; nothing is transcribed. Large inputs "
         "(`runs/`) are read from `BIMA_DATA_ROOT` (default: repo root).\n"]

    # ---- B2
    f = b2["info"][(FOCUS_ARM, 0)]
    fc = b2["info"][(FOCUS_ARM, 1)]
    L += ["## b2_reliability.csv\n",
          f"Source: `runs/b2/predictions.json` (out-of-fold predictions, n = "
          f"{b2['n']} examples from {b2['n_docs']} source documents). "
          f"Rows: {b2['rows']} = 4 arms x 2 (raw, isotonic) x 10 bins.\n",
          "Columns: `arm`; `calibrated` (0 raw `p_allowed`, 1 "
          "`p_allowed_calibrated`); `bin` (0-9, equal-mass, sorted by "
          "confidence, `np.array_split` exactly as `bima.eval.stats.ece_equal_mass`); "
          "`n`; `mean_confidence` (confidence in the predicted class, "
          "pred = p >= 0.5); `accuracy` (pred == y_true).\n",
          "ECE (10 equal-mass bins) computed from these bins:\n",
          "| Arm | Raw ECE | Isotonic ECE | mean conf | accuracy | overconfident in every raw bin |",
          "|---|---:|---:|---:|---:|---|"]
    for arm in sorted({a for a, _ in b2["info"]}):
        r, c = b2["info"][(arm, 0)], b2["info"][(arm, 1)]
        L.append(f"| {arm} | {r['ece']:.4f} | {c['ece']:.4f} | {r['mean_conf']:.4f} "
                 f"| {r['acc']:.4f} | {'yes' if r['overconf_all_bins'] else 'no'} |")
    match_raw = round(f["ece"], 4) == 0.1227
    match_cal = round(fc["ece"], 4) == 0.0719
    L += ["",
          f"Check against `reports/02_statistics.md` ({FOCUS_ARM}): raw ECE "
          f"{f['ece']:.4f} vs reported 0.1227 -> **{'match' if match_raw else 'MISMATCH'}**; "
          f"isotonic ECE {fc['ece']:.4f} vs reported 0.0719 (10 bins) -> "
          f"**{'match' if match_cal else 'MISMATCH'}**; mean confidence "
          f"{f['mean_conf']:.4f} and accuracy {f['acc']:.4f} vs reported 0.9701 "
          f"and 0.8475.",
          f"The report's \"0.8-0.9 confidence bin\" is an equal-width bin, not one "
          f"of these equal-mass bins. Recomputed: confidence in [0.8, 0.9) holds "
          f"{f['w89_n']} predictions at mean confidence {f['w89_conf']:.3f} and "
          f"accuracy {f['w89_acc']:.3f} (reported: 82, 0.849, 0.500) -> "
          f"**{'match' if (f['w89_n'] == 82 and round(f['w89_conf'], 3) == 0.849 and round(f['w89_acc'], 3) == 0.5) else 'MISMATCH'}**.\n"]

    # ---- gate
    L += ["## gate_detection.csv\n",
          f"Source: recomputed. Claims `generate_corpus(200, seed=11)` + "
          f"`spec_for(..., exempt=[pharmacy, consumables, implant])`; truth "
          f"`bima.engine.claims.adjudicate`; new gate `bima.eval.gate.gate`; old "
          f"gate `bima.models.verification_b4.deterministic_gate` (the same "
          f"import `scripts/run_gate_study.py` uses). Payable claims only: "
          f"n = {g['n_payable']} of {g['n_claims']}; {g['n_breach']} room-breach, "
          f"{g['n_payable'] - g['n_breach']} no-breach. Rows: {g['rows']} = "
          f"{len(PERTURBATIONS)} perturbations x 2 gates x 3 subsets.\n",
          "Candidate = truth x (100 + pct)/100, quantised to paise. Columns: "
          "`perturbation_pct`, `gate` (old/new), `subset` (all / room_breach / "
          "no_breach), `n`, `caught` (gate flagged the candidate), `rate`.\n",
          "`room_breach` = the engine's trace contains a `room_rent_cap` step. "
          f"It agrees with `SyntheticBill.breaches_typical_room_cap` on "
          f"{g['breach_agree']} of {g['n_payable']} payable claims.\n",
          "Check against `results/gate_study.json` (caught counts, n = 176):\n",
          "| pct | old (json) | new (json) | old (here) | new (here) | |",
          "|---:|---:|---:|---:|---:|---|"]
    for pct, jo, jn, mo, mn, ok in g["checks"]:
        L.append(f"| {pct:+d} | {jo} | {jn} | {mo} | {mn} | {'match' if ok else 'MISMATCH'} |")
    w, gw = g["width"], g["gs_width"]
    L += ["",
          "## gate_interval_width.csv\n",
          f"Source: recomputed as above. One row per payable claim, n = "
          f"{g['width_rows']}. Columns: `claim_id`, `gross`, `p_lo`, `p_hi` (the "
          f"interval `gate()` proves the payable lies in), `relative_width` = "
          f"(p_hi - p_lo)/gross, `room_breach` (0/1).\n",
          f"relative_width: median {w['median']:.3g}, IQR [{w['q1']:.3g}, "
          f"{w['q3']:.3g}], max {w['max']:.4f}, mean {w['mean']:.4f}. Median "
          f"among room-breach claims {w['median_breach']:.4f}; among no-breach "
          f"claims {w['median_nobreach']:.3g}.",
          (f"Check against `results/gate_study.json` `interval_width`: median "
           f"{gw['median']:.6g}, max {gw['max']:.6g}, mean {gw['mean']:.6g} -> "
           f"**{'match' if abs(gw['median'] - w['median']) < 1e-12 and abs(gw['max'] - w['max']) < 1e-12 and abs(gw['mean'] - w['mean']) < 1e-12 else 'MISMATCH'}**.\n")
          if gw else "",
          ]

    # ---- A1
    L += ["## a1_by_complexity.csv\n",
          f"Source: `runs/a1_scaled/n150_r1_v5_google.json`, variant v0 (original "
          f"prompt) of each method at Google (`{a1['provider_model']['google']}`); "
          f"n = {a1['n_claims']} claims x 4 methods = {a1['rows']} rows. "
          f"Complexity is recomputed from `generate_corpus(150, seed=11)` + "
          f"`spec_for` + `adjudicate`, joined on `claim_id` "
          f"({'every claim joined' if a1['joined'] else 'JOIN FAILED for some claims'}).\n",
          "**The Anthropic n = 150 per-claim records do not exist.** The headline "
          "A1 run (PAL at Anthropic, 82.3%) survives only as console output "
          "(`runs/a1_scaled/n150_r2_v1_anthropic-google.console.log`); its "
          "per-claim records were lost (silent bug 15). This figure is therefore "
          "Google-only and cannot show the Anthropic PAL/CoT comparison per claim.\n",
          "Columns: `claim_id`; `n_lines` (bill line items, including non-payable "
          "lines); `n_steps` (`len(adjudicate(...).steps)`, zero-rupee steps are "
          "dropped by the engine); `proportionate` (0/1, the trace has a "
          "`room_rent_proportionate` step); `method` (pal, llm_cot, llm_direct, "
          "llm_structured); `provider`; `variant`; `repeat` (always 0 here); "
          "`correct` (the file's `exact`, |predicted - truth| <= Rs 1); "
          "`repudiated` (0/1, engine pays 0 on admissibility grounds, n_steps = 0).\n",
          f"Corpus complexity: n_steps distribution {a1['steps_dist']}; "
          f"proportionate fired on {a1['prop_n']} of {a1['n_claims']}; repudiated "
          f"{a1['repud_n']}; n_lines min/max/median {a1['lines_range']}.\n",
          "Exact rate recomputed from the per-claim rows vs the file's own "
          "`exact_rate`: " + "; ".join(
              f"{k} {rep:.4f}/{mine:.4f} {'match' if abs(rep - mine) < 1e-12 else 'MISMATCH'}"
              for k, rep, mine in a1["checks"]) + ".\n",
          "Accuracy by n_steps (correct/n). `steps=0` are exactly the "
          "repudiated claims (engine pays 0), so that column measures whether a "
          "method applies the waiting-period exclusion at all:\n",
          "| method | " + " | ".join(f"steps={s}" for s in a1["steps_dist"]) + " |",
          "|---|" + "---:|" * len(a1["steps_dist"])]
    for m in ("pal", "llm_cot", "llm_structured", "llm_direct"):
        cells = []
        for s in a1["steps_dist"]:
            n, c = a1["by_steps"].get((m, "google", s), [0, 0])
            cells.append(f"{c}/{n}" if n else "-")
        L.append(f"| {m} | " + " | ".join(cells) + " |")
    L += ["", "Accuracy by proportionate deduction (correct/n):\n",
          "| method | proportionate=0 | proportionate=1 |", "|---|---:|---:|"]
    for m in ("pal", "llm_cot", "llm_structured", "llm_direct"):
        cells = []
        for v in (0, 1):
            n, c = a1["by_prop"].get((m, "google", v), [0, 0])
            cells.append(f"{c}/{n} ({c / n:.2f})" if n else "-")
        L.append(f"| {m} | " + " | ".join(cells) + " |")
    L += ["",
          "## a1_n12_by_complexity.csv\n",
          f"Source: `runs/a1/results.json` (n = {a1['n_cases12']} claims, 3 "
          f"repeats, providers {', '.join(a1['providers12'])}; 4 LLM methods). "
          f"Rows: {a1['rows12']}. Same columns; `variant` is always v0 and "
          f"`repeat` is the 0-based order in which a claim's record appears in "
          f"the file. Complexity from `generate_corpus(12, seed=11)` "
          f"({'every claim joined' if a1['joined12'] else 'JOIN FAILED'}). Exact "
          f"rates recomputed vs file: " + "; ".join(
              f"{k} {'match' if abs(rep - mine) < 1e-12 else f'MISMATCH {rep:.4f}/{mine:.4f}'}"
              for k, rep, mine in a1["checks12"]) + ".\n"]

    # ---- B4
    L += ["## b4_ladder.csv\n",
          f"Source: `runs/b4_scaled/results.json` `summaries` (n = {b4['n']} "
          f"claims per arm; generators {b4['providers']}). Rows: {b4['rows']} = "
          f"2 generators x 7 rungs (rung `none` is the unverified baseline; "
          f"`llm_judge@X` means judged by provider X). Columns: `generator`, "
          f"`rung`, `n`, `n_draft_wrong`, `exact_before`, `exact_after`, "
          f"`delta` (after - before), `delta_ci_lo`/`delta_ci_hi` (paired "
          f"bootstrap 95% CI, from the file's `delta_lo`/`delta_hi`), "
          f"`miss_rate` (wrong drafts not flagged / wrong drafts), "
          f"`false_alarm_rate` (right drafts flagged / right drafts), "
          f"`flag_rate`, `reconciled_rate` (line-item rung only). Copied from "
          f"the file's summaries; `exact_after` re-derived from `checks` below.\n",
          "## b4_ladder_per_claim.csv\n",
          f"Source: `runs/b4_scaled/results.json` `checks`. Rows: {b4['rows_pc']} "
          f"= 14 arms x {b4['n']} claims. Columns: `claim_id`, `generator`, "
          f"`rung`, `correct_before` (draft within Rs 1 of truth), "
          f"`correct_after` (final within Rs 1), `flagged`.\n",
          "exact_after recomputed from per-claim rows vs `summaries`: " + "; ".join(
              f"{a} {'match' if abs(rep - mine) < 1e-12 else f'MISMATCH {rep}/{mine}'}"
              for a, rep, mine in b4["recheck"]) + ".\n"]
    (FIG / "README.md").write_text("\n".join(L), encoding="utf-8")
    print("  README.md written")


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    print(f"data root: {DATA_ROOT}")
    notes: dict = {}
    fig_b2(notes)
    fig_gate(notes)
    fig_a1(notes)
    fig_b4(notes)
    failures(notes)
    readme(notes)


if __name__ == "__main__":
    main()
