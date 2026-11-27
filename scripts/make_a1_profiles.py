"""Write the 100 synthetic A1 advisor profiles (step 5) with their hash.

    python scripts/make_a1_profiles.py

The profiles come from ``bima.advisor.evalkit.synthetic_profiles`` (seed
fixed there). Committed before any evaluation runs on them, so the set cannot
be changed after seeing results. Synthetic households, no personal data.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.advisor.evalkit import SEED, synthetic_profiles  # noqa: E402
from bima.runprov import stamp  # noqa: E402

OUT = ROOT / "data" / "benchmarks" / "a1_profiles.json"


def main() -> None:
    profiles = synthetic_profiles()
    canon = json.dumps(profiles, sort_keys=True, ensure_ascii=False).encode("utf-8")
    body = {"synthetic": True, "seed": SEED, "n": len(profiles),
            "sha256_of_profiles": hashlib.sha256(canon).hexdigest(),
            "profiles": profiles, "_provenance": stamp(script=__file__, seed=SEED)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                    .encode("utf-8"))
    print(OUT.relative_to(ROOT), body["sha256_of_profiles"])


if __name__ == "__main__":
    main()
