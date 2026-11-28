# RENC design: legal encoders on the B6 clause flags (pre-specified)

Written and committed before any training run (28 Nov 2026). Finding: REPORT_REVIEW_ADDENDUM.md §1c item 2
(O1c). Local GPU only, no API call, cost 0.

## Question

Does a legal-domain encoder (InLegalBERT, legal-bert) trained with the B6 recipe score differently from the
shipped ModernBERT-large classifier on the adjudicated human test set?

## Models (Hugging Face revisions pinned)

| Arm | Repo | Revision (commit) |
|---|---|---|
| InLegalBERT | `law-ai/InLegalBERT` | `b5ecfed8ed6cf9d25a3cb8225a8c52f161f7401a` |
| legal-bert | `nlpaueb/legal-bert-base-uncased` | `15b570cbf88259610b082a167dacc190124f60f6` |
| ModernBERT-large (shipped, not retrained) | `answerdotai/ModernBERT-large` | as trained in B6 item 3 |

The revisions are the `refs/main` commits in the local Hugging Face cache (both already used in A3). The
shipped arm is not retrained: its probabilities are `results/a3_clause_probs.json` (sha256 `647c57c87f87df14`,
mean of seeds 0 to 4, silver v2), the same file `scripts/score_b6_on_gold.py` scores as `classifier`.

## Recipe (exactly B6 item 3, `scripts/train_b6_classifier.py`, last changed in `cd3bebe`)

* Data: silver v2, `data/benchmarks/b6/silver_train_v2.json` (7,157 texts, sha256 `920ecd173a8d12f7`) and
  `silver_dev_v2.json` (1,311 texts, `062b5db283c5d169`). The 300 gold texts and their near-duplicates were
  removed by `scripts/build_b6_silver.py`; checked again here: 0 of the 300 gold ids occur in train or dev.
* One multi-label head over the five flags, binary cross-entropy with masked targets (-1 = the two
  pre-label families disagreed, no loss).
* lr 2e-5, AdamW (weight decay 0.01), OneCycle (10% warm-up), batch 8 with 2-step accumulation (effective
  16), max length 512, fp16 autocast, gradient clipping 1.0, up to 4 epochs, patience 2.
* Epoch selection: macro-F1 at 0.50 on silver-dev over the flags with silver-dev positives; best epoch kept.
  This is the only choice made, and it is made on silver-dev (two models' agreement), never on human labels.
* Seeds 0, 1, 2, 3, 4 for each arm. Prediction for the 300 gold texts (`gold_texts.json`, sha256
  `98ae3a8aaefe629c`) is written by the trainer itself.
* The only code change: the trainer accepts a pinned `revision` per arm (default None, so the existing
  arms are unchanged). A wrapper (`scripts/train_b6_legal_encoders.py`) sets the two arms, the v2 silver
  files, `runs/b6_legal_v2/` for records and `models/b6_legal_v2/` for weights, and caps this process at
  about 5.5 GB of GPU memory (`torch.cuda.set_per_process_memory_fraction`), since another agent shares the
  A4000. The cap changes no hyperparameter.

## Scoring (fixed now)

* Gold: `data/benchmarks/b6/gold.json` (sha256 `5e42c31552620b29`), adjudicated primary labels, clauses
  marked not a clause removed, a flag left blank excluded for that flag only (the scorer's own rules).
* Arm prediction: mean of the five seeds' sigmoid probabilities, flag predicted if >= 0.50 (as the shipped
  classifier; no seed is picked by score).
* Metrics from `scripts/score_b6_on_gold.py` (`score_arm`, `Boot`, imported, not copied): per flag
  TP/FP/FN, precision and recall (Wilson), F1 with the document-cluster bootstrap (10,000) and the clause
  bootstrap (1,000); macro and micro F1 over the flags with >= 5 positives (owner rule; on the test set:
  ambiguous, discretionary, hidden_limitation, undefined_term; `conflicting` has 0 and is listed
  separately), with clause-bootstrap intervals; the pre-registered macro/micro with document-cluster
  intervals as well.
* Primary block: **primary/test** (186 clauses). Also reported, descriptive: primary/all, primary/dev (the
  human dev split; used for no choice) and each annotator alone on test.
* Secondary, descriptive: paired clause-bootstrap difference in macro-F1 and micro-F1, each legal encoder
  minus ModernBERT-large (same 1,000 replicate weights, seed 20261127); each seed alone at 0.50 (macro-F1
  range); silver-dev macro-F1 per seed from the run records.
* The shipped ModernBERT-large arm is rescored by the same code on the current `gold.json` (two clauses'
  document tags changed in `3c5bcbe` after `results/b6_gold_scores.json` was written; point estimates and
  clause intervals cannot move, document-cluster intervals can).
* No threshold, epoch or model is chosen from any human-labelled clause. No conclusion beyond "the
  intervals overlap / do not overlap" is drawn from n = 7 to 22 positives per flag.

Output: `results/b6_legal_encoders.json` (`bima.runprov.write_json`). Weights are deleted after scoring;
their sha256 stays in the run records and the result file.
