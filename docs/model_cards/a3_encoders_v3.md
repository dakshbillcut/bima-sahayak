# A3 health entailment encoders, v3 split

**Purpose.** Research only. Given an Ombudsman award extract (premise) and a statement that a claim was denied on a
given ground (hypothesis), predict ENTAILED (ground pleaded and upheld), CONTRADICTED (pleaded and rejected) or
NOT_MENTIONED. This is the fine-tuned side of the paper's A3 comparison with prompted models (RQ3). Not used by the
app.

## Data and splits

- Source: health awards in `data/processed/awards.jsonl` (sha256 prefix `ec1a909cc828aad9`, recorded in
  `results/a3_v3_split.json` inputs). Labels are made by rules from the award's outcome (`bima.eval.entailment`), not
  by people; label noise is unmeasured (`docs/LIMITATIONS.md` item 21, C5 dropped).
- Split by source book (`scripts/build_a3_health_v3.py`; rule and hashes in `results/a3_v3_split.json`, frozen before
  any model was trained on it):

| Split | Rows | Awards | ENT / CON / NM | File sha256 | IDs sha256 |
|---|---|---|---|---|---|
| train | 1,850 | 556 | 423 / 315 / 1,112 | `1ac806076481f85a492d088cf855e2e8c069a3a4e92c01c1d7525b154eba0cd2` | `75c1be3014c758a3869ea3ee3a5c91cd380b03444ad49aafc18ec5da31e62078` |
| dev | 513 | 152 | 71 / 138 / 304 | `202e4324051f76db5f0b77297ea0ef858df55dba218b732b3ecc8a2157fad0b6` | `5438617995a2936d28a6be50e6930e6a0ef50ce42a2abc5536ad245e2ea30a85` |
| test | 794 | 229 | 133 / 203 / 458 | `c0012f1f33a19dc4a2f2f542cb531b5730d108d5cb792b132832735d14ab8a81` | `67b3a54eb584400d8c41c5d6cf1a959ee2ee043c13501463c3e3dac67b7a0a50` |

- Test books: 5, 6, 9, 13, 15. No award, normalised premise or near-duplicate pair (5-shingle MinHash Jaccard >= 0.8;
  16 pairs found, all within one book, 53 examples dropped) crosses splits (`results/a3_v3_split.json`
  `overlap_across_splits`, `near_duplicates`).

## Base models and training

- Bases: `google-bert/bert-base-uncased`, `nlpaueb/legal-bert-base-uncased`, `law-ai/InLegalBERT`,
  `answerdotai/ModernBERT-large`, and InLegalBERT after a ContractNLI stage (2 epochs, lr 2e-5, as Phase 2).
- Trainer `bima.models.train_select` over `bima.models.train_entailment` (via `scripts/run_a3_v3.py`): AdamW, weight decay 0.01, OneCycle with 10%
  warm-up, batch 8 x gradient accumulation 2, max length 512, class-weighted cross-entropy, fp16; up to 5 epochs,
  dev macro-F1 after each, best epoch kept, stop after 2 epochs without improvement (`reports/B2_design.md`, Arms).
- Learning rate chosen on dev only, from {1e-5, 2e-5, 3e-5} with seeds 0-2 (`results/a3_v3_lr.json`,
  `test_seen: false`): bert-base 1e-5, legal-bert 2e-5, InLegalBERT 3e-5, InLegalBERT+CNLI 3e-5, ModernBERT-large 1e-5.
- Then seeds 0-4 at the chosen rate; test scored once (`results/a3_v3_models.json`, 25 models, best epoch and best dev
  F1 per model).
- GPU: one RTX A4000 (16 GB). B2 v3 GPU time 6.19 h, sweep included (HEADLINE `N-GPU`).

## Evaluation (v3 test, 794 examples, 229 awards)

Macro-F1, seed mean, award-clustered percentile bootstrap (10,000 resamples), from `results/a3_v3.json` via
`reports/B2_A3_v3_results.md` §2 (HEADLINE `N-A3-1`, `N-A3-2`):

| Arm | Macro-F1 [95% CI] | Seed sd | F1 ENT / CON / NM |
|---|---|---|---|
| ModernBERT-large (lr 1e-5) | 0.727 [0.690, 0.761] | 0.016 | 0.606 / 0.637 / 0.937 |
| bert-base (lr 1e-5) | 0.699 [0.664, 0.732] | 0.030 | 0.515 / 0.657 / 0.925 |
| InLegalBERT (lr 3e-5) | 0.696 [0.662, 0.729] | 0.022 | 0.526 / 0.625 / 0.938 |
| legal-bert (lr 2e-5) | 0.695 [0.660, 0.728] | 0.054 | 0.493 / 0.646 / 0.947 |
| InLegalBERT+CNLI (lr 3e-5) | 0.685 [0.653, 0.715] | 0.036 | 0.478 / 0.635 / 0.943 |

- Against the best prompted arm (3-shot Claude Opus 5.5, 0.793 [0.754, 0.830]): every encoder difference is negative
  and significant after Benjamini-Hochberg, ModernBERT -0.067 [-0.115, -0.019] (p_BH 0.0065) to InLegalBERT+CNLI
  -0.108 [-0.156, -0.060] (HEADLINE `N-A3-8`, `N-A3-9`). ModernBERT's gap is below the design's detectable size
  (0.076), so its size is unresolved.
- ContractNLI stage: InLegalBERT+CNLI - InLegalBERT -0.011 [-0.029, +0.007], p_BH 0.24 (HEADLINE `N-A3-3`).
- The earlier comparison against 3-shot Haiku 5.5 (0.745) is kept as the continuity family (`N-A3-5`, `N-A3-6`,
  superseded for "best prompted").

## Known failures and limitations

- ENTAILED is the weakest class for every encoder (F1 0.48-0.61).
- Results move by book: prompted beats fine-tuned on four of five test books, Book 15 (15 awards) reverses
  (`N-A3-9`). Seed variation is as large as item variation for legal-bert (seed sd 0.054).
- Encoder scores fell from 0.81-0.84 on v2 to 0.69-0.73 on v3; Haiku 4.5's 3-shot score fell by 0.12 too, so part of
  the drop is harder test books, not only removed leakage (`N-A3-4`, `N-A3-7`).
- Test set is all the health data there is: 229 awards from 5 books (`docs/LIMITATIONS.md` item 13).
- Labels are rule-made from outcomes; no person checked a sample (LIMITATIONS 21).

## Weights

Saved: **yes**, all 25 best-epoch models, safetensors with tokenizer and config, 16 GB in all, at
`C:\Users\dc163\Desktop\bima-sahayak\models\a3_v3\<arm>-lr<lr>-s<seed>\` (moved from `bima-trackB`, 28 Nov) (directories `bert-base-lr1e-05-s0` ...
`ModernBERT-large-lr1e-05-s4`, `legal-bert-lr2e-05-s*`, `InLegalBERT-lr3e-05-s*`, `InLegalBERT+CNLI-lr3e-05-s*`).
Per-model sha256 in `results/a3_v3_models.json` (`weights_sha256`). Not in git, not on Hugging Face, not copied
anywhere else.
