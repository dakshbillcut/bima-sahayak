# B6 dicey-terms clause classifier

**Purpose.** Flag clauses of Indian health-insurance wordings that may be ambiguous, discretionary, use an undefined
term, conflict with another clause, or hide a limitation. Research (B6) and the app's A3 "terms to watch": the mean
sigmoid probability of the five ModernBERT-large seeds of the **retrained** model (silver v2), precomputed for every
clause by `scripts/predict_b6_clauses.py` into `results/a3_clause_probs.json` (the first training's are kept in
`results/a3_clause_probs_v1.json`). **No flag is shown as a flag**: every kind is "possible" and provisional
(`docs/TERM_FLAGS.md`; HEADLINE N-B6-12, N-A3T-2).

**Status (28 Nov 2026, after the `lead/b6` merge `c1ae786`).** Two trainings exist. The **first** (silver v1, 12 Nov,
ModernBERT-large and InLegalBERT, 5 seeds each) is described in the sections below as it was. The **retrained** model
(silver v2, 27 Nov, ModernBERT-large only, 5 seeds) is the one shipped to A3. It follows the guideline check of lead
prompt section 2.4 item 3: both annotators mark all 11 human clauses containing "directly or indirectly" as
`ambiguous`, the pre-labels did so on 6 (Claude) and 4 (Gemini) of them, which is systematic by the pre-registered
rule, so the guideline's Changes section was fixed (`docs/TERM_LABELS.md`, 27 Nov), the 208 silver clauses with the
phrase relabelled `ambiguous` = 1 (170 train, 38 dev; `undefined_term` unchanged; the 300 human clauses untouched), and
ModernBERT-large retrained once (HEADLINE N-C4-4, N-B6-14; `reports/B6_dicey_terms.md` R3, R3b). Results on the two
annotators' labels are in "Evaluation on human labels (27 Nov)" below; they replace the one-reader results of the first
version of this card.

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
| human gold | 300 (102 dev, 198 test) | `data/benchmarks/b6/gold.json` | two annotators; interim gold test positives 6 / 5 / 13 / 0 / 3 on 183 clauses (`N-C4-3`; the one-reader prevalence `N-B6-5` is superseded) |
| silver v2 (retrain) | train and dev as above, relabelled | `data/benchmarks/b6/silver_{train,dev}_v2.json` | dev: 219 / 78 / 402 / 0 / 50 (`results/b6_gold_scores.json` → `silver_dev`) |

## Base models and training

`scripts/train_b6_classifier.py`: bases `law-ai/InLegalBERT` and `answerdotai/ModernBERT-large`; one multi-label head
over the five flags; binary cross-entropy with masked targets; lr 2e-5, batch 8 x accumulation 2, max length 512,
AdamW weight decay 0.01, OneCycle 10% warm-up; up to 4 epochs, macro-F1 at 0.5 on silver-dev after each, best epoch
kept, patience 2; seeds 0-4. ModernBERT-large best epoch 4 for every seed; InLegalBERT 3-4. Train time 141.6 min
(ModernBERT, 5 seeds) and 38.4 min (InLegalBERT); peak GPU memory 11.9 GB and 3.6 GB on the RTX A4000
(`results/b6_models_silver_dev.json`).

**Retrain (27 Nov, silver v2):** ModernBERT-large only, same script and settings, seeds 0-4; best epoch 4 for every
seed; 151.2 GPU minutes on the RTX A4000; silver-dev macro-F1 per seed mean **0.827** (sd 0.006)
(`results/b6_models_v2.json`; HEADLINE N-B6-13, N-B6-14).

## Evaluation on human labels, adjudicated gold (28 Nov)

Daksh and Amey settled 34 of the 36 disputed labels (`tools/term_review/adjudicated.csv`; 2 left blank stay out of the
gold for that flag; N-C4-6). `python scripts/run_b6_human_eval.py` → `results/b6_gold_scores.json`. Mean of the 5
seeds at 0.50; F1 from counts with a 95% clause bootstrap (1,000); macro / weighted / micro over flags with >= 5
positives, which on the test set are now all four shown flags (conflicting, 0 positives, listed separately).

**Retrained model (shipped), human test set, 186 clauses (HEADLINE N-B6-8b, N-B6-9b):**

| Flag | Test positives | TP | FP | FN | Precision | Recall | F1 [95%] |
|---|---|---|---|---|---|---|---|
| ambiguous | 7 | 4 | 25 | 3 | 0.14 | 0.57 | **0.22** [0.06, 0.40] |
| discretionary | 7 | 5 | 5 | 2 | 0.50 | 0.71 | **0.59** [0.22, 0.82] |
| undefined term | 22 | 20 | 64 | 2 | 0.24 | 0.91 | **0.38** [0.25, 0.49] |
| hidden limitation | 7 | 2 | 11 | 5 | 0.15 | 0.29 | **0.20** [0.00, 0.42] |
| conflicting | 0 | 0 | 0 | 0 | - | - | - |

