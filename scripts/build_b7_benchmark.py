"""B7 step 1: the claim-understander benchmark (synthetic only).

200 cases from the B3 case generator (varied policies), seed 20261120,
repudiated cases skipped. For each:
* the bill rendered with R7's renderer (random layout of three, font of four)
  at three scan qualities (clean, scan, poor), PNG in the data checkout
  (``data/processed/b7/images/``);
* a synthetic insurer settlement letter (``bima.synth.settlement``): 40%
  clean; 60% with one or two injected wrongful deductions of the five kinds,
  each with its exact amount, so the amount still owed is known.

Committed: ``data/benchmarks/b7/cases.json`` (policy, claim, letter, image
sha256s) and ``results/b7_benchmark.json`` (composition). Every result built
on this set says "synthetic".

    BIMA_DATA_ROOT=<data checkout> python scripts/build_b7_benchmark.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import HOSPITALS  # noqa: E402
from bima.synth.cases import make_case  # noqa: E402
from bima.synth.settlement import INJECTIONS, letter_for  # noqa: E402
from r7_synthetic_bill_reading import FONTS, LAYOUTS, LEVELS, degrade, render  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
IMAGES = DATA / "data" / "processed" / "b7" / "images"
OUT = ROOT / "data" / "benchmarks" / "b7"
SEED, N = 20261120, 200
HOSPITAL_OF = {code: name for name, code in HOSPITALS}


class _Bill:
    def __init__(self, claim):
        self.claim = claim
        self.hospital = HOSPITAL_OF.get(claim.claim_id.split("-")[0], "City Hospital")
        self.gross = claim.gross_amount


def main() -> None:
    rng = random.Random(SEED)
    IMAGES.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cases, i = [], 0
    while len(cases) < N:
        case = make_case(rng, f"B7-{SEED}-{i:05d}", bill_version=1)
        i += 1
        if "repudiated" in case.stages:
            continue
        inject = [] if rng.random() < 0.4 else rng.sample(INJECTIONS, rng.choice([1, 1, 2]))
        letter = letter_for(case.spec, case.claim, rng, inject)
        layout, font = rng.choice(LAYOUTS), rng.choice(sorted(FONTS))
        clean = render(_Bill(case.claim), layout, font)
        images = {}
        for level, params in LEVELS.items():
            img = clean if level == "clean" else degrade(clean, params, rng)
            buf = io.BytesIO()
            img.save(buf, "PNG")
            name = f"{case.claim.claim_id}_{level}.png"
            (IMAGES / name).write_bytes(buf.getvalue())
            images[level] = {"file": name, "sha256": hashlib.sha256(buf.getvalue()).hexdigest()}
        cases.append({**case.to_json(), "layout": layout, "font": font, "images": images,
                      "letter": {k: (str(v) if not isinstance(v, (list, dict, bool)) else v)
                                 for k, v in letter.items()}})
    blob = json.dumps(cases, ensure_ascii=False).encode()
    (OUT / "cases.json").write_bytes(blob)
    summary = {"n": len(cases), "drawn": i, "sha256": hashlib.sha256(blob).hexdigest(),
               "clean_letters": sum(not c["letter"]["injected"] for c in cases),
               "injections": dict(Counter(x["type"] for c in cases for x in c["letter"]["injected"])),
               "layouts": dict(Counter(c["layout"] for c in cases)),
               "fonts": dict(Counter(c["font"] for c in cases)),
               "images": len(cases) * len(LEVELS), "images_dir": str(IMAGES.relative_to(DATA)),
               "synthetic": True}
    write_json(ROOT / "results" / "b7_benchmark.json", summary, script=__file__, seed=SEED)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
