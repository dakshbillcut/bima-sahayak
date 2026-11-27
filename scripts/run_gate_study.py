"""Phase 3.3: the gate's catch rate, in both directions, old against new.

The old gate enforced upper bounds only, so its catch rate below the truth was
zero at every magnitude. This measures both gates at the same perturbations so
the difference is attributable, and reports the width of the interval the new
gate can prove, per claim, so that claims it cannot constrain are visible
rather than hidden inside an aggregate.

Offline: the engine supplies the truth and the perturbation is arithmetic.
No API calls.
"""
from __future__ import annotations

import argparse
import importlib.util
import statistics
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.gate import (  # noqa: E402
    QUANTISATION_SLACK,
    deduction_interval,
    gate,
)
from bima.eval.metamorphic import run_suite  # noqa: E402
from bima.models.verification_b4 import deterministic_gate as old_gate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)
spec_for = _demo.spec_for

OUT = ROOT / "results" / "gate_study.json"
PERTURBATIONS = [-100, -50, -10, -1, 1, 10, 50, 100]


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()

    cases = []
    for bill in generate_corpus(args.claims, seed=args.seed, version=1):
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, adjudicate(spec, bill.claim).payable_amount))

    payable_cases = [(s, c, t) for s, c, t in cases if t > 0]
    print(f"{len(cases)} claims, {len(payable_cases)} with a non-zero payable\n")

    # ---- soundness first. A gate that flags a correct answer is worse than
    # no gate, because the rung then overwrites a right answer with a fallback.
    false_alarms_new = sum(1 for s, c, t in cases if gate(s, c, t).flagged)
    false_alarms_old = sum(1 for s, c, t in cases if old_gate(s, c, t))
    print(f"false alarms on the engine's own answer:  old {false_alarms_old}  "
          f"new {false_alarms_new}   (of {len(cases)})")

    # ---- interval width
    widths, exact = [], 0
    for s, c, _truth in payable_cases:
        d_lo, d_hi = deduction_interval(s, c)
        w = float((d_hi - d_lo) / c.gross_amount) if c.gross_amount else 0.0
        widths.append(w)
        # "Pinned" means the interval is no wider than the rounding allowance
        # it deliberately carries, i.e. the gate determines the payable up to
        # paise. An exact-zero test would report 0% purely because of that
        # allowance.
        if (d_hi - d_lo) <= 2 * QUANTISATION_SLACK + Decimal("0.01"):
            exact += 1
    print(f"\ninterval width as a share of the bill, over {len(widths)} claims:")
    print(f"  median {statistics.median(widths):.4f}   mean "
          f"{statistics.mean(widths):.4f}   max {max(widths):.4f}")
    print(f"  pinned to within paise: {exact}/{len(widths)} "
          f"({exact / len(widths):.0%})")
    wide = sorted(widths, reverse=True)[:max(len(widths) // 10, 1)]
    print(f"  worst decile mean width: {statistics.mean(wide):.4f}")

    # ---- catch rates
    rows = []
    print(f"\n{'perturbation':>13} {'old gate':>20} {'new gate':>20}")
    print("-" * 56)
    for pct in PERTURBATIONS:
        factor = Decimal(100 + pct) / Decimal(100)
        caught_old = caught_new = 0
        for s, c, t in payable_cases:
            candidate = (t * factor).quantize(Decimal("0.01"))
            if old_gate(s, c, candidate):
                caught_old += 1
            if gate(s, c, candidate).flagged:
                caught_new += 1
        n = len(payable_cases)
        rows.append({"perturbation_pct": pct, "n": n,
                     "caught_old": caught_old, "caught_new": caught_new,
                     "rate_old": caught_old / n, "rate_new": caught_new / n})
        print(f"{pct:>+12}% {caught_old:>9}/{n} {caught_old / n:>7.0%} "
              f"{caught_new:>9}/{n} {caught_new / n:>7.0%}")

    # ---- the blind spot, stated as one number
    neg_old = [r for r in rows if r["perturbation_pct"] < 0]
    neg_new = [r for r in rows if r["perturbation_pct"] < 0]
    print(f"\nunder-payment caught:  old "
          f"{sum(r['caught_old'] for r in neg_old)}/"
          f"{sum(r['n'] for r in neg_old)}   new "
          f"{sum(r['caught_new'] for r in neg_new)}/"
          f"{sum(r['n'] for r in neg_new)}")

    # ---- metamorphic suite over the same corpus
    print("\nmetamorphic relations against the engine:")
    suite = run_suite([(s, c) for s, c, _ in cases], seed=args.seed)
    mm = []
    for r in suite:
        rate = "n/a" if r.pass_rate is None else f"{r.pass_rate:.0%}"
        print(f"  {r.relation:<5} {r.name:<28} {r.passed:>4}/{r.checked:<4} "
              f"{rate:>5}  skipped {r.skipped}")
        mm.append({"relation": r.relation, "name": r.name,
                   "statement": r.statement, "checked": r.checked,
                   "passed": r.passed, "skipped": r.skipped,
                   "failures": [f.detail for f in r.failures[:10]]})

    write_json(OUT, {
        "n_claims": len(cases), "n_payable": len(payable_cases),
        "false_alarms": {"old": false_alarms_old, "new": false_alarms_new},
        "interval_width": {
            "median": statistics.median(widths), "mean": statistics.mean(widths),
            "max": max(widths), "pinned_within_paise": exact,
            "worst_decile_mean": statistics.mean(wide),
        },
        "perturbation": rows,
        "metamorphic": mm,
    }, script=__file__, seed=args.seed,
        inputs=[ROOT / "src" / "bima" / "engine" / "claims.py",
                ROOT / "src" / "bima" / "eval" / "gate.py"])
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
