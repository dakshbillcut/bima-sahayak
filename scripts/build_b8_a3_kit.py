"""B8 item 1: two people label 200 A3 test examples (tools/b8_a3_labels/).

200 examples drawn at seed 20261117 from the frozen A3 health v3 test split
(``data/processed/a3_entailment_v3/test.jsonl``). Each shows the award text
(the premise exactly as models see it) and the hypothesis; the person picks
ENTAILED / CONTRADICTED / NOT_MENTIONED. **The dataset's label is not shown.**
Importer: ``scripts/import_b8_kits.py a3 a.csv b.csv`` reports Cohen's kappa
between the two people and the label error rate of the rule-built dataset
against their agreed labels.

    BIMA_DATA_ROOT=<data checkout> python scripts/build_b8_a3_kit.py
"""
from __future__ import annotations

import html
import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import build_page  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
TEST = DATA / "data" / "processed" / "a3_entailment_v3" / "test.jsonl"
OUT = ROOT / "tools" / "b8_a3_labels"
SEED, N = 20261117, 200


def main() -> None:
    rows = [json.loads(x) for x in TEST.open(encoding="utf-8")]
    sample = random.Random(SEED).sample(rows, N)
    items = [{"id": r["example_id"],
              "html": f"<p><b>Statement to test:</b> {html.escape(r['hypothesis'])}</p>"
                      f"<p class='muted'>Award text (as the models see it):</p>"
                      f"<div class='text'>{html.escape(r['premise'])}</div>"} for r in sample]
    intro = ("<p>Each item is an Insurance Ombudsman award (the part before the Ombudsman's own "
             "decision) and a statement about why the insurer refused the claim. Decide what the "
             "award text says about the statement:</p><ul>"
             "<li><b>Entailed</b>: the text says the insurer relied on this ground.</li>"
             "<li><b>Contradicted</b>: the text says the insurer did not rely on it, or relied on a "
             "different ground in a way that rules it out.</li>"
             "<li><b>Not mentioned</b>: the text does not say.</li></ul>"
             "<p>Judge only from the text shown. Work alone. <b>Time:</b> about 1.5 minutes an "
             "item, so about 5 hours for 200; two or three sittings are fine.</p>")
    build_page(OUT / "index.html", kit="b8_a3", title="A3 label check", intro_html=intro,
               items=items, choices=[("ENTAILED", "Entailed"), ("CONTRADICTED", "Contradicted"),
                                     ("NOT_MENTIONED", "Not mentioned")])
    (OUT / "kit.json").write_text(json.dumps(
        {"seed": SEED, "source": "a3_entailment_v3/test.jsonl",
         "items": [{"id": r["example_id"], "award_id": r["award_id"]} for r in sample]},
        indent=1), encoding="utf-8")
    print(f"{len(items)} items")


if __name__ == "__main__":
    main()
