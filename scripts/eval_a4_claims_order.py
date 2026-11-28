"""A4 text reading re-scored in either stage order (owner decision, 28 Nov 2026).

    python scripts/eval_a4_claims_order.py --order wording   -> results/a4_claims_eval_text_wording.json
    python scripts/eval_a4_claims_order.py --order cap_first --out <file>   (reproduces E5b)

Sets the order in both calculators and runs ``scripts/eval_a4_claims.py`` on the
text reading only (no images, no model):

* the reference calculator (``settle()`` in ``eval_a4_claims.py``, its own code,
  which imports nothing from the engine): its module setting ``ORDER``;
* the product path (``/api/claim/audit``, the engine): ``stage_order``.

The wrapper exists so that ``eval_a4_claims.py`` itself keeps importing nothing
from ``bima.engine`` (``tests/test_eval_a4.py``). Synthetic bills, people and
letters.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import STAGE_ORDERS, stage_order  # noqa: E402

DEFAULT_OUT = {"wording": ROOT / "results" / "a4_claims_eval_text_wording.json",
               "cap_first": ROOT / "results" / "a4_claims_eval_text_cap_first.json"}


def load():
    spec = importlib.util.spec_from_file_location("eval_a4_claims",
                                                  ROOT / "scripts" / "eval_a4_claims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", choices=STAGE_ORDERS, default="wording")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    a4 = load()
    a4.ORDER = args.order
    a4.OUT = args.out or DEFAULT_OUT[args.order]
    sys.argv = [sys.argv[0]]
    with stage_order(args.order):
        a4.main()


if __name__ == "__main__":
    main()
