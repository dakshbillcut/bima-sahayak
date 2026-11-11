"""B1 (November plan) fact check, read-only: Q4 reconstruct B1's held-out query books and corpus
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json, sys, collections
from pathlib import Path
sys.path.insert(0, REPO + r"\src")
import numpy as np
import bima.models.retrieval as R
D = Path(DATA + r"\data\processed")
stored = json.load(open(DATA + r"\runs\b1\results.json"))
sp = {a["name"]: a["per_query_ndcg"] for a in stored}
for fname in ["awards.with_duplicates.jsonl", "awards.jsonl"]:
    R.AWARDS = D / fname
    docs = R.load_docs(limit=2000)
    srcs = sorted({d.source_doc for d in docs})
    held = set(srcs[: max(len(srcs)//5, 1)])
    q = [d for d in docs if d.source_doc in held][:200]
    c = [d for d in docs if d.source_doc not in held]
    dens = np.mean([sum(1 for d in c if R.relevance(x, d) > 0)/len(c) for x in q])
    print(f"== {fname}: docs={len(docs)} srcs={len(srcs)} held={len(held)} queries={len(q)} corpus={len(c)} density={dens:.4f}")
    print(" held-out books:", sorted(held))
    print(" queries per book:", dict(collections.Counter(x.source_doc for x in q)))
    print(" distinct query ids:", len({x.award_id for x in q}), " distinct query texts:", len({x.text for x in q}))
    print(" corpus distinct ids:", len({x.award_id for x in c}), "distinct texts:", len({x.text for x in c}))
    print(" query ground-set sizes:", dict(collections.Counter(len(x.grounds) for x in q)))
    rng = np.random.default_rng(0)
    rr = [list(rng.permutation(len(c))[:100]) for _ in q]
    res = R.evaluate_ranking("random", rr, q, c, index_seconds=0, query_ms=0)
    b, _, _ = R.run_bm25(q, c)
    rb = R.evaluate_ranking("BM25", b, q, c, index_seconds=0, query_ms=0)
    for r in (res, rb):
        same = np.allclose(r.per_query_ndcg, sp[r.name]) if len(r.per_query_ndcg)==len(sp[r.name]) else False
        print(f" {r.name}: n={r.n_queries} ndcg={r.ndcg_at_10:.6f} stored={np.mean(sp[r.name]):.6f} per-query identical={same}")
    # outcome agreement among relevant (does relevance ignore outcome?)
    tot=0; same_out=0
    for x in q:
        for d in c:
            if R.relevance(x,d)>0:
                tot+=1; same_out += (x.outcome==d.outcome)
    print(f" relevant pairs={tot}, share with same outcome={same_out/tot:.3f}")
    if fname=="awards.with_duplicates.jsonl":
        json.dump({"held":sorted(held),"qids":[x.award_id for x in q]}, open("b1_queries.json","w"))
