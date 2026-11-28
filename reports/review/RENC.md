# RENC: legal encoders on the B6 clause flags (review item O1c, addendum §1c item 2)

Design committed before training: `reports/review/RENC_design.md` (`32ef972`). Scorer and tests: `80054d7`.
Result: `results/b6_legal_encoders.json`. Local GPU only, no API call, cost $0.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| O1c (addendum §1c item 2) | RUN + CHANGE | InLegalBERT and legal-bert fine-tuned with the B6 item 3 recipe (silver v2, same hyperparameters, epoch chosen on silver-dev, seeds 0 to 4, mean probability at 0.50), scored beside the shipped ModernBERT-large on the 186 adjudicated human test clauses by `score_b6_on_gold.py`'s own `score_arm`/`Boot`. Both score lower: macro-F1 0.283 and 0.264 against 0.347. Text for Sections 5.6 and 7.6 below | `results/b6_legal_encoders.json`; design `32ef972`; scorer `80054d7`; run records `runs/b6_legal_v2/` (gitignored) | Done |

## Paper edits

**O1c · report page 14, Section 5.6**

OLD: hidden limitation). These are secondary components; their outputs are not legal checks or individual advice.

NEW: hidden limitation). The clause classifier is ModernBERT-large fine-tuned on labels where two models agreed. InLegalBERT and Legal-BERT, fine-tuned with the same recipe, scored lower on the human test set (Section 7.6). These are secondary components; their outputs are not legal checks or individual advice.

**O1c · report page 20, Section 7.6, Table 7.3 (new row after "Clause flags")**

OLD: Clause flags | Macro-F1 0.821 on silver labels, 0.368 on 300 human labels; no flag reaches 0.80 precision

NEW: (the "Clause flags" row itself belongs to whichever agent updates the B6 numbers to N-B6-8b; add this row below it)
Legal encoders (clause flags) | Same recipe, 186 human test clauses, macro-F1: ModernBERT-large 0.347 [0.229, 0.435], InLegalBERT 0.283 [0.186, 0.359], Legal-BERT 0.264 [0.161, 0.349]

**O1c · report page 20, Section 7.6, text after Table 7.3 (the "[RENC result]" paragraph)**

NEW: We also tested whether a legal-domain encoder would flag clauses better. InLegalBERT and Legal-BERT were fine-tuned with the clause classifier's recipe: the same silver training data, hyperparameters and epoch selection on silver labels, five seeds, and the mean probability at a threshold of 0.50. On the 186 adjudicated human test clauses, macro-F1 over the four flags with at least five positives was 0.283 [0.186, 0.359] for InLegalBERT and 0.264 [0.161, 0.349] for Legal-BERT, against 0.347 [0.229, 0.435] for ModernBERT-large (micro-F1 0.320, 0.307 and 0.346; 95% clause-bootstrap intervals). Most of the gap comes from one flag. Neither legal encoder found any of the seven hidden-limitation clauses, and ModernBERT-large found two. On the other three flags the three models were within 0.12 F1 of each other. The paired bootstrap difference in macro-F1 from ModernBERT-large was -0.064 [-0.117, -0.002] for InLegalBERT and -0.083 [-0.154, -0.012] for Legal-BERT. With 7 to 22 positives per flag, these differences are small and uncertain. They give no reason to replace ModernBERT-large, and no encoder reaches 0.80 precision on any flag.

Short form if space is tight: "InLegalBERT and Legal-BERT trained with the same recipe reached macro-F1 0.283 [0.186, 0.359] and 0.264 [0.161, 0.349] on the 186 human test clauses, against 0.347 [0.229, 0.435] for ModernBERT-large; neither found any of the seven hidden-limitation clauses."

## New evidence

`results/b6_legal_encoders.json`: provenance commit `80054d710389` (clean tree, branch `lead/renc`), bootstrap seed 20261127. Inputs (sha256, first 16 hex): `gold.json` `5e42c31552620b29`, `a3_clause_probs.json` `647c57c87f87df14` (shipped arm), `b6_models_v2.json` `567bcf0d93812e7c`, `silver_train_v2.json` `920ecd173a8d12f7`, `silver_dev_v2.json` `062b5db283c5d169`, and the 10 run records. Cost $0 (local RTX A4000).

**Training.** Models pinned: `law-ai/InLegalBERT` @ `b5ecfed8ed6cf9d25a3cb8225a8c52f161f7401a`, `nlpaueb/legal-bert-base-uncased` @ `15b570cbf88259610b082a167dacc190124f60f6`. Recipe `scripts/train_b6_classifier.py` unchanged apart from an optional pinned revision per arm (existing arms unaffected); wrapper `scripts/train_b6_legal_encoders.py`. lr 2e-5, effective batch 16, max length 512, up to 4 epochs, patience 2, fp16 autocast. Peak GPU memory 3.59 GB (InLegalBERT) and 3.60 GB (legal-bert), under the 6 GB limit (process capped at 5.5 GB). Training time 96.3 and 101.7 minutes for five seeds (about 198 GPU minutes; the GPU was shared with RSLM for most of it).

