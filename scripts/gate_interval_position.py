"""Examiner findings B1, B3, E6 and X1: where the correct payout sits in the gate's interval.

Recomputes, with today's code, the claims behind report section 7.4
(``results/gate_study.json``: 200 claims of the October generator, seed 11,
one policy template, 176 with a payable above 0) and records per claim the
reference payout P, the interval [p_lo, p_hi] = [B - D_hi, B - D_lo], whether
the room cap was breached, and which perturbations the gate flags. Also:

* the demo scenarios' intervals (``prototype/scenarios.json``);
* the false-alarm controls of ``results/gate_soundness.json``: how many of the
  4,000 (and 560) claims are distinct, how many policies and engine stage
  patterns they cover, and Wilson upper bounds on the distinct counts.

    python scripts/gate_interval_position.py   -> results/gate_interval_position.json

No API calls. Synthetic bills only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import statistics
import sys
import warnings
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import build_claim, build_policy  # noqa: E402
from bima.engine.claims import STAGE_ORDERS, WORDING, adjudicate, stage_order  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)

OUT = ROOT / "results" / "gate_interval_position.json"
EXEMPT = ["pharmacy", "consumables", "implant"]
PCTS = [-100, -50, -10, -1, 1, 10, 50, 100]
SWEEP_A = ([11, 404, 77, 1, 2, 3, 4], 80)
SWEEP_B = (list(range(1000, 1020)), 200)
TWO_DP = Decimal("0.01")
#: An interval no wider than this is "pinned": the gate's own rounding
#: allowance is Rs 0.50 at each end.
PINNED = Decimal("1.01")


def position_rows(claims: int = 200, seed: int = 11) -> tuple[list[dict], int]:
    """One row per payable claim of the gate study's corpus; also the repudiated count."""
    rows, zero = [], 0
    for bill in generate_corpus(claims, seed=seed, version=1):
        spec = _demo.spec_for(bill.sum_insured, exempt=EXEMPT)
        adj = adjudicate(spec, bill.claim)
        truth = adj.payable_amount
        if truth <= 0:
            zero += 1
            continue
        g = gate(spec, bill.claim, truth)
        rules = {s.rule_id for s in adj.steps}
        caught = {}
        for pct in PCTS:
            cand = (truth * Decimal(100 + pct) / Decimal(100)).quantize(TWO_DP)
            caught[pct] = gate(spec, bill.claim, cand).flagged
        rows.append({
            "claim_id": bill.claim.claim_id, "gross": bill.claim.gross_amount,
            "payable": truth, "p_lo": g.p_lo, "p_hi": g.p_hi,
            "room_breach": "room_rent_cap" in rules,
            "proportionate": "room_rent_proportionate" in rules,
            "pinned": (g.p_hi - g.p_lo) <= PINNED,
            "caught": caught, "self_flag": g.flagged,
        })
    return rows, zero


def summarise(rows: list[dict], zero: int) -> dict:
    gap = [r["payable"] - r["p_lo"] for r in rows]
    wide = [r for r in rows if not r["pinned"]]
    breach = [r for r in rows if r["room_breach"]]
    out = {
        "claims": len(rows) + zero, "payable_gt_0": len(rows), "payable_0": zero,
        "false_alarms_on_engine_answer": sum(r["self_flag"] for r in rows),
        "pinned": len(rows) - len(wide), "wide": len(wide), "room_breach": len(breach),
        "truth_minus_p_lo_rupees": {"min": str(min(gap)), "max": str(max(gap)),
                                    "equal_to_0_50": sum(g == Decimal("0.50") for g in gap),
                                    "within_rs1": sum(g <= 1 for g in gap)},
        "p_hi_minus_truth_on_wide_share_of_payable_median": round(statistics.median(
            float((r["p_hi"] - r["payable"]) / r["payable"]) for r in wide), 4) if wide else None,
        "width_share_of_bill_median_wide": round(statistics.median(
            float((r["p_hi"] - r["p_lo"]) / r["gross"]) for r in wide), 4) if wide else None,
        "width_share_of_bill_median_breach": round(statistics.median(
            float((r["p_hi"] - r["p_lo"]) / r["gross"]) for r in breach), 4) if breach else None,
        "caught": {},
    }
    for pct in PCTS:
        block = {}
        for name, sub in (("all", rows), ("wide", wide), ("room_breach", breach),
                          ("pinned", [r for r in rows if r["pinned"]])):
            k = sum(r["caught"][pct] for r in sub)
            w = wilson(len(sub) - k, len(sub)) if sub else None
            block[name] = {"n": len(sub), "caught": k,
                           "miss_rate": round((len(sub) - k) / len(sub), 4) if sub else None,
                           "miss_wilson_95": [round(w.lo, 4), round(w.hi, 4)] if w else None}
        out["caught"][str(pct)] = block
    return out