Macro-F1 **0.347** [0.229, 0.435], weighted 0.358 [0.268, 0.453], micro **0.346** [0.258, 0.426] (document-cluster macro
[0.226, 0.453]). First training 0.348 / 0.361 / 0.350. Baselines (N-B6-11b): Sonnet 5.5 zero-shot 0.393, Claude
Haiku pre-labels 0.384, Gemini Flash-Lite 0.288; rule D4 reaches hidden-limitation F1 0.27 (2/6/5), above the
classifier's 0.20. No arm is distinguishable. Human dev (90 clauses, descriptive; N-B6-15): macro 0.596 over 3 flags,
with ambiguous partly built in (8 of 12 dev positives are the item 3 phrase clauses). **Thresholds (N-B6-12b):** still
none supported; only discretionary gets an out-of-fold prediction (1 of 3 correct).

## Evaluation on human labels (27 Nov; two annotators, interim gold; superseded 28 Nov by the section above)

Labels by Daksh and Amey, each made by hand (owner's statement, lead prompt L2), from the record page (L3). Kappa
between them: ambiguous 0.888, discretionary 0.774, undefined term 0.748, hidden limitation 0.488, not a clause 0.893
(N-C4-1). **Interim gold**, pre-registered before computing: per flag, the clauses both agree on; 30 clauses differ on
at least one flag and wait for the two to adjudicate (N-C4-2), so these numbers will move. Scoring:
`python scripts/score_b6_on_gold.py` → `results/b6_gold_scores.json`; F1 from counts with a 95% clause bootstrap (1,000);
the owner's macro / weighted / micro over flags with >= 5 positives (test: ambiguous, discretionary, undefined term;
hidden limitation (3) and conflicting (0) listed separately); mean of the 5 seeds at 0.50.

**Retrained model (shipped), human test set, 183 clauses (HEADLINE N-B6-8, N-B6-9):**

| Flag | Test positives | TP | FP | FN | Precision | Recall | F1 [95%] |
|---|---|---|---|---|---|---|---|
| ambiguous | 6 | 4 | 24 | 2 | 0.14 | 0.67 | **0.24** [0.06, 0.43] |
| discretionary | 5 | 4 | 5 | 1 | 0.44 | 0.80 | **0.57** [0.18, 0.83] |
| undefined term | 13 | 12 | 64 | 1 | 0.16 | 0.92 | **0.27** [0.15, 0.39] |
| hidden limitation (listed separately, 3 positives) | 3 | 1 | 11 | 2 | 0.08 | 0.33 | 0.13 [0.00, 0.40] |
| conflicting | 0 | 0 | 0 | 0 | - | - | - |

Owner macro-F1 **0.359** [0.211, 0.475], weighted 0.324 [0.227, 0.440], micro **0.292** [0.190, 0.385]; pre-registered
macro over the 4 flags with positives 0.302 [0.167, 0.425] (document-cluster), micro 0.276. The old one-reader macro
0.368 (N-B6-6) is beside it and **not comparable** (different labels; it included not-a-clause clauses).

- **First training on the same set (N-B6-10):** owner macro 0.362, weighted 0.327, micro 0.294; pre-registered 0.307.
  The retrain moved `ambiguous` F1 0.14 → 0.24 (test) and 0.15 → 0.37 (all 272 gold clauses) and `discretionary`
  0.67 → 0.57 (one clause); the averages are unchanged within noise. The `ambiguous` gain comes mostly from the phrase
  clauses the check was about, so it is partly built in.
- **Baselines on the same 183 clauses (N-B6-11):** Sonnet 5.5 zero-shot owner macro 0.397 / micro 0.326 ($0.264,
  198 calls); Claude Haiku 5.5 pre-labels 0.354 / 0.286; Gemini Flash-Lite pre-labels 0.318 / 0.233; rule detectors on
  their own flag: D1 undefined term F1 0.18 (9/79/4), D2 discretionary 0.33 (1/0/4), D3 conflicting 0/21/0 (no
  positives), D4 hidden limitation 0.00 (0/6/3). **No arm is distinguishable from another**; the classifier does not
  beat the pre-labels it was trained from.
