"""C8 short: the retrieval-relevance kit cut to about 4–5 hours a person.

The full kit (``tools/b8_relevance``: 50 queries, 1,099 pairs, about 10.7 h)
stays as the optional long version. Its queries were drawn round-robin over the
19 health books, so its first 20 queries (q00–q19) are one from every book
plus one more: a stratified sample by construction. The short kit is exactly
those 20 queries with the same rankings and the same pooled top-10 of BM25,
BGE-M3 and the hybrid, so any pair judged here is also a pair of the full kit.

What the short kit can and cannot support (also on the page and in the report):

* **Can:** nDCG@10 per retriever on human grades, for 20 queries from all 19
  books; the hybrid − BM25 difference, paired by query.
* **Cannot:** narrow intervals (20 queries, not 50), per-book results, or a
  Recall@50 that means much (the pool is the three top-10s, as in the full
  kit, so recall is over the pooled relevant set only).

    BIMA_DATA_ROOT=<data> python scripts/build_b8_relevance_short_kit.py
    python scripts/import_b8_kits.py relevance_short <export_1>.csv <export_2>.csv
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
from bima.models import retrieval as R  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
FULL = ROOT / "tools" / "b8_relevance" / "kit.json"
OUT = ROOT / "tools" / "b8_relevance_short"
NQ = 20


def main() -> None:
    full = json.loads(FULL.read_text(encoding="utf-8"))
    queries = full["queries"][:NQ]
    R.AWARDS = DATA / "awards.jsonl"
    text_of = {d.award_id: d.text for d in R.load_docs()}
    items = []
    for q in queries:
        for a in q["pool"]:
            items.append({"id": f"{q['qid']}|{a}", "html":
                          f"<p class='muted'>Query {q['qid']}</p><p><b>New complaint (start of the "
                          f"award):</b></p><div class='text'>"
                          f"{html.escape(text_of[q['award_id']][:R.QUERY_CHARS])}</div>"
                          f"<p><b>Candidate past award (start):</b></p>"
                          f"<div class='text'>{html.escape(text_of[a][:900])}</div>"})
    random.Random(full["seed"]).shuffle(items)
    hours = round(len(items) * 35 / 3600, 1)
    intro = ("<p><b>How to do this.</b> Each item shows the start of a new insurance-Ombudsman "
             "complaint and the start of an older award. Decide how useful the older award would "
             "be to someone arguing the new complaint, and click a grade:</p>"
             "<ul><li><b>2</b>: same reason for refusing the claim and similar facts; directly useful.</li>"
             "<li><b>1</b>: a related reason or partly similar facts; somewhat useful.</li>"
             "<li><b>0</b>: not useful.</li></ul>"
             "<p>Work alone, without discussing items with the other person. Your answers are kept in "
             "this browser as you go; when you finish, click <b>Download my answers</b> and send the "
             f"file. {len(items)} pairs, about 30 to 40 seconds each: about <b>{hours} hours</b>, in "
             "as many sittings as you like.</p>"
             "<p class='muted'>This is the short version (20 queries, one from each of the 19 award "
             "books plus one). It supports a retriever comparison on people's grades, with wider "
             "intervals than the full 50-query kit.</p>")
    build_page(OUT / "index.html", kit="b8_relevance_short", title="Precedent relevance (short)",
               intro_html=intro, items=items,
               choices=[("2", "2: directly useful"), ("1", "1: somewhat useful"), ("0", "0: not useful")])
    kit = {"seed": full["seed"], "from": "tools/b8_relevance/kit.json (q00-q19)",
           "books_total": full["books_total"], "books_covered": len({q["book"].casefold() for q in queries}),
           "queries": queries, "retrievers": full["retrievers"], "pairs": len(items),
           "hours_estimate": hours}
    (OUT / "kit.json").write_text(json.dumps(kit, indent=1), encoding="utf-8")
    print(f"{len(queries)} queries from {kit['books_covered']} of {kit['books_total']} books; "
          f"{len(items)} pairs, about {hours} h a person")


if __name__ == "__main__":
    main()
