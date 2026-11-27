"""What a parser change does to the engine's answers, cause by cause.

Compares two directories of PolicySpecs (old, new) on a fixed basket of
synthetic claims and, separately, on each changed field alone, so a report can
say which change moved which payouts. Used for the 16 Nov parser fixes
(bonus rate split; Excl02 disease lists).

    python scripts/measure_spec_change.py OLD_DIR NEW_DIR [--claims 200 --seed 11]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.engine.claims import adjudicate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402


def load(path: Path) -> PolicySpec:
    return PolicySpec.model_validate_json(path.read_text(encoding="utf-8"))


def outcome(spec: PolicySpec, claim) -> tuple[str, bool]:
    adj = adjudicate(spec, claim)
    return str(adj.payable_amount), bool(adj.repudiation_grounds)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--claims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", default=str(ROOT / "results" / "spec_change_16nov.json"))
    args = ap.parse_args()
    basket = [b.claim for b in generate_corpus(args.claims, seed=args.seed, version=1)]
    old_dir, new_dir = Path(args.old), Path(args.new)
    counts = Counter()
    per_spec = {}
    for path in sorted(new_dir.glob("*.json")):
        old, new = load(old_dir / path.name), load(path)
        bonus_only = old.model_copy(update={"cumulative_bonus_pct": new.cumulative_bonus_pct})
        list_only = old.model_copy(update={"waiting_periods": new.waiting_periods})
        changed = Counter()
        for claim in basket:
            o = outcome(old, claim)
            changed["any"] += outcome(new, claim) != o
            changed["bonus"] += outcome(bonus_only, claim) != o
            changed["disease_list"] += outcome(list_only, claim) != o
            changed["repudiated_now"] += outcome(new, claim)[1] and not o[1]
        if changed["any"]:
            per_spec[path.name] = dict(changed)
        counts["specs"] += 1
        counts["specs_changed"] += bool(changed["any"])
        counts["specs_changed_by_bonus"] += bool(changed["bonus"])
        counts["specs_changed_by_list"] += bool(changed["disease_list"])
        for k, v in changed.items():
            counts[f"claims_{k}"] += v
    out = {"basket": f"generate_corpus({args.claims}, seed={args.seed})",
           "pairs": counts["specs"] * len(basket), "counts": dict(counts), "per_spec": per_spec}
    write_json(Path(args.out), out, script=__file__)
    print(json.dumps(out["counts"], indent=1))


if __name__ == "__main__":
    main()
