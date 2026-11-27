"""B3: build the frozen dev / test / hard-stress claim sets (reports/B3_design.md).

Each set is drawn from its own seeded pool, taking cases in generation order
until every stratum quota fills. Output: ``data/benchmarks/b3/{dev,test,hard}.json``
(policy, claim, engine answer, stages, stratum per case) and
``results/b3_sets.json`` (hashes, composition), written before any model sees them.

    python scripts/build_b3_sets.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402
from bima.synth.cases import interacting_rules, make_case  # noqa: E402

OUT = ROOT / "data" / "benchmarks" / "b3"
SETS = {
    "test": (20261111, {"easy": 100, "medium": 100, "hard": 100}),
    "dev": (20261112, {"easy": 20, "medium": 20, "hard": 20}),
    "hard": (20261113, {"stress": 100}),
}
MAX_REPUDIATED_IN_EASY = 0.25
POOL_LIMIT = 40_000


def draw(seed: int, quota: dict[str, int]) -> list:
    import random
    rng = random.Random(seed)
    got: dict[str, list] = {k: [] for k in quota}
    repudiated = 0
    for i in range(POOL_LIMIT):
        case = make_case(rng, f"B3-{seed}-{i:05d}", bill_version=1)
        key = "stress" if "stress" in quota else case.stratum
        if key == "stress" and ("repudiated" in case.stages or interacting_rules(case.stages) < 4):
            continue
        if len(got[key]) >= quota[key]:
            continue
        if key == "easy" and "repudiated" in case.stages:
            if repudiated >= MAX_REPUDIATED_IN_EASY * quota["easy"]:
                continue
            repudiated += 1
        got[key].append(case)
        if all(len(got[k]) >= quota[k] for k in quota):
            return [c for k in quota for c in got[k]], i + 1
    sys.exit(f"pool of {POOL_LIMIT} did not fill {quota}: { {k: len(v) for k, v in got.items()} }")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest, seen = {}, set()
    for name, (seed, quota) in SETS.items():
        cases, pool = draw(seed, quota)
        fps = [c.fingerprint for c in cases]
        if seen & set(fps) or len(set(fps)) != len(fps):
            sys.exit(f"duplicate case across or within sets: {name}")
        seen |= set(fps)
        blob = json.dumps([c.to_json() for c in cases], indent=1, ensure_ascii=False).encode()
        (OUT / f"{name}.json").write_bytes(blob)
        manifest[name] = {
            "seed": seed, "n": len(cases), "pool_drawn": pool, "quota": quota,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "strata": dict(Counter(c.stratum for c in cases)),
            "interacting_rules": dict(sorted(Counter(interacting_rules(c.stages)
                                                     for c in cases).items())),
            "repudiated": sum("repudiated" in c.stages for c in cases),
            "stages": dict(Counter(s for c in cases for s in c.stages)),
            "icu_claims": sum(c.claim.icu_days > 0 for c in cases),
        }
        print(name, json.dumps(manifest[name]))
    write_json(ROOT / "results" / "b3_sets.json",
               {"sets": manifest, "design": "reports/B3_design.md",
                "frozen": "written before any model saw any set"}, script=__file__)


if __name__ == "__main__":
    main()
