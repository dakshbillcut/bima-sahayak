# Reproducibility checklist (B10)

Updated 12 November 2026 by Track B. Every row names the file that records it.

## Environment

| Item | Value | Source |
|---|---|---|
| Machine | lab PC, Windows 11, NVIDIA RTX A4000 16 GiB | `docs/INVENTORY.md`, run records (`device`) |
| Python env | conda env `bima` (`C:\Users\dc163\.conda\envs\bima`) | `activate.ps1` |
| Library versions | pinned | `requirements.txt`, `docs/INVENTORY.md` §2 |
| Data | 12.6 GB in the build checkout, sha256 for every file | `docs/INVENTORY_FILES.md`, `results/data_inventory.json` |
| Provenance on outputs | git commit, dirty flag, argv, seed, inputs' sha256, UTC time | `_provenance` in every `results/*.json` (`bima.runprov.write_json`) |

## Seeds

| Experiment | Seeds |
|---|---|
| A3 v3 split / training | split rule fixed (`results/a3_v3_split.json`); sweep seeds 0-2; final seeds 0-4; bootstrap 20261111 |
| B3 sets | test 20261111, dev 20261112, hard 20261113; hand-calculation kit 20261114 |
| B6 | gold sample 20261115; silver split hash `b6s|cluster`; classifier seeds 0-4 |
| B7 | 20261120 |
| B8 kits | detectors 20261116, A3 labels 20261117, relevance 20261119 |
| R6 selection | 20261118 |
| Near-duplicate MinHash | 20261111 (128 permutations, 32 bands, 5-word shingles, Jaccard >= 0.8) |

## GPU hours (measured training loops)

| Work | Hours | Source |
|---|---|---|
| Before November (A3 health Phase 2, v2, life Phase 7, pre-bug-18, R2, demo) | 9.30 | B1 answers Q5 |
| R3 exchangeability inference (Qwen2.5-3B) | about 0.65 (not re-measured) | `docs/PAPER_FACTS.md` |
| B2 v3: sweep 4.37 + final 1.68 + ContractNLI stages 0.15 | **6.19** | `runs/a3_v3/*/*.json` (`train_seconds`) |
| B6 clause classifiers | running at the time of writing | `runs/b6_model/*.json` |
| **Total measured to date** | **15.49 + R3 + B6** | |

Peak GPU memory (B2): base-size encoders about 3.6 GB; ModernBERT-large 11.9 GB.

## API spend (ledger `results/spend.jsonl` in the build checkout)

`python -m bima.llm.budget` (per task) and `python scripts/b1_facts/spend.py`
(per purpose). Prices with their source and date: `python -m bima.llm.budget prices`.
Spend outside the ledger: Track A's 22 Oct model ladder, ≈ $30.05 computed
from tokens (B1 answers Q7–Q8). **Not reconciled with either console.**

## Tokens by model

Per run, in `results/b3_analysis.json` (visible output and hidden thinking
per cell), `results/b6_prelabels_full.json`, and the ledger rows
(`prompt_tokens`, `completion_tokens`).

## Re-running

Each report gives its command. The order for the November work:
1. `scripts/build_a3_health_v3.py`, `scripts/run_a3_v3.py sweep|final|test`, `scripts/run_a3_v3_prompted.py`, `scripts/analyse_a3_v3.py`;
2. `scripts/build_b3_sets.py`, `scripts/run_b3.py` (labels as in `reports/B3_design.md`), `scripts/audit_b3_answer_key.py`, `scripts/analyse_b3.py`;
3. `scripts/segment_clauses.py`, `scripts/run_b6_prelabels.py`, `scripts/build_term_review.py`, `scripts/build_b6_silver.py`, `scripts/train_b6_classifier.py`, `scripts/b6_dispute_evidence.py`;
4. `scripts/build_b7_benchmark.py`; the B8 kit builders; `scripts/package_award_corpus.py`.
