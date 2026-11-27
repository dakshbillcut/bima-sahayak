"""Draw a fixed random sample of extracted PolicySpec fields for a hand check.

V1 step 1 reports field precision on a sample: each sampled value is shown
with the page and verbatim span it was read from, and a reviewer marks it
right or wrong. The sample is drawn with a fixed seed before any review, so it
cannot be chosen to flatter the extractor. The assumed sum insured is never
sampled (it is not extracted).

    python scripts/sample_spec_fields.py [--n 50] [--seed 20261014]
        -> results/v1_field_sample.json (to be labelled)
    python scripts/sample_spec_fields.py --specs data/policy_specs/wordings_b4 --seed 20261127         --out results/b4_field_sample.json      # B4, 27 Nov: the newly parsed specs
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "data" / "policy_specs" / "wordings"
TOP = ["deductible", "co_pay", "pre_hospitalisation_days", "post_hospitalisation_days",
       "cumulative_bonus_pct", "waiting_periods", "sub_limits"]
ROOM = ["normal_room", "icu", "proportionate_deduction_applies",
        "proportionate_deduction_excluded_heads"]


def pool(specs: Path = SPECS) -> list[dict]:
    items = []
    for path in sorted(specs.glob("*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        fields = [(k, spec.get(k)) for k in TOP]
        fields += [(f"room_rent.{k}", spec["room_rent"].get(k)) for k in ROOM]
        for name, fld in fields:
            if not fld or fld.get("value") in (None, []) or not fld.get("evidence"):
                continue
            # A list-valued field (waiting periods) is checked element by element.
            values = fld["value"] if isinstance(fld["value"], list) else [fld["value"]]
            for value, ev in zip(values, fld["evidence"], strict=False):
                items.append({"spec": path.name, "field": name, "value": value,
                              "page": ev["page"], "clause": ev.get("clause_id"),
                              "quote": ev["quote"]})
    return items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261014)
    ap.add_argument("--out", default="results/v1_field_sample.json")
    ap.add_argument("--specs", default=str(SPECS.relative_to(ROOT)),
                    help="spec folder (B4, 27 Nov: data/policy_specs/wordings_b4)")
    args = ap.parse_args()
    items = pool(ROOT / args.specs)
    sample = random.Random(args.seed).sample(items, min(args.n, len(items)))
    out = {"seed": args.seed, "specs": args.specs, "pool_size": len(items), "n": len(sample),
           "reviewer": None, "labels": None,
           "items": [{"id": i, **it} for i, it in enumerate(sample, 1)]}
    path = ROOT / args.out
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for it in out["items"]:
        print(f"#{it['id']} [{it['field']}] {json.dumps(it['value'])[:110]} p{it['page']}"
              f"\n    {it['spec'][:60]}\n    Q: {it['quote'][:280]}\n")
    print(f"pool {len(items)} -> {path}")


if __name__ == "__main__":
    main()
