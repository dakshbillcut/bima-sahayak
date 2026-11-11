"""B5 / R6 step 1: choose the 25 policies and write the annotation pack (tools/r6/).

Chosen **before looking at any extractor's output on them**: from the 133
parsed health documents, policy wordings only (the CIS is a summary), at seed
20261118, stratified by how many fields the V1 parser found (0-3, 4-6, 7+;
counts from the parse ledger, not the values) and spread over insurers.
Writes tools/r6/selection.json, tools/r6/ANNOTATOR_A_INSTRUCTIONS.md (for the
Claude session in the owner's Cowork app: paste it, attach the 25 PDFs) and
docs/POLICYSPEC_ANNOTATION_GUIDE.md (the field definitions).

    BIMA_DATA_ROOT=<data checkout> python scripts/build_r6_kit.py
"""
from __future__ import annotations

import ast
import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.r6 import FIELDS  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDFS = DATA / "data" / "raw" / "health_wordings"
OUT = ROOT / "tools" / "r6"
SEED, N = 20261118, 25
QUOTA = {"0-3": 8, "4-6": 9, "7+": 8}

FORMAT = """{
  "file": "<the PDF file name>",
  "fields": {
    "<field>": {"value": <value or "unknown">, "quote": "<words copied exactly from the PDF>", "page": <page number>},
    ...
  }
}"""


def guide() -> str:
    rows = "\n".join(f"| `{k}` | {t} | {d} |" for k, (t, d) in FIELDS.items())
    return f"""# PolicySpec annotation guide (R6 silver set)

For each policy wording, fill every field below **from the document alone**.
Every value must come with a **verbatim quote** (copied exactly, at least the
words that state the value) and the **page number** where the quote is. If
the document does not state a field, the value is `"unknown"`, with no quote.
Do not infer from other policies, from regulations, or from what is usual.

| Field | Type | What to record |
|---|---|---|
{rows}

Rules:
1. **Base product terms only.** If a value differs by plan or sum insured,
   record the one for the **lowest sum insured** of the base plan, and say so
   in the quote's surroundings.
2. **Optional covers and add-ons do not count** unless they are part of the base policy.
3. **Percentages** as `"N% of sum insured"`; **rupees** as `"Rs N"`; **days and months** as numbers.
4. **When two clauses disagree**, record the one in the operative section (not the definitions) and quote it.
5. **Output one JSON object per policy**, exactly in this format:

```
{FORMAT}
```

A script checks every quote against the PDF's text on the stated page.
Values whose quote is not found, or whose value is not in the quote, are
treated as unknown.
"""


def main() -> None:
    ledger = json.loads((ROOT / "results" / "v1_step1_parse.json").read_text(encoding="utf-8"))
    pool = defaultdict(list)
    for d in ledger["documents"]:
        if d["status"] != "parsed" or d["doc_type"] != "wording":
            continue
        ff = d["fields_found"]
        n = len(ast.literal_eval(ff) if isinstance(ff, str) else ff)
        pool["0-3" if n <= 3 else "4-6" if n <= 6 else "7+"].append(d)
    rng = random.Random(SEED)
    chosen = []
    for stratum, k in QUOTA.items():
        by_ins = defaultdict(list)
        for d in sorted(pool[stratum], key=lambda d: d["sha256"]):
            by_ins[d["insurer"]].append(d)
        picked = []
        while len(picked) < min(k, len(pool[stratum])):        # round-robin over insurers
            for ins in sorted(by_ins):
                if by_ins[ins] and len(picked) < k:
                    picked.append(by_ins[ins].pop(rng.randrange(len(by_ins[ins]))))
        chosen += [{"file": d["file"], "insurer": d["insurer"], "sha256": d["sha256"],
                    "uin": d.get("uin"), "pages": d.get("pages"), "stratum": stratum} for d in picked]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "selection.json").write_text(json.dumps(
        {"seed": SEED, "rule": "wordings; strata by V1 fields found (0-3, 4-6, 7+); round-robin "
                               "over insurers; chosen before any extractor output was read",
         "pool": {k: len(v) for k, v in pool.items()}, "policies": chosen}, indent=1),
        encoding="utf-8")
    (ROOT / "docs" / "POLICYSPEC_ANNOTATION_GUIDE.md").write_text(guide(), encoding="utf-8")
    (OUT / "ANNOTATOR_A_INSTRUCTIONS.md").write_text(
        "# Annotator A (Claude, in the owner's Cowork app)\n\n"
        "Attach the 25 PDFs listed below (from `data/raw/health_wordings/` in the data checkout) "
        "and paste this whole file, then the guide `docs/POLICYSPEC_ANNOTATION_GUIDE.md`. "
        "Ask for one JSON object per policy, in a single JSON list, and save the reply as "
        "`tools/r6/annotator_a.json`. Do not show it annotator B's output or any parser output.\n\n"
        + "\n".join(f"{i + 1}. `{c['file']}` ({c['insurer']})" for i, c in enumerate(chosen))
        + "\n", encoding="utf-8")
    print(f"{len(chosen)} policies; pool {dict((k, len(v)) for k, v in pool.items())}")


if __name__ == "__main__":
    main()
