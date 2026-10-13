# Features: completion contract (BUILD_PLAN §10)

Every feature of the original brief ends as **built**, **built (workaround
version)**, or **out of scope** with an agreed reason. Each track keeps the rows
it owns current, under its own heading.

---

## Track A

_Track A writes here (rows 1, 4, 5, 6–12, 14, 16, 17, 18, 20, 21)._

---

## Track B

| # | Feature from the original brief | Planned as | Status | Tag | Test file | Evaluation report | Demo step |
|---|---|---|---|---|---|---|---|
| 2 | Read the policy | V1 step 1 (parse the health wordings into PolicySpecs) | not started | — | — | — | — |
| 3 | Read the bill | R7, synthetic bills only | not started | — | — | — | — |
| 13 | Rebroking | W4: switching and porting advisor, no sale | not started | — | — | — | — |
| 15 | Insurer scorecard | W1: from published data | not started | — | — | — | — |
| 19 | Our own benchmarks | Existing experiments, packaged with R1 | in progress: `reports/HEADLINE_NUMBERS.md`, `results/figures/`, `docs/PAPER_FACTS.md` current at 14 Oct | — | `tests/test_paper_tables.py` | `reports/HEADLINE_NUMBERS.md` | — |
| 6 (models) | Fight denials: entailment, win chance, precedents | Offline models for Track A's V2/T2 | **models built** `ec1423f` (entailment, calibrated outcome, BM25) | — | `tests/test_outcome_artifact.py` | `models/build_records/` | Track A |
