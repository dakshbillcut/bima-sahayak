# BM25 precedent index

**Counts as a model?** It is fitted, not trained: BM25Okapi term statistics over a fixed corpus, with library
defaults and no learned parameters or tuning. It gets a card because the app ships it as an artefact and quotes its
hits.

**Purpose.** Find decided Ombudsman awards similar to a user's disputed deductions (appeal precedents in
`bima.api.appeal`, and `POST /api/precedents`). Research: the BM25 arm of B1 precedent retrieval.

## Data and fitting

- `rank_bm25.BM25Okapi`, library defaults, lowercase whitespace tokens, query = first 600 characters
  (`bima.models.retrieval`; `docs/PAPER_FACTS.md` §8).
- Corpus: health awards with a pleaded ground, exact-text duplicates removed: 1,356 awards indexed, 160 duplicates
  dropped. Built 13 Oct 2026 18:53 UTC at commit `ec1423fc6372` by `python scripts/build_demo_models.py bm25`, 0.1 s
  (`models/build_records/bm25.json`).
- Only citation fields are stored with the index (award_id, source_doc, source_page_start, case_no, centre,
  insurer_normalised, award_year, outcome, grounds). Complainant, policy number, full text and premise are excluded for
  privacy (`excluded_for_privacy` in the build record).

## Evaluation

- B1, 200 queries over 4 documents (relevance proxy): nDCG@10 random 0.2875, BM25 0.3497, BGE-M3 0.4585, RRF 0.4353
  (HEADLINE `B1-1`); BM25 - random +0.062 [+0.031, +0.094] (`B1-3`; queries treated as independent, so the interval is
  a lower bound on width).
- The demo index reproduces the B1 BM25 arm: nDCG@10 0.3489 against 0.3497 reported, recall@50 0.5095, MRR@10 0.6372
  on the same 200 queries; reloaded scores identical; each award retrieves itself first (`models/build_records/bm25.json`,
  HEADLINE `B1-d`).

## Known failures and limitations

- BGE-M3 retrieves better (0.4585); the app uses BM25 because it needs no GPU or model download.
- B1 relevance is a proxy (same ground and outcome), not a person's judgement (C8 dropped; `docs/LIMITATIONS.md`
  item 23). The B1 benchmark cannot be regenerated exactly as run: query ids were not stored (item 8).
- Lexical only: a deduction worded differently from the award text is missed.

## Weights

Saved: **yes**. `C:\Users\dc163\Desktop\bima-sahayak\models\bm25\index.pkl` (2,976,996 bytes), sha256
`78b30d794b4abdc9e0da2b589652c73e58394dfcdcd4faf4530318dc900066b3` (`models/MANIFEST.json`).
