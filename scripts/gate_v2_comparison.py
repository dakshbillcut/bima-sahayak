"""Gate v1 (with the zero-floor fix) against gate v2, side by side.

Design: ``reports/review/RB_gate_v2_design.md`` (committed before this ran).

* October corpus (the claims of report section 7.4: first generator, seed 11,
  200 claims, one policy template): scalar perturbations (G1, G2), pinned
  intervals (G4), width (G5), position of the payout (G8), and the six payout
  mutations of ``tests/test_metamorphic.py`` (a G7 equivalent).
* False alarms on the engine's own answer: the two sweeps of
  ``scripts/gate_soundness_sweep.py`` (560, 4,000), the B3 dev/test/hard sets,
  the B7 cases, and a fresh pool of 2,000 varied cases (seed 20261129).
* B4: the stored drafts of ``runs/b4_scaled/results.json`` re-checked.

    BIMA_DATA_ROOT=<checkout with runs/> python scripts/gate_v2_comparison.py
        -> results/gate_v2_comparison.json

No API calls. Synthetic bills only.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import statistics
import sys
import warnings
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import (  # noqa: E402
    CAP_FIRST,
    STAGE_ORDERS,
    WORDING,
    adjudicate,
    current_stage_order,
    stage_order,
)
from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402
from bima.synth.cases import generate_cases  # noqa: E402


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_demo = _load_script("demo_synthetic_bills")
_types = _load_script("gate_error_types")

OUT = ROOT / "results" / "gate_v2_comparison.json"
DESIGN = ROOT / "reports" / "review" / "RB_gate_v2_design.md"
EXEMPT = ["pharmacy", "consumables", "implant"]
PCTS = [-100, -50, -10, -1, 1, 10, 50, 100]
TWO_DP = Decimal("0.01")
PINNED = Decimal("1.01")
FRESH_SEED, FRESH_N = 20261129, 2000
SWEEPS = {"A_seven_seeds_x80": ([11, 404, 77, 1, 2, 3, 4], 80),
          "B_twenty_seeds_x200": (list(range(1000, 1020)), 200)}
B3_SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
           "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
RUNS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "runs" / "b4_scaled" / "results.json"
VERSIONS = (1, 2)


def _ci(k: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    w = wilson(k, n)
    return [round(w.lo, 4), round(w.hi, 4)]


def _frac(k: int, n: int) -> dict:
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "wilson_95": _ci(k, n)}


def _si(spec: PolicySpec) -> Decimal:
    return (spec.sum_insured.value.amount
            if spec.sum_insured is not None and not spec.sum_insured.is_missing else Decimal(0))


#: The payout mutations of tests/test_metamorphic.py, applied to the engine's answer.
MUTANTS = {
    "MR6_rupee_threshold": lambda p, s, c: p + 5000 if p < 200000 else p,
    "MR7_first_line_dependence": lambda p, s, c: p + (c.lines[0].amount if c.lines else 0) / 1000,
    "MR12_si_sign_error": lambda p, s, c: max(p - _si(s) / 50, Decimal(0)) if _si(s) > 0 else p,
    "MR1_overreacts_x1_5": lambda p, s, c: p * Decimal("1.5"),
    "MR3_non_payable_leak_10pct": lambda p, s, c: p + sum(
        (ln.amount for ln in c.lines if ln.is_non_payable), Decimal(0)) / 10,
    "MR10_minus_1000": lambda p, s, c: p - 1000,
}


def october(version: int) -> dict:
    rows = []
    for bill in generate_corpus(200, seed=11, version=1):
        spec = _demo.spec_for(bill.sum_insured, exempt=EXEMPT)
        truth = adjudicate(spec, bill.claim).payable_amount
        if truth <= 0:
            continue
        g = gate(spec, bill.claim, truth, version=version)
        breach = any(s.rule_id == "room_rent_cap" for s in adjudicate(spec, bill.claim).steps)
        caught = {p: gate(spec, bill.claim, (truth * Decimal(100 + p) / 100).quantize(TWO_DP),
                          version=version).flagged for p in PCTS}
        mut = {}
        for name, f in MUTANTS.items():
            wrong = Decimal(f(truth, spec, bill.claim)).quantize(TWO_DP)
            mut[name] = (abs(wrong - truth) > 1,
                         abs(wrong - truth) > 1 and gate(spec, bill.claim, wrong,
                                                         version=version).flagged)
        rows.append({"truth": truth, "gross": bill.claim.gross_amount, "p_lo": g.p_lo,
                     "p_hi": g.p_hi, "breach": breach, "self": g.flagged,
                     "caught": caught, "mut": mut})
    widths = [float((r["p_hi"] - r["p_lo"]) / r["gross"]) for r in rows]
    q1, med, q3 = statistics.quantiles(widths, n=4)[0], statistics.median(widths), \
        statistics.quantiles(widths, n=4)[2]
    breach = [r for r in rows if r["breach"]]
    out = {"payable": len(rows), "false_alarms": sum(r["self"] for r in rows),
           "pinned_within_rs1": sum((r["p_hi"] - r["p_lo"]) <= PINNED for r in rows),
           "width": {"median": round(med, 7), "q1": round(q1, 7), "q3": round(q3, 7),
                     "mean": round(statistics.mean(widths), 4), "max": round(max(widths), 4),
                     "worst_decile_mean": round(statistics.mean(
                         sorted(widths, reverse=True)[:len(widths) // 10]), 4),
                     "median_room_breach": round(statistics.median(
                         float((r["p_hi"] - r["p_lo"]) / r["gross"]) for r in breach), 4)},
           "truth_minus_p_lo_rupees_max": str(max(r["truth"] - r["p_lo"] for r in rows)),
           "p_hi_minus_truth_rupees_max": str(max(r["p_hi"] - r["truth"] for r in rows)),
           "caught": {}, "metamorphic_payout_mutants": {}}
    for p in PCTS:
        out["caught"][str(p)] = {
            "all": _frac(sum(r["caught"][p] for r in rows), len(rows)),
            "room_breach": _frac(sum(r["caught"][p] for r in breach), len(breach))}
    for name in MUTANTS:
        moved = [r for r in rows if r["mut"][name][0]]
        out["metamorphic_payout_mutants"][name] = _frac(
            sum(r["mut"][name][1] for r in moved), len(moved))
    return out


def _obj(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def _control_pairs():
    for name, (seeds, n) in SWEEPS.items():
        pairs = []
        for seed in seeds:
            for bill in generate_corpus(n, seed=seed, version=1):
                pairs.append((_demo.spec_for(bill.sum_insured, exempt=EXEMPT), bill.claim))
        yield name, pairs
    for name, rel in B3_SETS.items():
        rows = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        yield name, [(PolicySpec.model_validate(_obj(r["spec"])),
                      ClaimInput.model_validate(_obj(r["claim"]))) for r in rows]
    yield f"fresh_varied_seed{FRESH_SEED}", [
        (c.spec, c.claim) for c in generate_cases(FRESH_N, seed=FRESH_SEED)]


def controls() -> dict:
    out = {}
    for name, pairs in _control_pairs():
        block = {"claims": len(pairs)}
        for v in VERSIONS:
            kinds, ids = Counter(), []
            for spec, claim in pairs:
                g = gate(spec, claim, adjudicate(spec, claim).payable_amount, version=v)
                if g.flagged:
                    kinds[_types.check_kind(g.violations)] += 1
                    ids.append(claim.claim_id)
            block[f"v{v}"] = {**_frac(len(ids), len(pairs)), "by_check": dict(kinds),
                              "first_ids": ids[:10]}
        out[name] = block
        print(f"  controls {name}: n={len(pairs)} v1 {block['v1']['k']}  v2 {block['v2']['k']}")
    return out


def b4() -> dict:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    cases = []
    for bill in generate_corpus(data["n_claims"], seed=11, version=1):
        cases.append((_demo.spec_for(bill.sum_insured, exempt=EXEMPT), bill.claim))
    out = {"source": str(RUNS.relative_to(RUNS.parents[2])), "tolerance_inr": 1.0}
    for gen in ("anthropic", "google"):
        rows = data["checks"][f"{gen}/deterministic_gate"]
        assert [r["claim_id"] for r in rows] == [c.claim_id for _, c in cases], "case order"
        # The stored truth is the cap-first engine of the B4 run. In the wording
        # order (owner, 28 Nov 2026) it is re-keyed by the order alone: the
        # stored truth plus the difference the order makes on that claim.
        truth = [r["truth"] for r in rows]
        moved = []
        if current_stage_order() == WORDING:
            for i, (spec, claim) in enumerate(cases):
                shift = (adjudicate(spec, claim, order=WORDING).payable_amount
                         - adjudicate(spec, claim, order=CAP_FIRST).payable_amount)
                if shift:
                    truth[i] = float(Decimal(str(truth[i])) + shift)
                    moved.append(rows[i]["claim_id"])
        wrong = [i for i, r in enumerate(rows)
                 if r["draft"] is None or abs(r["draft"] - truth[i]) > 1.0]
        right = [i for i in range(len(rows)) if i not in wrong]
        block = {"stored": {"detection": _frac(sum(rows[i]["flagged"] for i in wrong), len(wrong)),
                            "false_flags": _frac(sum(rows[i]["flagged"] for i in right),
                                                 len(right))}}
        for v in VERSIONS:
            flags = []
            for (spec, claim), r in zip(cases, rows, strict=True):
                draft = None if r["draft"] is None else Decimal(str(r["draft"]))
                flags.append(gate(spec, claim, draft, version=v).flagged)
            block[f"v{v}"] = {
                "detection": _frac(sum(flags[i] for i in wrong), len(wrong)),
                "false_flags": _frac(sum(flags[i] for i in right), len(right)),
                "same_flags_as_stored": sum(f == r["flagged"] for f, r in zip(flags, rows,
                                                                            strict=True))}
        if current_stage_order() == WORDING:
            block["truth_moved_by_order"] = moved
        out[gen] = block
    return out


def main() -> None:
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--order", choices=STAGE_ORDERS, default=WORDING,
                    help="engine and gate stage order; cap_first reproduces the "
                         "files written before 28 Nov 2026")
    args = ap.parse_args()
    with stage_order(args.order):
        out = {"synthetic": True, "design": "reports/review/RB_gate_v2_design.md",
               "product_gate": "v1 (unchanged default); v2 is gate(..., version=2)",
               "october_corpus": {}, "controls": {}, "b4_stored_drafts": {}}
        for v in VERSIONS:
            out["october_corpus"][f"v{v}"] = october(v)
            o = out["october_corpus"][f"v{v}"]
            print(f"v{v} October: payable {o['payable']}, FA {o['false_alarms']}, pinned "
                  f"{o['pinned_within_rs1']}, caught " +
                  ", ".join(f"{p}:{o['caught'][p]['all']['k']}" for p in o["caught"]))
            print("   mutants", {k: f"{m['k']}/{m['n']}" for k, m in
                                 o["metamorphic_payout_mutants"].items()})
        out["controls"] = controls()
        out["b4_stored_drafts"] = b4()
        for gen, b in out["b4_stored_drafts"].items():
            if isinstance(b, dict):
                print(gen, {k: (v["detection"]["k"], v["detection"]["n"], v["false_flags"]["k"],
                                v["false_flags"]["n"]) for k, v in b.items()
                           if isinstance(v, dict)})
        write_json(args.out, out, script=__file__, seed=11,
                   inputs=[DESIGN, ROOT / "src" / "bima" / "eval" / "gate.py",
                           ROOT / "src" / "bima" / "engine" / "claims.py",
                           ROOT / "src" / "bima" / "engine" / "disease_synonyms.py", RUNS]
                   + [ROOT / p for p in B3_SETS.values()])
        print(f"-> {args.out}")


if __name__ == "__main__":
    main()