| Arm | Silver-dev macro-F1 per seed (s0 to s4) | Mean (sd) | Best epochs |
|---|---|---|---|
| ModernBERT-large (shipped, from `b6_models_v2.json`) | 0.824, 0.822, 0.836, 0.830, 0.824 | 0.827 (0.006) | 4, 4, 4, 4, 4 |
| InLegalBERT | 0.759, 0.780, 0.776, 0.760, 0.751 | 0.765 (0.012) | 4, 4, 3, 3, 2 |
| legal-bert | 0.775, 0.789, 0.778, 0.770, 0.788 | 0.780 (0.008) | 3, 4, 3, 4, 2 |

**Weights.** All 10 `model.safetensors` files matched their run records' sha256 and were then **deleted** (`models/b6_legal_v2/`, 4.1 GB; `weights_on_disk: false` in the result file). The sha256 of each is kept in the result file (`arms.<arm>.weights_sha256`) and in the run records. The 300 gold-text probabilities per seed are in the run records (`runs/b6_legal_v2/*.json`, gitignored), so the scoring can be repeated without the weights.

**Human test set (adjudicated primary, 186 clauses; positives: ambiguous 7, discretionary 7, undefined term 22, hidden limitation 7, conflicting 0 listed separately).** Per flag TP/FP/FN, precision, recall, F1 [clause bootstrap, 1,000]:

| Flag | ModernBERT-large (shipped) | InLegalBERT | legal-bert |
|---|---|---|---|
| ambiguous | 4/25/3, 0.138, 0.571, **0.222** [0.059, 0.400] | 4/25/3, 0.138, 0.571, **0.222** [0.061, 0.408] | 4/26/3, 0.133, 0.571, **0.216** [0.059, 0.400] |
| discretionary | 5/5/2, 0.500, 0.714, **0.588** [0.222, 0.824] | 5/6/2, 0.455, 0.714, **0.556** [0.200, 0.800] | 4/6/3, 0.400, 0.571, **0.471** [0.133, 0.737] |
| undefined term | 20/64/2, 0.238, 0.909, **0.377** [0.250, 0.491] | 19/66/3, 0.224, 0.864, **0.355** [0.229, 0.463] | 19/62/3, 0.235, 0.864, **0.369** [0.245, 0.480] |
| hidden limitation | 2/11/5, 0.154, 0.286, **0.200** [0.000, 0.417] | 0/7/7, 0.000, 0.000, **0.000** | 0/12/7, 0.000, 0.000, **0.000** |
| conflicting (0 positives) | 0/0/0 | 0/0/0 | 0/0/0 |
| **Macro-F1** (4 flags) | **0.347** [0.229, 0.435] | **0.283** [0.186, 0.359] | **0.264** [0.161, 0.349] |
| **Micro-F1** | **0.346** [0.258, 0.426] (31/105/12) | **0.320** [0.233, 0.402] (28/104/15) | **0.307** [0.224, 0.389] (27/106/16) |
| Weighted F1 | 0.358 | 0.308 | 0.301 |
| Macro-F1, doc-cluster bootstrap (pre-registered, 10,000) | 0.347 [0.226, 0.453] | 0.283 [0.180, 0.367] | 0.264 [0.166, 0.345] |

The shipped arm, rescored by this script on the current `gold.json`, reproduces `results/b6_gold_scores.json` item1.primary/test exactly (macro 0.347 [0.229, 0.4346], micro 0.3464 [0.2576, 0.4262]; N-B6-8b).

**Paired difference from ModernBERT-large** (same 1,000 clause-bootstrap replicates; secondary, descriptive, no multiplicity correction):

| Block | InLegalBERT macro / micro | legal-bert macro / micro |
|---|---|---|
| primary/test (186) | -0.064 [-0.117, -0.002] / -0.026 [-0.064, 0.005] | -0.083 [-0.154, -0.012] / -0.040 [-0.079, -0.006] |
| primary/all (276) | -0.076 [-0.127, -0.021] / -0.016 [-0.043, 0.010] | -0.091 [-0.147, -0.030] / -0.034 [-0.064, -0.005] |
| primary/dev (90; 3 flags, used for no choice) | +0.022 [0.004, 0.043] / +0.025 [0.005, 0.046] | +0.010 [-0.017, 0.038] / +0.004 [-0.036, 0.036] |
| Daksh alone, test (187) | -0.081 [-0.144, -0.015] / -0.034 [-0.072, -0.000] | -0.102 [-0.180, -0.024] / -0.047 [-0.089, -0.009] |
| Amey alone, test (183; 3 flags) | -0.017 [-0.048, 0.007] / -0.017 [-0.046, 0.005] | -0.041 [-0.122, 0.006] / -0.010 [-0.039, 0.013] |

