"""B5 / R6 step 2: annotator B, a non-Anthropic model family, through the API.

Gemini 2.5 Flash through OpenRouter (ledger task ``B5_r6_annotator``), blind
to every other annotation and to the parser: it gets the guide
(docs/POLICYSPEC_ANNOTATION_GUIDE.md) and the policy's text page by page
("=== PAGE n ==="), and returns the guide's JSON. Each value is then
quote-anchored (``bima.eval.r6.anchor``) against the PDF text of its page.
Output: tools/r6/annotator_b.json (raw answers + anchoring), resumable.

    BIMA_DATA_ROOT=<data checkout> python scripts/run_r6_annotator_b.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.r6 import FIELDS, anchor  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDFS = DATA / "data" / "raw" / "health_wordings"
OUT = ROOT / "tools" / "r6" / "annotator_b.json"
MODEL = "google/gemini-2.5-flash"
SYSTEM = "You annotate Indian health insurance policy wordings exactly as instructed. Reply with JSON only."


def pages_of(pdf: Path) -> list[str]:
    import pymupdf
    with pymupdf.open(pdf) as doc:
        return [doc[i].get_text("text") for i in range(doc.page_count)]


def main() -> None:
    import bima.models.llm as llm  # noqa: F401  (client class patched below)
    from bima.llm.ledgered import ledgered_client

    sel = json.loads((ROOT / "tools" / "r6" / "selection.json").read_text(encoding="utf-8"))
    guide = (ROOT / "docs" / "POLICYSPEC_ANNOTATION_GUIDE.md").read_text(encoding="utf-8")
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    os.environ["BIMA_LEDGER_PURPOSE"] = "R6 annotator B (Gemini 2.5 Flash)"
    with ledgered_client("B5_r6_annotator", track="B")(model=MODEL) as client:
        for p in sel["policies"]:
            if p["file"] in done:
                continue
            pages = pages_of(PDFS / p["file"])
            text = "\n".join(f"=== PAGE {i + 1} ===\n{t}" for i, t in enumerate(pages))[:400_000]
            prompt = (f"{guide}\n\nPolicy file: {p['file']}\n\n{text}\n\n"
                      f"Return the JSON object for this policy, with all {len(FIELDS)} fields.")
            resp = client.complete(prompt, system=SYSTEM, max_tokens=4000, temperature=0.0,
                                   json_mode=True)
            obj = None
            m = re.search(r"\{.*\}", resp.text or "", re.S)
            if m:
                try:
                    obj = json.loads(m.group(0))
                except json.JSONDecodeError:
                    obj = None
            anchored = {}
            for f in FIELDS:
                v = ((obj or {}).get("fields") or {}).get(f) or {}
                page = v.get("page")
                page_text = pages[page - 1] if isinstance(page, int) and 0 < page <= len(pages) else ""
                ok, why = anchor(v.get("value"), v.get("quote", ""), page_text)
                anchored[f] = {**v, "anchored": ok, "why": why}
            done[p["file"]] = {"fields": anchored, "error": resp.error, "cost": resp.cost_usd,
                               "parsed": obj is not None}
            OUT.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"{p['file'][:60]}: parsed {obj is not None}, anchored "
                  f"{sum(x['anchored'] for x in anchored.values())}/{len(FIELDS)}", flush=True)


if __name__ == "__main__":
    main()