def demo_intervals() -> list[dict]:
    rows = []
    for s in json.loads((ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8")):
        spec, claim = build_policy(s["policy"]), build_claim(s["claim"])
        truth = adjudicate(spec, claim).payable_amount
        g = gate(spec, claim, truth)
        row = {"id": s["id"], "gross": str(claim.gross_amount), "payable": str(truth),
               "p_lo": str(g.p_lo), "p_hi": str(g.p_hi),
               "width_rupees": str(g.p_hi - g.p_lo),
               "width_share_of_bill": round(g.relative_width, 4)}
        if truth > 0:
            row["caught"] = {str(p): gate(spec, claim, (truth * Decimal(100 + p) / 100)
                                          .quantize(TWO_DP)).flagged for p in PCTS}
        rows.append(row)
    return rows


def _fingerprint(claim) -> str:
    body = claim.model_dump(mode="json", exclude={"claim_id"})
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def controls() -> dict:
    out = {}
    seen_all: dict[str, int] = {}
    for name, (seeds, n) in (("A_seven_seeds_x80", SWEEP_A), ("B_twenty_seeds_x200", SWEEP_B)):
        fps, sis, patterns, flagged = [], set(), Counter(), 0
        for seed in seeds:
            for bill in generate_corpus(n, seed=seed, version=1):
                spec = _demo.spec_for(bill.sum_insured, exempt=EXEMPT)
                adj = adjudicate(spec, bill.claim)
                flagged += gate(spec, bill.claim, adj.payable_amount).flagged
                fps.append(_fingerprint(bill.claim))
                sis.add(str(bill.sum_insured))
                patterns[",".join(sorted({s.rule_id.split(":")[0] for s in adj.steps})
                                  or ["repudiated"])] += 1
        distinct = len(set(fps))
        w = wilson(flagged, distinct)
        out[name] = {"claims": len(fps), "distinct_claims": distinct,
                     "false_alarms": flagged,
                     "policy_template": "one (scripts/demo_synthetic_bills.spec_for)",
                     "distinct_policies_by_sum_insured": len(sis),
                     "distinct_engine_stage_patterns": len(patterns),
                     "stage_patterns": dict(patterns.most_common()),
                     "wilson_95_upper_on_distinct": round(w.hi, 6)}
        for f in set(fps):
            seen_all[f] = seen_all.get(f, 0) + 1
    study = {_fingerprint(b.claim) for b in generate_corpus(200, seed=11, version=1)}
    a_fps = set()
    for seed in SWEEP_A[0]:
        a_fps |= {_fingerprint(b.claim) for b in generate_corpus(SWEEP_A[1], seed=seed, version=1)}
    union = len(seen_all)
    w = wilson(0, union)
    out["union_A_B"] = {"distinct_claims": union,
                        "in_both_sweeps": sum(v > 1 for v in seen_all.values()),
                        "wilson_95_upper_if_0_alarms": round(w.hi, 6)}
    out["sweep_A_overlap_with_gate_study_200"] = len(a_fps & study)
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
        rows, zero = position_rows()
        summary = summarise(rows, zero)
        study = json.loads((ROOT / "results" / "gate_study.json").read_text(encoding="utf-8"))
        match = {str(r["perturbation_pct"]): (r["caught_new"], summary["caught"][str(
            r["perturbation_pct"])]["all"]["caught"]) for r in study["perturbation"]}
        out = {
            "synthetic": True,
            "corpus": "October generator (bima.synth.bills, version 1), seed 11, 200 claims, "
                      "one policy template; the claims of report section 7.4",
            "summary": summary,
            "reproduces_gate_study_json": {
                "per_pct_file_vs_now": match,
                "all_equal": all(a == b for a, b in match.values())},
            "demo_scenarios": demo_intervals(),
            "controls": controls(),
            "per_claim": [{**{k: (str(v) if isinstance(v, Decimal) else v) for k, v in r.items()
                              if k != "caught"},
                           "caught": {str(p): c for p, c in r["caught"].items()}} for r in rows],
        }
        s = out["summary"]
        print(f"{s['claims']} claims, {s['payable_gt_0']} payable, {s['payable_0']} at 0; "
              f"pinned {s['pinned']}, wide {s['wide']}, breach {s['room_breach']}")
        print("P - p_lo (rupees):", s["truth_minus_p_lo_rupees"])
        for pct in PCTS:
            b = s["caught"][str(pct)]
            print(f"{pct:+4}%  all {b['all']['caught']}/{b['all']['n']}  wide "
                  f"{b['wide']['caught']}/{b['wide']['n']}  breach "
                  f"{b['room_breach']['caught']}/{b['room_breach']['n']}")
        print("matches gate_study.json:", out["reproduces_gate_study_json"]["all_equal"])
        for d in out["demo_scenarios"]:
            print(d)
        for k, v in out["controls"].items():
            print(k, {kk: vv for kk, vv in v.items() if kk != "stage_patterns"}
                  if isinstance(v, dict) else v)
        write_json(args.out, out, script=__file__, seed=11,
                   inputs=[ROOT / "src" / "bima" / "eval" / "gate.py",
                           ROOT / "src" / "bima" / "engine" / "claims.py",
                           ROOT / "results" / "gate_study.json",
                           ROOT / "results" / "gate_soundness.json",
                           ROOT / "prototype" / "scenarios.json"])
        print(f"-> {args.out}")


if __name__ == "__main__":
    main()
