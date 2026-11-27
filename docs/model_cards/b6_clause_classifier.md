# B6 dicey-terms clause classifier

**Purpose.** Flag clauses of Indian health-insurance wordings that may be ambiguous, discretionary, use an undefined
term, conflict with another clause, or hide a limitation. Research (B6) and the app's A3 "terms to watch": the mean
sigmoid probability of the five ModernBERT-large seeds, precomputed for every clause by
`scripts/predict_b6_clauses.py` into `results/a3_clause_probs.json`. Flags are shown only as "possible"
(`docs/TERM_FLAGS.md`).

**Status on this branch.** This card describes the first training (silver v1, 12 Nov). The B6 reporting fixes of lead
prompt section 2.4 (silver relabelled for "directly or indirectly", retrain, F1 by the owner's rules, human-label
thresholds) are on `lead/b6`, not merged here; update this card from its results after that merge.

## Data and splits

- 14,730 clauses from 133 documents, 11,447 distinct texts (HEADLINE `N-B6-1`). Silver labels: pre-labels from Claude
  Haiku 5.5 and Gemini 2.5 Flash-Lite with the same prompt (`docs/prompts/b6_term_prelabel.prompt.txt`); a flag counts
  only where the two agree, otherwise it is masked from the loss. Kappa between them: discretionary 0.50, undefined
  0.38, ambiguous 0.21, hidden limitation 0.07, not-a-clause 0.68 on 10,951 texts (`N-B6-2`).
- `scripts/build_b6_silver.py`, `results/b6_silver.json`: dropped 493 unparsed, 1,700 not-a-clause, 782 gold or
  near-gold (the 300 human-labelled texts and their near-duplicates are kept out of training), 4 with no agreed flag.

| Split | Texts | sha256 | Positives: ambiguous / discretionary / undefined / conflicting / hidden limitation |
|---|---|---|---|
| silver train | 7,157 | `0e6be9bf202dad742f67bb47df5e2139475f3a53f478c810ac8b097e2fca97cb` | 1,096 / 461 / 2,347 / 13 / 305 |
| silver dev | 1,311 | `fd5dd1698adea5c447ec05d08252a37308d6b0e7a4d4949eed4360c4e12fe419` | 185 / 78 / 402 / 0 / 50 |
| human gold | 300 (102 dev, 198 test) | `data/benchmarks/b6/gold.json` | prevalence `N-B6-5` |

## Base models and training

`scripts/train_b6_classifier.py`: bases `law-ai/InLegalBERT` and `answerdotai/ModernBERT-large`; one multi-label head
over the five flags; binary cross-entropy with masked targets; lr 2e-5, batch 8 x accumulation 2, max length 512,
AdamW weight decay 0.01, OneCycle 10% warm-up; up to 4 epochs, macro-F1 at 0.5 on silver-dev after each, best epoch
kept, patience 2; seeds 0-4. ModernBERT-large best epoch 4 for every seed; InLegalBERT 3-4. Train time 141.6 min
(ModernBERT, 5 seeds) and 38.4 min (InLegalBERT); peak GPU memory 11.9 GB and 3.6 GB on the RTX A4000
(`results/b6_models_silver_dev.json`).

## Evaluation

- **Silver-dev** (agreement with the two models' consensus, not people; 1,311 texts; HEADLINE `N-B6-4`):
  ModernBERT-large macro-F1 0.821 (seed sd 0.006; discretionary 0.93, undefined 0.90, hidden limitation 0.75,
  ambiguous 0.70); InLegalBERT 0.751 (sd 0.010). "Conflicting" has no dev positives and is not scored.
- **Human test set** (198 clauses, mean of 5 ModernBERT seeds at 0.50; `results/b6_gold_scores.json`, HEADLINE
  `N-B6-6`): macro-F1 **0.368** over the four flags with test positives, against Claude pre-labels 0.399 and Gemini
  0.280. Per flag, from counts:

| Flag | Test positives | TP | FP | FN | Precision [95% CI] | Recall [95% CI] | F1 |
|---|---|---|---|---|---|---|---|
| discretionary | 6 | 6 | 5 | 0 | 0.545 [0.280, 0.787] | 1.000 [0.610, 1.000] | 0.706 |
| undefined term | 30 | 28 | 61 | 2 | 0.315 [0.228, 0.417] | 0.933 [0.787, 0.982] | 0.471 |
| hidden limitation | 7 | 2 | 13 | 5 | 0.133 [0.037, 0.379] | 0.286 [0.082, 0.641] | 0.182 |
| ambiguous | 8 | 2 | 25 | 6 | 0.074 [0.021, 0.234] | 0.250 [0.072, 0.591] | 0.114 |

  Precision and recall intervals are Wilson, from the file; the F1 bootstrap and micro / weighted averages by the owner's rules come
  with the `lead/b6` re-scoring. These human labels were scored as "one labeller (owner)" (the file's `labels`
  field); the two-person C4 import and adjudication are on `lead/b6`.
- No flag reaches 0.80 precision on the human dev set with at least 10 predictions, so there is no display threshold
  (`N-B6-7`).

## Known failures and limitations

- Does not hold up on human labels: below the Claude pre-labels it was trained from (`docs/LIMITATIONS.md` item 27).
- Silver labels from two LLM families that agree only moderately; "conflicting" has 13 agreed positives, too few to
  learn (LIMITATIONS item 18).
- Hidden limitation and ambiguous are rare in the human set (2.7% and 6%), so their precision intervals are wide.

## Weights

Saved: **yes**, all 10 best-epoch models (safetensors, tokenizer, config), 9.5 GB, at
`C:\Users\dc163\Desktop\bima-trackB\models\b6\{InLegalBERT,ModernBERT-large}-s{0..4}\`. sha256 per seed in
`results/b6_models_silver_dev.json` (`weights_sha256`); `scripts/predict_b6_clauses.py` checks them before use (path
from `B6_MODELS`). Run records: `C:\Users\dc163\Desktop\bima-trackB\runs\b6_model\*.json`. Not in git or on Hugging
Face.
