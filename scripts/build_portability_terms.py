"""W4: read every parsed policy's portability clause into one file.

For each PolicySpec from V1 step 1, the porting window, the transferable
credits and the enhanced-sum-insured rule, each with page and quote, from the
policy's own wording (``bima.porting.terms``). No API.

    python scripts/build_portability_terms.py
        -> data/policy_specs/portability_terms.json
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.parsing.wording_spec import read_pdf  # noqa: E402
from bima.porting.terms import read_terms  # noqa: E402
from bima.runprov import write_json  # noqa: E402

RAW = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "raw" / "health_wordings"
LEDGER = ROOT / "results" / "v1_step1_parse.json"
OUT = ROOT / "data" / "policy_specs" / "portability_terms.json"


def main() -> None:
    docs = json.loads(LEDGER.read_text(encoding="utf-8"))["documents"]
    terms = {}
    for d in docs:
        if d["status"] != "parsed":
            continue
        t = read_terms(read_pdf(RAW / d["file"]))
        terms[d["spec"]] = {"insurer": d["insurer"], "file": d["file"], "url": d.get("url"),
                            **t.as_dict()}
    windows = Counter(
        (v["window"]["value"]["at_least_days"], v["window"]["value"]["not_earlier_than_days"])
        for v in terms.values() if v["window"])
    summary = {"specs": len(terms),
               "clause_found": sum(v["found"] for v in terms.values()),
               "window_stated": sum(1 for v in terms.values() if v["window"]),
               "windows": {f"{a} to {b} days": n for (a, b), n in windows.most_common()},
               "credits_listed": sum(1 for v in terms.values() if v["credits"]),
               "enhanced_si_rule_stated": sum(1 for v in terms.values()
                                              if v["enhanced_si_restarts"])}
    write_json(OUT, {"summary": summary, "terms": terms}, script=__file__, inputs=[LEDGER])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
