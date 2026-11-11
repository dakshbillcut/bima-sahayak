"""B8 item 3: human relevance judgements for B1 precedent retrieval (tools/b8_relevance/).

50 queries from the deduplicated health awards, round-robin over source books
(every book contributes before any contributes twice; the health corpus has
fewer than the 30 books the plan asks for, so all of them are used), seed
20261119. Each query's ranking excludes awards from its own book, as B1 did.
BM25, BGE-M3 (CPU) and their RRF fusion each rank the corpus; the top 10 of
each are pooled and shown to two people, who grade each (query, award) pair
0 / 1 / 2. The top 50 of each retriever is stored for Recall@50 (over the
pooled relevant set). Importer: ``scripts/import_b8_kits.py relevance``.

    CUDA_VISIBLE_DEVICES= BIMA_DATA_ROOT=<data> python scripts/build_b8_relevance_kit.py
"""
from __future__ import annotations

import html
import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import build_page  # noqa: E402
from bima.models import retrieval as R  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OUT = ROOT / "tools" / "b8_relevance"
SEED, NQ = 20261119, 50


def main() -> None:
    R.AWARDS = DATA / "awards.jsonl"
    docs = R.load_docs()
    by_book = defaultdict(list)
    for i, d in enumerate(docs):
        by_book[d.source_doc.casefold()].append(i)
    rng = random.Random(SEED)
    books = sorted(by_book)
    for b in books:
        rng.shuffle(by_book[b])
    queries, k = [], 0
    while len(queries) < NQ:
        for b in books:
            if k < len(by_book[b]) and len(queries) < NQ:
                queries.append(by_book[b][k])
        k += 1
    q_docs = [docs[i] for i in queries]
    bm25, _, _ = R.run_bm25(q_docs, docs)
    dense, _, _ = R.run_dense(q_docs, docs)
    fused = R.reciprocal_rank_fusion([bm25, dense])
    kit = {"seed": SEED, "books_total": len(books), "queries": [], "retrievers": ["BM25", "BGE-M3", "hybrid"]}
    items = []
    for qi, (qidx, rb, rd, rf) in enumerate(zip(queries, bm25, dense, fused, strict=True)):
        q = docs[qidx]
        own = q.source_doc.casefold()

        def clean(rank, own=own, qidx=qidx):
            return [docs[j].award_id for j in rank
                    if j != qidx and docs[j].source_doc.casefold() != own][:50]

        ranked = {"BM25": clean(rb), "BGE-M3": clean(rd), "hybrid": clean(rf)}
        pool = sorted({a for r in ranked.values() for a in r[:10]})
        qid = f"q{qi:02d}"
        kit["queries"].append({"qid": qid, "award_id": q.award_id, "book": q.source_doc,
                               "ranked": ranked, "pool": pool})
        text_of = {d.award_id: d.text for d in docs}
        for a in pool:
            items.append({"id": f"{qid}|{a}", "html":
                          f"<p class='muted'>Query {qid}</p><p><b>New complaint (start of the award):"
                          f"</b></p><div class='text'>{html.escape(q.text[:R.QUERY_CHARS])}</div>"
                          f"<p><b>Candidate past award (start):</b></p>"
                          f"<div class='text'>{html.escape(text_of[a][:900])}</div>"})
    rng.shuffle(items)
    intro = ("<p>Each item pairs the start of a new Ombudsman complaint with the start of a past "
             "award. Grade how useful the past award would be as a precedent for the new complaint:"
             "</p><ul><li><b>2</b>: same denial ground and similar facts; directly useful.</li>"
             "<li><b>1</b>: related ground or partly similar facts; somewhat useful.</li>"
             "<li><b>0</b>: not useful.</li></ul>"
             f"<p>{len(items)} pairs. Work alone. <b>Time:</b> about 30 to 40 seconds a pair, so "
             f"about {round(len(items) * 35 / 3600, 1)} hours; several sittings are fine.</p>")
    build_page(OUT / "index.html", kit="b8_relevance", title="Precedent relevance",
               intro_html=intro, items=items,
               choices=[("2", "2: directly useful"), ("1", "1: somewhat useful"), ("0", "0: not useful")])
    kit["pairs"] = len(items)
    (OUT / "kit.json").write_text(json.dumps(kit, indent=1), encoding="utf-8")
    print(f"{len(queries)} queries from {len({docs[i].source_doc.casefold() for i in queries})} "
          f"books (of {len(books)}); {len(items)} pairs to judge")


if __name__ == "__main__":
    main()
