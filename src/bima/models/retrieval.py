"""B1: precedent retrieval over the ombudsman corpus.

The task a claimant actually has is "has this argument been run before, and
how did it go?". So: given the fact pattern of a claim, retrieve prior awards
that turned on the same grounds.

    query      the fact pattern of a held-out award
    corpus     every other award's fact pattern
    relevant   graded on pleaded grounds only (identical set 2, Jaccard >= 0.5
               1); the outcome is not used

**The relevance judgements are weak supervision and the paper must say so.**
Nobody has annotated which award is a useful precedent for which other, so
ground-set identity stands in for it.

The first version of this counted any *single* shared ground as relevant, and
that marked **52.7% of the corpus relevant to the average query** — a density
at which nDCG@10 of 0.72 means almost nothing, because guessing scores well.
An intermediate version required the full ground set plus a matching outcome
(~9% density). The code now uses graded relevance on pleaded grounds only (see
``relevance``: 2 for identical ground sets, 1 for Jaccard >= 0.5) and **ignores
the outcome**; the measured density is 41.2% (HEADLINE B1-5), because 70% of
awards plead exactly one ground.

A **random baseline is reported alongside every arm** for exactly this reason:
on a proxy this dense the floor is not zero, and a number is uninterpretable
without it.

Arms: random, BM25, BGE-M3 dense, and a hybrid. Reciprocal rank fusion for the
hybrid because the two score scales are not comparable and normalising them is
a tuning knob nobody should have to set.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from ..eval.entailment import MAX_AWARD_CHARS, MIN_PREMISE_CHARS, truncate_premise
from ..parsing.award_parser import classify_grounds

ROOT = Path(__file__).resolve().parents[3]
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
RUNS_DIR = ROOT / "runs" / "b1"

#: Characters of the fact pattern used as a query. A real user describes
#: their situation in a paragraph, not in nine pages.
QUERY_CHARS = 600


@dataclass
class Doc:
    award_id: str
    text: str
    grounds: frozenset[str]
    outcome: str
    source_doc: str


@dataclass
class RetrievalResult:
    name: str
    ndcg_at_10: float
    recall_at_50: float
    mrr_at_10: float
    n_queries: int
    index_seconds: float
    query_ms: float
    per_query_ndcg: list[float] = field(default_factory=list)


def load_docs(*, line: str = "health", limit: int | None = None) -> list[Doc]:
    docs: list[Doc] = []
    for raw in AWARDS.open(encoding="utf-8"):
        award = json.loads(raw)
        if award["line"] != line:
            continue
        text = award["full_text"]
        if len(text) > MAX_AWARD_CHARS:
            continue
        premise, _ = truncate_premise(text)
        if len(premise) < MIN_PREMISE_CHARS:
            continue
        grounds = frozenset(g.value for g in classify_grounds(premise))
        if not grounds:
            continue
        docs.append(Doc(award["award_id"], premise, grounds,
                        award["outcome"], award["source_doc"]))
        if limit and len(docs) >= limit:
            break
    return docs


#: Ground-set overlap at or above this counts as partially on point.
JACCARD_THRESHOLD = 0.5


def relevance(query: Doc, doc: Doc) -> int:
    """Graded relevance for precedent retrieval.

    2  identical ground sets — squarely on point
    1  Jaccard overlap >= 0.5 — substantially on point
    0  otherwise

    Graded rather than binary because both extremes were wrong. Counting any
    single shared ground made 52.7% of the corpus relevant to every query, at
    which density nDCG stops discriminating. Requiring set identity made a
    {PED} award irrelevant to a {PED, non-disclosure} one, which no lawyer
    would accept. Partial credit for partial overlap is ordinary IR practice
    and nDCG consumes graded judgements natively.
    """
    if not query.grounds or not doc.grounds:
        return 0
    if query.grounds == doc.grounds:
        return 2
    overlap = len(query.grounds & doc.grounds) / len(query.grounds | doc.grounds)
    return 1 if overlap >= JACCARD_THRESHOLD else 0


def dcg(gains: list[int]) -> float:
    return sum(g / np.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked_gains: list[int], ideal_gains: list[int], k: int = 10) -> float:
    ideal = dcg(sorted(ideal_gains, reverse=True)[:k])
    return dcg(ranked_gains[:k]) / ideal if ideal > 0 else 0.0


def evaluate_ranking(
    name: str,
    ranked: list[list[int]],
    queries: list[Doc],
    corpus: list[Doc],
    *,
    index_seconds: float,
    query_ms: float,
) -> RetrievalResult:
    ndcgs, recalls, rrs = [], [], []
    for q, order in zip(queries, ranked, strict=True):
        gains_all = [relevance(q, d) for d in corpus]
        n_relevant = sum(1 for g in gains_all if g > 0)
        if n_relevant == 0:
            continue
        ranked_gains = [gains_all[i] for i in order]
        ndcgs.append(ndcg_at_k(ranked_gains, gains_all, 10))
        recalls.append(sum(1 for g in ranked_gains[:50] if g > 0) / min(n_relevant, 50))
        rr = next((1 / (i + 1) for i, g in enumerate(ranked_gains[:10]) if g > 0), 0.0)
        rrs.append(rr)

    return RetrievalResult(
        name=name,
        ndcg_at_10=float(np.mean(ndcgs)) if ndcgs else 0.0,
        recall_at_50=float(np.mean(recalls)) if recalls else 0.0,
        mrr_at_10=float(np.mean(rrs)) if rrs else 0.0,
        n_queries=len(ndcgs),
        index_seconds=index_seconds,
        query_ms=query_ms,
        per_query_ndcg=ndcgs,
    )


def run_bm25(queries: list[Doc], corpus: list[Doc]) -> tuple[list[list[int]], float, float]:
    import time

    from rank_bm25 import BM25Okapi

    start = time.perf_counter()
    tokenised = [d.text.lower().split() for d in corpus]
    bm25 = BM25Okapi(tokenised)
    index_seconds = time.perf_counter() - start

    start = time.perf_counter()
    ranked = []
    for q in queries:
        scores = bm25.get_scores(q.text[:QUERY_CHARS].lower().split())
        ranked.append(list(np.argsort(-scores)[:100]))
    query_ms = (time.perf_counter() - start) * 1000 / max(len(queries), 1)
    return ranked, index_seconds, query_ms


def run_dense(
    queries: list[Doc], corpus: list[Doc], model_id: str = "BAAI/bge-m3"
) -> tuple[list[list[int]], float, float]:
    import time

    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(model_id, device=device)

    start = time.perf_counter()
    doc_emb = model.encode([d.text[:2000] for d in corpus], batch_size=16,
                           convert_to_numpy=True, normalize_embeddings=True,
                           show_progress_bar=False)
    index_seconds = time.perf_counter() - start

    start = time.perf_counter()
    q_emb = model.encode([q.text[:QUERY_CHARS] for q in queries], batch_size=16,
                         convert_to_numpy=True, normalize_embeddings=True,
                         show_progress_bar=False)
    sims = q_emb @ doc_emb.T
    ranked = [list(np.argsort(-row)[:100]) for row in sims]
    query_ms = (time.perf_counter() - start) * 1000 / max(len(queries), 1)

    del model
    if device == "cuda":
        torch.cuda.empty_cache()
    return ranked, index_seconds, query_ms


def reciprocal_rank_fusion(
    rankings: list[list[list[int]]], *, k: int = 60
) -> list[list[int]]:
    """Combine rankings without needing their scores to be comparable."""
    fused: list[list[int]] = []
    for per_query in zip(*rankings, strict=True):
        scores: dict[int, float] = {}
        for order in per_query:
            for rank, doc_idx in enumerate(order):
                scores[doc_idx] = scores.get(doc_idx, 0.0) + 1.0 / (k + rank + 1)
        fused.append([i for i, _ in sorted(scores.items(), key=lambda kv: -kv[1])[:100]])
    return fused


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n-queries", type=int, default=200)
    ap.add_argument("--corpus-limit", type=int, default=2000)
    ap.add_argument("--skip-dense", action="store_true")
    args = ap.parse_args()

    docs = load_docs(limit=args.corpus_limit)
    print(f"B1: {len(docs)} documents with pleaded grounds")

    # Queries come from held-out SOURCE DOCUMENTS, so a query's own bundle is
    # never in the corpus it searches. Retrieving near-duplicates from the
    # same bundle would otherwise dominate every metric.
    all_source_docs = sorted({d.source_doc for d in docs})
    held_out = set(all_source_docs[: max(len(all_source_docs) // 5, 1)])
    queries = [d for d in docs if d.source_doc in held_out][: args.n_queries]
    corpus = [d for d in docs if d.source_doc not in held_out]
    print(f"    {len(queries)} queries from {len(held_out)} held-out bundles")
    print(f"    {len(corpus)} documents in the searchable corpus")

    # How much of the corpus counts as relevant. Without this the scores
    # below cannot be read: on a dense proxy even random retrieval scores.
    density = np.mean([
        sum(1 for d in corpus if relevance(q, d) > 0) / len(corpus) for q in queries
    ])
    print(f"    relevance density: {density:.1%} of the corpus is relevant "
          f"to the average query")

    results: list[RetrievalResult] = []
    rankings: list[list[list[int]]] = []

    print("\n  random baseline ...")
    rng = np.random.default_rng(0)
    random_ranked = [list(rng.permutation(len(corpus))[:100]) for _ in queries]
    results.append(evaluate_ranking("random", random_ranked, queries, corpus,
                                    index_seconds=0.0, query_ms=0.0))

    print("  BM25 ...")
    bm25_ranked, idx_s, q_ms = run_bm25(queries, corpus)
    rankings.append(bm25_ranked)
    results.append(evaluate_ranking("BM25", bm25_ranked, queries, corpus,
                                    index_seconds=idx_s, query_ms=q_ms))

    if not args.skip_dense:
        print("  BGE-M3 dense ...")
        try:
            dense_ranked, idx_s, q_ms = run_dense(queries, corpus)
            rankings.append(dense_ranked)
            results.append(evaluate_ranking("BGE-M3 (zero-shot)", dense_ranked,
                                            queries, corpus,
                                            index_seconds=idx_s, query_ms=q_ms))
        except Exception as err:  # noqa: BLE001
            print(f"    dense arm failed: {type(err).__name__}: {str(err)[:120]}")

    if len(rankings) > 1:
        print("  hybrid (reciprocal rank fusion) ...")
        fused = reciprocal_rank_fusion(rankings)
        results.append(evaluate_ranking("BM25 + BGE-M3 (RRF)", fused, queries, corpus,
                                        index_seconds=0.0, query_ms=0.0))

    print(f"\n{'arm':<26} {'nDCG@10':>9} {'R@50':>8} {'MRR@10':>8} "
          f"{'index s':>9} {'ms/query':>9}")
    print("-" * 76)
    for r in results:
        print(f"{r.name:<26} {r.ndcg_at_10:>9.4f} {r.recall_at_50:>8.4f} "
              f"{r.mrr_at_10:>8.4f} {r.index_seconds:>9.1f} {r.query_ms:>9.1f}")

    baseline = next((r for r in results if r.name == "random"), None)
    if baseline:
        print("\n  lift over random:")
        for r in results:
            if r.name == "random":
                continue
            print(f"    {r.name:<24} nDCG@10 {r.ndcg_at_10 - baseline.ndcg_at_10:+.4f}  "
                  f"MRR@10 {r.mrr_at_10 - baseline.mrr_at_10:+.4f}")

    print(f"\n  n={results[0].n_queries} queries with at least one relevant document")
    print(f"  relevance density {density:.1%}. Graded relevance: gain 2 for an")
    print("  identical ground set, 1 for Jaccard overlap >= 0.5, 0 otherwise.")
    print("\n  CAVEAT, and it limits what this experiment can claim: 70% of awards")
    print("  plead exactly one ground, so ground-set identity is common and the")
    print("  density stays high however the threshold is set. The random arm is")
    print("  therefore the only thing that makes these numbers readable, and the")
    print("  lift over it — not the absolute nDCG — is the result. A properly")
    print("  annotated precedent-relevance set is what this benchmark actually")
    print("  needs; ground overlap is a stand-in, not a substitute.")

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    out = RUNS_DIR / "results.json"
    out.write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