Absolute values per block (macro / micro, clause CI) are in the result file under `item1`. On the human dev split, where hidden limitation has only 2 positives and drops out of the average, the legal encoders are level with or slightly above ModernBERT-large (macro 0.618 and 0.607 against 0.596). The test-set gap comes from hidden limitation.

**Each seed alone, test, macro-F1** (descriptive): InLegalBERT 0.274 to 0.304; legal-bert 0.246 to 0.336. No single seed of either reaches the shipped mean-of-seeds 0.347.

## Viva answers

**Why ModernBERT-large and not a legal-domain encoder such as InLegalBERT or Legal-BERT?** We tested both with the same recipe (same silver data, hyperparameters, epoch selection on silver labels and five seeds; design committed before training, `32ef972`). On the 186 adjudicated human test clauses they reached macro-F1 0.283 [0.186, 0.359] and 0.264 [0.161, 0.349], against 0.347 [0.229, 0.435] for ModernBERT-large; on silver-dev, 0.765 and 0.780 against 0.827. Most of the test gap is hidden limitation, where neither legal encoder found any of the seven positives. With so few positives the differences are uncertain, but nothing favours the legal encoders, and the same ordering held in A3 entailment: ModernBERT-large 0.727, InLegalBERT 0.696, legal-bert 0.695 (N-A3-1, N-A3-2) (`results/b6_legal_encoders.json`).

**Was the test set used to choose anything?** No. The only choice in the recipe, the epoch, is made on silver-dev (two models' agreement). The human labels were read once, by the pre-specified scorer, after training finished. The human dev split is reported only as a description.

**Is InLegalBERT's Indian legal pre-training not a better fit for Indian policies?** Its pre-training is court judgments. Policy wording is contract and regulatory text, and on these flags domain pre-training did not help: on the three flags other than hidden limitation the three models were within 0.12 F1 of each other.

## Terminology

None changed.

## Records

HEADLINE_NUMBERS, section "C4 and B6 on two annotators", after N-B6-15:

| N-B6-16 | **Legal encoders, same recipe (RENC, review O1c), human test set (adjudicated), mean of 5 seeds, 0.50: macro-F1 InLegalBERT 0.283, legal-bert 0.264, against ModernBERT-large (shipped) 0.347; micro 0.320, 0.307, 0.346.** Per flag F1 (TP/FP/FN): InLegalBERT ambiguous 0.22 (4/25/3), discretionary 0.56 (5/6/2), undefined term 0.36 (19/66/3), hidden limitation 0.00 (0/7/7); legal-bert 0.22 (4/26/3), 0.47 (4/6/3), 0.37 (19/62/3), 0.00 (0/12/7). Paired macro difference from ModernBERT-large -0.064 [-0.117, -0.002] and -0.083 [-0.154, -0.012] | 186 clauses; macro [0.186, 0.359], [0.161, 0.349], [0.229, 0.435]; micro [0.233, 0.402], [0.224, 0.389], [0.258, 0.426] (clause bootstrap, 1,000) | `results/b6_legal_encoders.json`; `python scripts/score_b6_legal_encoders.py`; design `reports/review/RENC_design.md` |
| N-B6-17 | Legal encoders on silver-dev (two models' agreement, per-seed mean, 0.50): InLegalBERT 0.765 (sd 0.012), legal-bert 0.780 (sd 0.008), ModernBERT-large 0.827 (sd 0.006). 198 GPU minutes, peak 3.6 GB; weights deleted after scoring (sha256 kept) | 1,311 silver-dev; 5 seeds each | same → `arms` |

HEADLINE_NUMBERS N-GPU, append to "Not in this total": "the RENC legal encoders (10 runs, 198 GPU minutes, N-B6-17)".

PAPER_FACTS (B6 or supporting components): "Legal encoders with the B6 recipe (InLegalBERT, Legal-BERT) scored macro-F1 0.283 and 0.264 on the 186 human test clauses, against 0.347 for the shipped ModernBERT-large; neither found any of 7 hidden-limitation positives (N-B6-16)."

REPORT_FOR_REVIEW, B6 section: "Review O1c (28 Nov): InLegalBERT and legal-bert retrained with the B6 item 3 recipe and scored beside ModernBERT-large on the adjudicated human test set: 0.283 / 0.264 / 0.347 macro-F1; ModernBERT-large stays (`results/b6_legal_encoders.json`, `reports/review/RENC.md`)."

PROGRESS: "28 Nov RENC: legal encoders on B6 human test (O1c): InLegalBERT 0.283, legal-bert 0.264, ModernBERT-large 0.347 macro-F1; $0; weights deleted."

TASKS, LIMITATIONS: none.

## Blocked

Nothing.
