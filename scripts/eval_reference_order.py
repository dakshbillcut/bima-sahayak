"""Run an evaluation with an independent reference calculator in one stage order.

    python scripts/eval_reference_order.py eval_a2_personal --order wording
    python scripts/eval_reference_order.py eval_a6_portfolio --order cap_first --out <file>

Owner decision of 28 Nov 2026: every policy uses the wording order (deductible
and co-payment on the admissible amount, then the sum-insured cap). The A2
personal-estimate and A6 portfolio evaluations check the product against
their own arithmetic, each with an ``ORDER`` setting of its own. This wrapper
sets that setting and the engine's (``stage_order``) together, so the
reference stays independent code while both sides use the same rule. Default
output: ``results/<the script's file>_v3.json`` for the wording order,
``..._cap_first.json`` otherwise. Synthetic users and households.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.engine.claims import STAGE_ORDERS, stage_order  # noqa: E402

SCRIPTS = ("eval_a2_personal", "eval_a6_portfolio")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", choices=SCRIPTS)
    ap.add_argument("--order", choices=STAGE_ORDERS, default="wording")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location(args.script, ROOT / "scripts" / f"{args.script}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.ORDER = args.order
    suffix = "_v3" if args.order == "wording" else "_cap_first"
    mod.OUT = args.out or mod.OUT.with_name(mod.OUT.stem + suffix + mod.OUT.suffix)
    sys.argv = [sys.argv[0]]
    with stage_order(args.order):
        mod.main()


if __name__ == "__main__":
    main()