- **Precision is the problem, not recall:** every model arm flags 4 to 6 times as many clauses as the people do.
- **Silver-dev** (two models' agreement, not people; N-B6-13): owner macro 0.830 (first) / **0.840** (retrained), micro
  0.854 / 0.859, against about 0.36 on people's labels. The A3 screen's silver-dev thresholds used until 27 Nov
  (ambiguous 0.63, others 0.50) give 0.341 / 0.284 on the human test set.

**Thresholds (N-B6-12):** chosen by 5-fold cross-validation grouped by document over all labelled clauses (259-268 per
flag), with a flag supported only if the 95% bootstrap interval of out-of-fold precision is above 0.80. **No flag
reaches 0.80 precision with >= 10 clauses above any threshold in any fold, nor on all 300, so no threshold is
supported**: `configs/term_flags.json` has `threshold_set: human_cv` and `threshold: null`, `supported: false` for every
flag, and A3 shows every kind only as "possible", provisional. Best precision with >= 10 above (descriptive, all 300):
ambiguous 0.52, discretionary 0.64, undefined term 0.20, hidden limitation 0.20. Hidden limitation (4 positives) and
discretionary (9) cannot meet the rule on this set at all.

## Evaluation of the first training (12 Nov; one reader, superseded)

- **Silver-dev** (agreement with the two models' consensus, not people; 1,311 texts; HEADLINE `N-B6-4`):
  ModernBERT-large macro-F1 0.821 (seed sd 0.006; discretionary 0.93, undefined 0.90, hidden limitation 0.75,
  ambiguous 0.70); InLegalBERT 0.751 (sd 0.010). "Conflicting" has no dev positives and is not scored.
- **Human test set, one reader (superseded 27 Nov by the section above; N-B6-6)** (198 clauses, mean of 5 ModernBERT
  seeds at 0.50): macro-F1 **0.368** over the four flags with test positives, against Claude pre-labels 0.399 and Gemini
  0.280. Per flag, from counts:

| Flag | Test positives | TP | FP | FN | Precision [95% CI] | Recall [95% CI] | F1 |
|---|---|---|---|---|---|---|---|
| discretionary | 6 | 6 | 5 | 0 | 0.545 [0.280, 0.787] | 1.000 [0.610, 1.000] | 0.706 |
| undefined term | 30 | 28 | 61 | 2 | 0.315 [0.228, 0.417] | 0.933 [0.787, 0.982] | 0.471 |
| hidden limitation | 7 | 2 | 13 | 5 | 0.133 [0.037, 0.379] | 0.286 [0.082, 0.641] | 0.182 |
| ambiguous | 8 | 2 | 25 | 6 | 0.074 [0.021, 0.234] | 0.250 [0.072, 0.591] | 0.114 |

  Precision and recall intervals are Wilson. These were the hub export of one labeller; superseded by the
  two-annotator record-page labels above.
- No flag reaches 0.80 precision on the human dev set with at least 10 predictions, so there is no display threshold
  (`N-B6-7`, superseded by the cross-validated `N-B6-12`, same conclusion).

## Known failures and limitations

- Does not hold up on human labels: not distinguishable from the Claude pre-labels it was trained from or a Sonnet
  5.5 zero-shot, and far below its silver-dev agreement (`docs/LIMITATIONS.md` Track B 27).
- The gold is interim until the two annotators adjudicate their 30 disagreements; the 300 are a stratified sample, so
  their precision and recall are not library-wide figures.
- Silver labels from two LLM families that agree only moderately; "conflicting" has 13 agreed positives, too few to
  learn (LIMITATIONS item 18).
- Hidden limitation and ambiguous are rare in the human set (2.7% and 6%), so their precision intervals are wide.

## Weights

**Retrained (shipped, silver v2):** saved, 5 ModernBERT-large best-epoch models, **7.4 GB**, at
`C:\Users\dc163\Desktop\bima-sahayak\models\b6_v2\ModernBERT-large-s{0..4}\` (gitignored; checked present 28 Nov).
sha256 per seed in `results/b6_models_v2.json` (`weights_sha256`); predict with
`B6_MODELS=models/b6_v2 B6_RECORDS=runs/b6_model_v2 B6_SILVER=v2 python scripts/predict_b6_clauses.py`. Run records: `C:\Users\dc163\Desktop\bima-sahayak\runs\b6_b6_model_v2\*.json` (copied from the `lead/b6`
worktree, 28 Nov; checked present).

**First training (silver v1):** saved: **yes**, all 10 best-epoch models (safetensors, tokenizer, config), 9.4 GB, at
`C:\Users\dc163\Desktop\bima-sahayak\models\b6\{InLegalBERT,ModernBERT-large}-s{0..4}\` (moved from `bima-trackB`, which
was removed on 28 Nov; checked present). sha256 per seed in
`results/b6_models_silver_dev.json` (`weights_sha256`); `scripts/predict_b6_clauses.py` checks them before use (path
from `B6_MODELS`). Run records: `C:\Users\dc163\Desktop\bima-sahayak\runs\trackB_b6_model\*.json`. Not in git or on Hugging
Face.
