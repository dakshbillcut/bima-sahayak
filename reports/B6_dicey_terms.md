# B6 dicey terms: human labels (C4) and the clause classifier's reporting

Branch `lead/b6`, started 27 Nov 2026. Lead prompt section 2.2 (C4 part) and section 2.4 (items 1 to 5),
owner decisions L2, L3 and L12.

**How to read this file.** Each methods section below was committed **before** the numbers it describes
were computed (the commit that adds a section's results comes after the commit that adds its method;
`git log -- reports/B6_dicey_terms.md` shows the order). Changes to a method after it was committed go
under "Amendments" at the end, dated, with the reason, before the affected numbers are computed.

## Summary (28 Nov 2026, adjudicated gold)

* **C4:** Daksh v. Amey kappa (before adjudication) ambiguous 0.89, discretionary 0.77, undefined term
  0.75, hidden limitation 0.49, not a clause 0.89; positive agreement (F1) 0.90, 0.78, 0.77, 0.50, 0.90.
  The two settled 34 of the 36 disputed labels on 30 clauses (`tools/term_review/adjudicated.csv`); 2
  stay blank and out of the gold for that flag. Test positives now ambiguous 7, discretionary 7,
  undefined term 22, hidden limitation 7, conflicting 0 (186 clauses).
* **Classifier on the human test set** (retrained, shipped), 0.50: macro-F1 **0.347** [0.229, 0.435],
  weighted 0.358, micro **0.346** [0.258, 0.426], over the four flags that now have >= 5 positives (the
  owner's and the pre-registered flag sets now coincide). Per flag F1 (P, R): ambiguous 0.22 (0.14,
  0.57), discretionary 0.59 (0.50, 0.71), undefined term 0.38 (0.24, 0.91), hidden limitation 0.20
  (0.15, 0.29). No different from the Claude pre-labels (0.384), a Sonnet 5.5 zero-shot (0.393) or the
  first training (0.348); Gemini 0.288. Rule detectors are lower on their own flags, except D4 on hidden
  limitation (F1 0.27, P 0.25, R 0.29; the classifier 0.20).
  Human dev (descriptive, 90 clauses): 0.596 over 3 flags. Silver-dev: 0.84.
* **Thresholds:** by grouped cross-validation over all labelled clauses, no flag is supported (only
  `discretionary` gets an out-of-fold prediction: 1 of 3 correct); **A3 still shows every dicey-wording
  flag only as "possible", provisional.**
* **Guideline:** unchanged from 27 Nov ("directly or indirectly" earns `ambiguous`).

## Summary (27 Nov 2026, interim gold; superseded 28 Nov by the adjudicated gold above)

* **C4:** Daksh v. Amey kappa ambiguous 0.89, discretionary 0.77, undefined term 0.75, hidden limitation
  0.49, not a clause 0.89; positive agreement (F1) 0.90, 0.78, 0.77, 0.50, 0.90. 30 clauses to
  adjudicate (`tools/term_review/ADJUDICATE.md`, about 45 to 60 minutes for the two together). Until
  then the gold is the pre-registered interim rule (clauses they agree on, per flag).
* **Classifier on the human test set** (retrained, shipped): macro-F1 0.36 (flags with >= 5 positives),
  micro 0.29; no different from the LLM pre-labels (0.35) or a Sonnet 5.5 zero-shot (0.40); rule
  detectors lower. Silver-dev (models' agreement): 0.84. The old 0.37 (one reader) is superseded.
* **Thresholds:** by grouped cross-validation over all 300, no flag reaches 0.80 precision anywhere;
  **no flag is supported, so A3 shows every dicey-wording flag only as "possible", provisional.**
* **Guideline:** "directly or indirectly" is `ambiguous` for both people on all 11 clauses; the
  pre-labels under-marked it, so the guideline and silver labels were fixed and the model retrained once
  (`ambiguous` F1 0.14 → 0.24 on test; averages unchanged).

## 0. What is being evaluated

* **Classifier.** B6's ModernBERT-large clause classifier, the mean sigmoid probability of the five
  seeds (`scripts/train_b6_classifier.py`, trained on silver labels: the clauses where the two
  pre-labelling families agree; 7,157 train / 1,311 silver-dev texts; the 300 human-labelled texts and
  their near-duplicates were removed from training by `scripts/build_b6_silver.py`). Probabilities for
  every distinct clause text are in `results/a3_clause_probs.json` (`scripts/predict_b6_clauses.py`).
* **Pre-labels.** Claude Haiku 5.5 (effort low) and Gemini 2.5 Flash-Lite, the same zero-shot prompt
  (`docs/prompts/B6_term_prelabel.md`), on every distinct clause text (`runs/b6/full/*.jsonl`).
* **Human labels (C4).** 300 distinct clause texts (`tools/term_review/gold_sample.json`), stratified
  by pre-label agreement (100 both-flagged-and-agree, 100 both-clear, 100 disagree; insurers in
  proportion), split 102 dev / 198 test before anyone labelled them. Labelled blind (pre-labels not
  shown) on the record page "Bima Sahayak Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`) by **Daksh**
  and **Amey**, each by hand (owner's statement, L2); exports
  `tools/term_review/term_labels_Daksh.csv` and `term_labels_Amey.csv` (L3, `tools/AMEY_EXPORT_NOTE.md`).
  The guideline is `docs/TERM_LABELS.md`.
* **Superseded.** Commit `387f786` imported a different, single-reader export (the hub set) and
  reported macro-F1 0.368 on the human test set. Its outputs are kept in
  `results/superseded/b6_hub_387f786/`.

## 1. C4: agreement between the two annotators (method, fixed before computing)

* **Kappa.** Cohen's kappa per flag (`ambiguous`, `discretionary`, `undefined_term`, `conflicting`,
  `hidden_limitation`, `not_a_clause`), Daksh v. Amey, on all 300 clauses and on dev (102) and test
  (198) separately. Every clause counts (no exclusions) because kappa measures agreement on the task as
  the annotators saw it. Kappa is undefined when both annotators give one value to every clause
  (expected agreement 1); it is then reported as undefined with the counts.
* **Interval.** 95% percentile bootstrap, resampling **documents** (the clause's source document,
  the prefix of its `clause_id`; 87 documents), 10,000 resamples, seed 20261127, with
  `bima.eval.stats.cluster_bootstrap`. Resamples where kappa is undefined are dropped (the count is
  recorded).
* Also reported: each annotator's positives per flag, raw agreement, and the number of clauses on
  which the two disagree on at least one flag.

### 1.1 Interim gold rule until adjudication (pre-registered here, before computing)

"Adjudicated gold labels" need Daksh and Amey to settle their disagreements together. Until they do:

1. **Primary gold (interim).** For each flag separately, a clause's gold label is the value both
   annotators gave. A clause on which they **disagree on that flag** is excluded **for that flag only**
   (it still counts for the flags they agree on). The excluded count is reported per flag and split.
2. **Not a clause.** A clause that **either** annotator marked `not_a_clause` is excluded from every
   flag's gold set: the guideline excludes such clauses from the classifier's test set, and when only
   one person marked it, that person did not judge its flags, so there is no two-person agreement on
   them. The count is reported.
3. **Sensitivity.** Every model result is also computed against **each annotator alone** (Daksh's
   labels; Amey's labels), excluding only the clauses that annotator marked `not_a_clause`.
4. **Drop-in adjudication.** `scripts/import_term_review.py` writes the disagreement list to
   `tools/term_review/adjudication_queue.csv`: one row per clause with at least one disagreement
   (including `not_a_clause`), the clause text, both annotators' values, spans and notes, and the label
   columns pre-filled where they agree and **blank** where they disagree. Filling the blanks and saving
   the file as `tools/term_review/adjudicated.csv` makes it the gold for those clauses: the importer then
   takes the adjudicated value for every disagreement, and the primary gold becomes the adjudicated
   labels (a cell left blank stays excluded). Everything re-runs with one command:
   `python scripts/run_b6_human_eval.py`.

## 2. Section 2.4 methods (fixed before computing; lead prompt 2.4 items 1 to 5)

Common to every item: the gold labels are the interim primary gold of §1.1 (or the adjudicated labels
once they exist); "the test set" is the 198 test clauses; intervals are 95%. **Document-cluster
bootstrap** below means `bima.eval.stats`-style percentile bootstrap resampling source documents, 10,000
resamples, seed 20261127. F1 = 2TP / (2TP + FP + FN); it is 0 when TP = 0 and FP + FN > 0, and
undefined when TP + FP + FN = 0 (such a flag is dropped from that bootstrap replicate's macro).

**A caveat that applies to every number on the 300.** The sample is stratified: both-flagged and
both-clear clauses make up a third each, against 14% and 10% of the 9,250 eligible texts; clauses
the two families disagree on make up a third, against 76%. Precision and recall on the sample are
therefore not library-wide figures. Where a number is used as a promise to users (the 0.80 precision
of item 2), a stratum-weighted estimate is required as well (weights N_stratum / 100: disagree
70.46, both-flagged 12.86, both-clear 9.18; `gold_sample.json` → `strata`).

### 2.1 Item 1: per-flag results with counts

* **Model and cut.** The classifier (mean of five seeds) at probability 0.50.
* **Primary set.** The test set. For each flag: positives, predicted positives, TP, precision
  (Wilson interval), recall (Wilson interval), F1 (document-cluster bootstrap interval).
* **Macro-F1.** The mean of per-flag F1 over the flags with at least one positive in the scored set;
  `conflicting` is left out if it has fewer than 5 positives. The same flag set is used for every arm
  compared (classifier, both pre-label families, the LLM zero-shot of item 4), so the macros are
  comparable. **Micro-F1:** TP, FP and FN pooled over the same flags. Both with document-cluster
  bootstrap intervals (the flag set is fixed from the full set, not re-chosen per replicate).
* **Beside them: the old macro, 0.368** (`387f786`: hub set, one reader, test set, not-a-clause clauses
  included, flags with at least one test positive). It is shown for reference only; the label sets
  differ, so the difference is not a measured change of the model.
* **Secondary.** (a) All 300 clauses at 0.50: nothing was fitted on the 300 at 0.50, so they are a
  held-out set too. (b) Against each annotator alone (§1.1, item 3), on the test set.

### 2.2 Item 2: thresholds from all the labelled data

* **Flags.** The four A3 shows: `ambiguous`, `discretionary`, `undefined_term`, `hidden_limitation`
  (`conflicting` has no silver positives and is not shown, docs/TERM_FLAGS.md §2).
* **Rule (docs/TERM_FLAGS.md §2, unchanged).** The lowest t in 0.50, 0.51, ..., 0.99 at which precision
  is at least 0.80 with at least 10 clauses at or above t. No such t: no threshold.
* **Cross-validation over all 300** (clauses with a gold label for the flag). Five folds **grouped by
  document** (a document's clauses stay in one fold): document ids sorted, shuffled with seed 20261127,
  dealt round-robin. For each fold the rule is applied to the other four folds, and the chosen
  threshold (or none: nothing shown) is applied to the held-out fold. The out-of-fold (OOF) predictions
  are pooled over the 300: OOF predicted count, OOF precision, OOF recall.
* **Bootstrap interval for precision.** Document-cluster bootstrap of the OOF precision, computed two
  ways: on the sample (unweighted) and stratum-weighted (above). The interval covers sampling of
  clauses and documents, not the variation from re-choosing thresholds; that is shown separately
  (robustness: OOF precision over 20 other fold seeds, min and max; not used for the decision).
* **Threshold handed to the product.** The rule applied to all 300.
* **Supported (0.80 precision promised) only if all hold:** (a) the rule on all 300 gives a threshold;
  (b) at least 10 OOF predictions; (c) the lower end of the 95% interval of OOF precision is at least
  0.80, **both** unweighted **and** stratum-weighted. Every other flag stays "possible": no threshold,
  every clause from 0.50 up is shown as "possible", and the flag keeps the "provisional" label.

### 2.3 Item 3: the "directly or indirectly" guideline check

* **Why.** `docs/TERM_LABELS.md` puts the Care Health exclusion preamble ("directly or indirectly due
  to") under `ambiguous` in the worked examples, while rule 3 says an open term such as "directly or
  indirectly" in standard IRDAI wording is flagged, which with rule 5 points to `undefined_term`.
* **Clauses.** Of the 300, those whose text matches `directly\s+or\s+indirectly` (case-insensitive).
  Counted from the texts alone, before any label was looked at: **11** (8 dev, 3 test). Each scored on
  the clauses with a primary gold label for the flag.
* **Comparison.** For `ambiguous` and `undefined_term`: each pre-label family's label against the gold,
  discordant clauses counted by direction (over: pre-label 1, human 0; under: pre-label 0, human 1).
  Also reported, descriptive only: the same against each annotator alone, and the silver labels' rates
  of both flags on the silver train and dev clauses with the phrase (170 + 38).
* **"Systematically differ"** (descriptive rule; with 11 clauses no test has power): for a flag, **both**
  families each have at least 3 discordant clauses against the gold, and at least 80% of each family's
  discordant clauses go the same direction, the same direction for both families.
* **If they do:** (i) a dated entry in the guideline's Changes section stating how the phrase is
  labelled, in the direction of the human labels, reconciling the worked example with rule 3;
  (ii) relabel the pre-labels deterministically: in `silver_train.json` and `silver_dev.json`, every
  clause with the phrase gets that flag set to 1 (pre-labels under-mark) or masked to -1, no loss
  (pre-labels over-mark: the phrase alone no longer earns the flag, other words might), written as
  `silver_train_v2.json` / `silver_dev_v2.json` beside the originals; (iii) retrain **once**:
  ModernBERT-large, seeds 0 to 4, the first training's hyperparameters and epoch selection, under the
  GPU lock; (iv) predict the 300 and every distinct clause text; (v) report items 1 and 2 before and
  after. The retrained model replaces the first in A3 **whatever its score**, because the corrected
  guideline defines the target; choosing by the human-set score would tune on it.
* **If they do not:** no guideline change and no retraining; the comparison is reported.

### 2.4 Item 4: baselines on the human test set

* **The four rule detectors**, the document-level detectors of `bima.parsing.dispute_signals`
  (`reports/06_disputeproneness.md`) adapted to one clause, each mapped to one flag (fixed here):
  * **D1 → `undefined_term`:** the clause contains a Title-Case term (D1's pattern and stop list,
    at least 8 characters) that occurs at least twice in the clause's document and is not defined
    there (D1's matching rule against terms introduced by "means", "shall mean", "refers to" or "is
    defined as"). Deviation from D1: definitions are collected from every clause of the document,
    since clause segmentation does not keep the Definitions section's bounds.
  * **D2 → `discretionary`:** any of D2's six discretionary formulations matches the clause.
  * **D3 → `conflicting`:** the clause cross-references another numbered clause (D3's reference
    pattern). One clause cannot carry D3's chain depth; a cross-reference is where a conflict between
    two clauses can arise.
  * **D4 → `hidden_limitation`:** the clause restates a standard IRDAI exclusion's subject (D4's title
    key, `data/reference/irdai_standard_exclusions.csv`) without citing its Excl code.

  Scored on the test set with item 1's per-flag metrics, each detector on its own flag. A flag with no
  positives gets only its predicted count. No macro (each detector covers one flag).
* **LLM zero-shot:** Claude **Sonnet 5.5** (larger than the pre-labels' Haiku 5.5), the pre-label system
  prompt and prompt unchanged (zero-shot, no examples; `bima.models.term_prelabel`), effort low,
  Message Batches API, max_tokens 1,200, one request per test clause (198), one run, no retries; a failed
  or unparseable response counts as "no flags" and is counted. Charged to `B6_termrisk`. Conservative
  estimate before submitting: prompt characters / 4 at $1/M input plus 198 x 1,200 output tokens at
  $5/M (batch prices from the ledger). **If the estimate exceeds what is left on the cap, stop** and
  report it as an owner item; no money is moved between caps. Scored like the classifier (per flag,
  the macro on item 1's flag set, micro).
* **Pre-labels** (Haiku 5.5, Flash-Lite): scored the same way, as before.

### 2.5 Item 5: hand-off to A3

* `configs/term_flags.json`: `threshold_set` becomes `human_cv`; per flag, the threshold from §2.2 (or
  null), whether it is supported, the OOF precision and both intervals. `precision_target` stays 0.80.
* `scripts/build_term_flags.py` takes the per-flag thresholds from the config. A supported flag: at or
  above its threshold "flag", 0.50 up to it "possible". An unsupported flag: no threshold, everything
  from 0.50 up "possible".
* `/api/terms` and the Terms screen: "provisional" is dropped **only** for supported flags and kept on
  the others; the banner no longer says the threshold was set on model labels.

## Results

### R1. C4 agreement, the interim gold (27 Nov) and the adjudicated gold (28 Nov 2026)

`python scripts/import_term_review.py tools/term_review/term_labels_Daksh.csv tools/term_review/term_labels_Amey.csv`
→ `results/b6_gold.json`, `data/benchmarks/b6/gold.json`, `tools/term_review/adjudication_queue.csv`.
300 clauses, 87 documents, both annotators labelled all 300. Intervals: document-cluster bootstrap.

| Flag | Daksh + | Amey + | Both + | Raw agreement | Kappa, all 300 | Kappa dev (102) | Kappa test (198) |
|---|---|---|---|---|---|---|---|
| ambiguous | 21 | 17 | 17 | 0.987 | **0.888** [0.763, 0.977] | 0.951 [0.848, 1.0] | 0.793 [0.483, 1.0] |
| discretionary | 11 | 12 | 9 | 0.983 | **0.774** [0.500, 0.944] | 0.712 [0.265, 1.0] | 0.828 [0.490, 1.0] |
| undefined_term | 30 | 27 | 22 | 0.957 | **0.748** [0.593, 0.872] | 0.796 [0.557, 0.957] | 0.719 [0.533, 0.877] |
| conflicting | 0 | 1 | 0 | 0.997 | 0.0 (one positive, Amey's) | undefined (no positives) | 0.0 |
| hidden_limitation | 11 | 5 | 4 | 0.973 | **0.488** [0.148, 0.743] | 0.493 [0.0, 1.0] | 0.486 [-0.008, 0.768] |
| not_a_clause | 24 | 27 | 23 | 0.983 | **0.893** [0.764, 0.976] | 0.954 [0.821, 1.0] | 0.836 [0.647, 0.965] |

* **Disagreements:** 30 clauses differ on at least one flag (undefined_term 13, hidden_limitation 8,
  discretionary 5, not_a_clause 5, ambiguous 4, conflicting 1). They are listed, with both people's
  values, spans and notes, in `tools/term_review/adjudication_queue.csv` for Daksh and Amey to settle
  together (owner item; about 1.5 to 2 minutes a clause, so **45 to 60 minutes** for the two together).
* **Interim primary gold** (§1.1; **superseded 28 Nov** by the adjudicated gold below): 28 clauses out because either person marked them not a clause
  (13 dev, 15 test). Per flag, labelled clauses / positives / excluded for a disagreement:

| Flag | All 300 | Dev | Test |
|---|---|---|---|
| ambiguous | 268 / 17 / 4 | 88 / 11 / 1 | 180 / 6 / 3 |
| discretionary | 268 / 9 / 4 | 87 / 4 / 2 | 181 / 5 / 2 |
| undefined_term | 259 / 22 / 13 | 85 / 9 / 4 | 174 / 13 / 9 |
| conflicting | 271 / 0 / 1 | 89 / 0 / 0 | 182 / 0 / 1 |
| hidden_limitation | 266 / 4 / 6 | 87 / 1 / 2 | 179 / 3 / 4 |

* For comparison, the two pre-label families agreed with each other far less on the same flags
  (N-B6-2: ambiguous 0.21, undefined 0.38, discretionary 0.50, hidden limitation 0.07; 10,951 texts).
* Positives are few: on the test set 13 undefined_term, 6 ambiguous, 5 discretionary, 3
  hidden_limitation, 0 conflicting (interim). Every per-flag number below carries that.

**Adjudicated gold (28 Nov 2026).** Daksh and Amey settled the disagreements together on the
adjudication page; the export is `tools/term_review/adjudicated.csv` (30 clauses) with their notes in
`tools/term_review/adjudication_notes.json` (`031223a`). Of the 36 disputed labels, 24 were settled to 1
(undefined_term 12, hidden_limitation 5, discretionary 4, ambiguous 2, not_a_clause 1), 10 to 0
(not_a_clause 4, hidden_limitation 3, ambiguous 1, conflicting 1, undefined_term 1), and 2 were left blank
on purpose (`7448033a02e0396a` discretionary, dev; `fe7713587299e1cb` ambiguous, test), which stay out of
the gold for that flag only. `python scripts/run_b6_human_eval.py` → `results/b6_gold.json`
(`adjudicated_file: adjudicated.csv`, `still_open_after_adjudication: 2`). Kappa and positive agreement
above are unchanged: they measure the two people before adjudication. 24 clauses are out as not a clause
(12 dev, 12 test). Per flag, labelled clauses / positives / excluded (left blank):

| Flag | All 300 | Dev | Test |
|---|---|---|---|
| ambiguous | 275 / 19 / 1 | 90 / 12 / 0 | 185 / 7 / 1 |
| discretionary | 275 / 12 / 1 | 89 / 5 / 1 | 186 / 7 / 0 |
| undefined_term | 276 / 34 / 0 | 90 / 12 / 0 | 186 / 22 / 0 |
| conflicting | 276 / 0 / 0 | 90 / 0 / 0 | 186 / 0 / 0 |
| hidden_limitation | 276 / 9 / 0 | 90 / 2 / 0 | 186 / 7 / 0 |

* On the test set `hidden_limitation` now has 7 positives (interim 3), so it joins the owner's averages
  (flags with >= 5 positives); only `conflicting` (0) is listed separately.
* The pre-labels against the adjudicated gold, all labelled clauses (`results/b6_gold.json` →
  `prelabel_vs_gold_*`; TP/FP/FN, P, R, F1): Claude ambiguous 10/42/9, 0.19, 0.53, 0.28; discretionary
  11/6/1, 0.65, 0.92, 0.76; undefined_term 32/91/2, 0.26, 0.94, 0.41; hidden_limitation 7/45/2, 0.13,
  0.78, 0.23; conflicting 0/5/0. Gemini 6/40/13, 0.13, 0.32, 0.18; 8/5/4, 0.62, 0.67, 0.64; 27/96/7,
  0.22, 0.79, 0.34; 3/16/6, 0.16, 0.33, 0.21; conflicting 0/0/0.

### R1b. C4 positive agreement beside kappa (owner's F1 rule)

F1 of Amey against Daksh per flag (symmetric), TP / FP / FN with Daksh as reference, 95% clause
bootstrap (1,000). `results/b6_gold.json` → `kappa.<flag>.<split>.positive_agreement`.

| Flag | All 300 | Dev | Test |
|---|---|---|---|
| ambiguous | 17/0/4, **0.895** [0.769, 0.978] | 0.957 [0.833, 1.0] | 0.800 [0.444, 1.0] |
| discretionary | 9/3/2, **0.783** [0.546, 0.938] | 0.727 [0.333, 1.0] | 0.833 [0.500, 1.0] |
| undefined_term | 22/5/8, **0.772** [0.625, 0.879] | 0.818 [0.571, 0.966] | 0.743 [0.552, 0.889] |
| hidden_limitation | 4/1/7, **0.500** [0.154, 0.750] | 0.500 [0.0, 1.0] | 0.500 [0.0, 0.800] |
| not_a_clause | 23/4/1, **0.902** [0.800, 0.971] | 0.960 [0.857, 1.0] | 0.846 [0.640, 0.968] |
| conflicting | 0/1/0, 0.0 (Amey's single positive) | undefined | 0.0 |

### R3. The "directly or indirectly" check (§2.3; computed 27 Nov, before any model score)

The 11 phrase clauses (8 dev, 3 test); none is excluded from the gold for `ambiguous` or
`undefined_term`, and none was called not a clause.

| | Human gold (both agree on all 11) | Claude Haiku 5.5 pre-label | Gemini Flash-Lite pre-label |
|---|---|---|---|
| `ambiguous` = 1 | **11 / 11** | 6 / 11 (under 5, over 0) | 4 / 11 (under 7, over 0) |
| `undefined_term` = 1 | 2 / 11 | 7 / 11 (over 5, under 0) | 4 / 11 (over 2, under 0) |

* **Systematic, on `ambiguous`:** both families have at least 3 discordant clauses (5 and 7), all in
  the same direction (the pre-labels under-mark it). On `undefined_term` Claude over-marks 5 times but
  Gemini differs on only 2 clauses, so it does not meet the rule. The 8 dev clauses alone give the same
  verdict (Claude under 3 of 3 discordant, Gemini under 4 of 4).
* The silver labels the classifier was trained on: of the 208 silver clauses with the phrase (170
  train, 38 dev), `ambiguous` is 1 on 42, 0 on 51 and masked on 115.
* 11 of the 17 human `ambiguous` positives on the 300 (3 of the 6 on test) are phrase clauses: the
  human `ambiguous` label is largely this phrase. On the adjudicated gold: 11 of 19 (3 of 7 on test; 8 of
  the 12 on dev). The 11 phrase clauses' labels did not change (none was disputed on either flag).
* **Action (as pre-registered):** the guideline's Changes section now says the phrase earns
  `ambiguous` (`docs/TERM_LABELS.md`, 27 Nov entry); the silver labels are relabelled (`ambiguous` = 1
  on all 208 phrase clauses, `undefined_term` unchanged); ModernBERT-large is retrained once (seeds 0 to
  4). Caveat: the check looked at 3 test clauses' labels; the dev clauses alone give the same decision,
  and the relabel touches only silver training clauses, never the 300.

### R2. Items 1, 4 and 6 on the adjudicated gold (28 Nov 2026)

`python scripts/run_b6_human_eval.py` (step `score_b6_on_gold.py`) → `results/b6_gold_scores.json`
(`item1`; `gold`: adjudicated primary). Layout as in the interim section below: each cell TP/FP/FN,
precision, recall, **F1** [95% clause bootstrap, 1,000]; the pre-registered document-cluster intervals
(10,000) are in the file (`f1_ci`) and shown for the primary blocks' pre-registered averages. On the test
set the owner's flag set (>= 5 positives) and the pre-registered one (>= 1 positive, `conflicting` out)
are now the same four flags, so the two macros coincide. The pre-label rows (`runs/b6/full/*.jsonl`) were
restored from the B6 run's checkout (sha256 `5a0d6096...` Claude, `55408f82...` Gemini; 11,447 rows each;
every summary field of `results/b6_prelabels_full.json` recomputed from them matches). The Sonnet 5.5
zero-shot rows are reused, not re-bought (no spend).

**primary/test: 186 clauses; positives {'ambiguous': 7, 'discretionary': 7, 'undefined_term': 22, 'conflicting': 0, 'hidden_limitation': 7}; owner-average flags ['ambiguous', 'discretionary', 'hidden_limitation', 'undefined_term']**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 2/22/5: P 0.08 R 0.29 F1 **0.13** [0.00, 0.29] | 6/5/1: P 0.55 R 0.86 F1 **0.67** [0.33, 0.89] | 21/66/1: P 0.24 R 0.95 F1 **0.39** [0.26, 0.50] | 0/0/0: P - R - F1 **-** | 2/10/5: P 0.17 R 0.29 F1 **0.21** [0.00, 0.43] | 0.348 [0.242, 0.431] / 0.361 [0.265, 0.459] / 0.350 [0.265, 0.429] | 0.348 [0.248, 0.440] / 0.350 [0.263, 0.438] |
| Classifier, retrained (shipped) | 4/25/3: P 0.14 R 0.57 F1 **0.22** [0.06, 0.40] | 5/5/2: P 0.50 R 0.71 F1 **0.59** [0.22, 0.82] | 20/64/2: P 0.24 R 0.91 F1 **0.38** [0.25, 0.49] | 0/0/0: P - R - F1 **-** | 2/11/5: P 0.15 R 0.29 F1 **0.20** [0.00, 0.42] | 0.347 [0.229, 0.435] / 0.358 [0.268, 0.453] / 0.346 [0.258, 0.426] | 0.347 [0.226, 0.453] / 0.346 [0.253, 0.439] |
| Pre-labels, Claude Haiku 5.5 | 4/30/3: P 0.12 R 0.57 F1 **0.20** [0.05, 0.35] | 6/6/1: P 0.50 R 0.86 F1 **0.63** [0.29, 0.86] | 20/60/2: P 0.25 R 0.91 F1 **0.39** [0.27, 0.50] | 0/3/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 6/25/1: P 0.19 R 0.86 F1 **0.32** [0.12, 0.49] | 0.384 [0.281, 0.459] / 0.387 [0.303, 0.482] / 0.360 [0.271, 0.442] | 0.384 [0.292, 0.459] / 0.360 [0.273, 0.443] |
| Pre-labels, Gemini Flash-Lite | 2/26/5: P 0.07 R 0.29 F1 **0.11** [0.00, 0.27] | 4/4/3: P 0.50 R 0.57 F1 **0.53** [0.14, 0.80] | 15/62/7: P 0.19 R 0.68 F1 **0.30** [0.18, 0.42] | 0/0/0: P - R - F1 **-** | 2/11/5: P 0.15 R 0.29 F1 **0.20** [0.00, 0.42] | 0.288 [0.163, 0.370] / 0.293 [0.198, 0.386] / 0.272 [0.188, 0.358] | 0.288 [0.175, 0.380] / 0.272 [0.188, 0.350] |
| Zero-shot, Claude Sonnet 5.5 | 4/34/3: P 0.11 R 0.57 F1 **0.18** [0.04, 0.33] | 6/5/1: P 0.55 R 0.86 F1 **0.67** [0.31, 0.89] | 21/50/1: P 0.30 R 0.95 F1 **0.45** [0.32, 0.57] | 0/9/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 4/18/3: P 0.18 R 0.57 F1 **0.28** [0.07, 0.50] | 0.393 [0.290, 0.476] / 0.413 [0.327, 0.511] / 0.378 [0.295, 0.462] | 0.393 [0.298, 0.469] / 0.378 [0.291, 0.458] |
| Rule D1 |  |  | 13/82/9: P 0.14 R 0.59 F1 **0.22** [0.12, 0.32] |  |  | 0.222 [0.121, 0.321] / 0.222 [0.121, 0.321] / 0.222 [0.121, 0.321] | - |
| Rule D2 |  | 1/0/6: P 1.00 R 0.14 F1 **0.25** [0.00, 0.67] |  |  |  | 0.250 [0.000, 0.667] / 0.250 [0.000, 0.667] / 0.250 [0.000, 0.667] | - |
| Rule D3 |  |  |  | 0/22/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 2/6/5: P 0.25 R 0.29 F1 **0.27** [0.00, 0.55] | 0.267 [0.000, 0.546] / 0.267 [0.000, 0.546] / 0.267 [0.000, 0.546] | - |

**primary/dev (descriptive, added 28 Nov; see Amendments).** The 300 and their near-duplicates were never
trained on, and no threshold was fitted on dev at 0.50, so dev is held out for the classifier as well. But
8 of the 12 dev `ambiguous` positives are "directly or indirectly" clauses, whose labels decided the item 3
relabel, so the retrained model's dev `ambiguous` F1 is partly built in. No zero-shot row (it ran on test
only).

**primary/dev: 90 clauses; positives {'ambiguous': 12, 'discretionary': 5, 'undefined_term': 12, 'conflicting': 0, 'hidden_limitation': 2}; owner-average flags ['ambiguous', 'discretionary', 'undefined_term']**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 2/12/10: P 0.14 R 0.17 F1 **0.15** [0.00, 0.37] | 4/0/1: P 1.00 R 0.80 F1 **0.89** [0.50, 1.00] | 12/35/0: P 0.26 R 1.00 F1 **0.41** [0.24, 0.55] | 0/0/0: P - R - F1 **-** | 2/4/0: P 0.33 R 1.00 F1 **0.50** [0.00, 0.86] | 0.483 [0.318, 0.594] / 0.385 [0.235, 0.523] / 0.383 [0.247, 0.505] | 0.487 [0.295, 0.601] / 0.392 [0.266, 0.512] |
| Classifier, retrained (shipped) | 8/12/4: P 0.40 R 0.67 F1 **0.50** [0.26, 0.69] | 4/0/1: P 1.00 R 0.80 F1 **0.89** [0.50, 1.00] | 12/36/0: P 0.25 R 1.00 F1 **0.40** [0.24, 0.55] | 0/0/0: P - R - F1 **-** | 2/4/0: P 0.33 R 1.00 F1 **0.50** [0.00, 0.86] | 0.596 [0.438, 0.700] / 0.526 [0.408, 0.634] / 0.475 [0.354, 0.588] | 0.572 [0.374, 0.693] / 0.477 [0.360, 0.580] |
| Pre-labels, Claude Haiku 5.5 | 6/12/6: P 0.33 R 0.50 F1 **0.40** [0.16, 0.63] | 5/0/0: P 1.00 R 1.00 F1 **1.00** [1.00, 1.00] | 12/31/0: P 0.28 R 1.00 F1 **0.44** [0.26, 0.60] | 0/2/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 1/20/1: P 0.05 R 0.50 F1 **0.09** [0.00, 0.26] | 0.612 [0.506, 0.702] / 0.518 [0.379, 0.645] / 0.484 [0.349, 0.600] | 0.481 [0.401, 0.546] / 0.407 [0.305, 0.496] |
| Pre-labels, Gemini Flash-Lite | 4/14/8: P 0.22 R 0.33 F1 **0.27** [0.07, 0.46] | 4/1/1: P 0.80 R 0.80 F1 **0.80** [0.40, 1.00] | 12/34/0: P 0.26 R 1.00 F1 **0.41** [0.24, 0.57] | 0/0/0: P - R - F1 **-** | 1/5/1: P 0.17 R 0.50 F1 **0.25** [0.00, 0.67] | 0.493 [0.315, 0.610] / 0.419 [0.289, 0.550] / 0.408 [0.289, 0.521] | 0.433 [0.237, 0.575] / 0.396 [0.282, 0.496] |
| Rule D1 |  |  | 10/42/2: P 0.19 R 0.83 F1 **0.31** [0.16, 0.46] |  |  | 0.312 [0.161, 0.457] / 0.312 [0.161, 0.457] / 0.312 [0.161, 0.457] | - |
| Rule D2 |  | 1/0/4: P 1.00 R 0.20 F1 **0.33** [0.00, 0.80] |  |  |  | 0.333 [0.000, 0.800] / 0.333 [0.000, 0.800] / 0.333 [0.000, 0.800] | - |
| Rule D3 |  |  |  | 0/13/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 0/7/2: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] | - | - |

**primary/all: 276 clauses; positives {'ambiguous': 19, 'discretionary': 12, 'undefined_term': 34, 'conflicting': 0, 'hidden_limitation': 9}; owner-average flags ['ambiguous', 'discretionary', 'hidden_limitation', 'undefined_term']**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 4/34/15: P 0.11 R 0.21 F1 **0.14** [0.03, 0.26] | 10/5/2: P 0.67 R 0.83 F1 **0.74** [0.53, 0.89] | 33/101/1: P 0.25 R 0.97 F1 **0.39** [0.30, 0.49] | 0/0/0: P - R - F1 **-** | 4/14/5: P 0.22 R 0.44 F1 **0.30** [0.08, 0.52] | 0.393 [0.304, 0.469] / 0.373 [0.286, 0.454] / 0.366 [0.290, 0.435] | 0.393 [0.317, 0.462] / 0.366 [0.293, 0.437] |
| Classifier, retrained (shipped) | 12/37/7: P 0.24 R 0.63 F1 **0.35** [0.21, 0.49] | 9/5/3: P 0.64 R 0.75 F1 **0.69** [0.46, 0.87] | 32/100/2: P 0.24 R 0.94 F1 **0.39** [0.29, 0.48] | 0/0/0: P - R - F1 **-** | 4/15/5: P 0.21 R 0.44 F1 **0.29** [0.08, 0.50] | 0.429 [0.344, 0.512] / 0.415 [0.343, 0.495] / 0.396 [0.326, 0.465] | 0.429 [0.340, 0.508] / 0.396 [0.319, 0.467] |
| Pre-labels, Claude Haiku 5.5 | 10/42/9: P 0.19 R 0.53 F1 **0.28** [0.15, 0.42] | 11/6/1: P 0.65 R 0.92 F1 **0.76** [0.55, 0.91] | 32/91/2: P 0.26 R 0.94 F1 **0.41** [0.31, 0.50] | 0/5/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 7/45/2: P 0.13 R 0.78 F1 **0.23** [0.09, 0.36] | 0.419 [0.352, 0.482] / 0.411 [0.341, 0.484] / 0.377 [0.309, 0.446] | 0.419 [0.350, 0.475] / 0.377 [0.307, 0.445] |
| Pre-labels, Gemini Flash-Lite | 6/40/13: P 0.13 R 0.32 F1 **0.18** [0.06, 0.32] | 8/5/4: P 0.62 R 0.67 F1 **0.64** [0.40, 0.84] | 27/96/7: P 0.22 R 0.79 F1 **0.34** [0.25, 0.43] | 0/0/0: P - R - F1 **-** | 3/16/6: P 0.16 R 0.33 F1 **0.21** [0.00, 0.42] | 0.346 [0.258, 0.428] / 0.335 [0.266, 0.419] / 0.320 [0.253, 0.393] | 0.346 [0.252, 0.430] / 0.320 [0.250, 0.387] |
| Rule D1 |  |  | 23/124/11: P 0.16 R 0.68 F1 **0.25** [0.17, 0.34] |  |  | 0.254 [0.171, 0.335] / 0.254 [0.171, 0.335] / 0.254 [0.171, 0.335] | - |
| Rule D2 |  | 2/0/10: P 1.00 R 0.17 F1 **0.29** [0.00, 0.59] |  |  |  | 0.286 [0.000, 0.588] / 0.286 [0.000, 0.588] / 0.286 [0.000, 0.588] | - |
| Rule D3 |  |  |  | 0/35/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 2/13/7: P 0.13 R 0.22 F1 **0.17** [0.00, 0.40] | 0.167 [0.000, 0.400] / 0.167 [0.000, 0.400] / 0.167 [0.000, 0.400] | - |

**Daksh/test: 187 clauses; positives {'ambiguous': 9, 'discretionary': 6, 'undefined_term': 20, 'conflicting': 0, 'hidden_limitation': 8}; owner-average flags ['ambiguous', 'discretionary', 'hidden_limitation', 'undefined_term']**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 4/22/5: P 0.15 R 0.44 F1 **0.23** [0.06, 0.39] | 6/5/0: P 0.55 R 1.00 F1 **0.71** [0.31, 0.92] | 19/68/1: P 0.22 R 0.95 F1 **0.36** [0.23, 0.46] | 0/0/0: P - R - F1 **-** | 3/10/5: P 0.23 R 0.38 F1 **0.29** [0.00, 0.53] | 0.394 [0.273, 0.492] / 0.365 [0.275, 0.470] / 0.356 [0.269, 0.439] | 0.394 / 0.356 |
| Classifier, retrained (shipped) | 6/25/3: P 0.19 R 0.67 F1 **0.30** [0.12, 0.47] | 5/5/1: P 0.50 R 0.83 F1 **0.62** [0.20, 0.88] | 18/66/2: P 0.21 R 0.90 F1 **0.35** [0.23, 0.45] | 0/0/0: P - R - F1 **-** | 3/11/5: P 0.21 R 0.38 F1 **0.27** [0.00, 0.52] | 0.386 [0.256, 0.489] / 0.362 [0.276, 0.464] / 0.352 [0.266, 0.435] | 0.386 / 0.352 |
| Pre-labels, Claude Haiku 5.5 | 5/30/4: P 0.14 R 0.56 F1 **0.23** [0.05, 0.38] | 6/6/0: P 0.50 R 1.00 F1 **0.67** [0.31, 0.89] | 18/62/2: P 0.23 R 0.90 F1 **0.36** [0.23, 0.47] | 0/3/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 7/25/1: P 0.22 R 0.88 F1 **0.35** [0.14, 0.53] | 0.401 [0.292, 0.486] / 0.373 [0.286, 0.480] / 0.356 [0.269, 0.441] | 0.401 / 0.356 |
| Pre-labels, Gemini Flash-Lite | 4/25/5: P 0.14 R 0.44 F1 **0.21** [0.05, 0.38] | 4/4/2: P 0.50 R 0.67 F1 **0.57** [0.00, 0.84] | 14/63/6: P 0.18 R 0.70 F1 **0.29** [0.17, 0.41] | 0/0/0: P - R - F1 **-** | 3/11/5: P 0.21 R 0.38 F1 **0.27** [0.00, 0.50] | 0.336 [0.206, 0.433] / 0.309 [0.221, 0.408] / 0.292 [0.206, 0.376] | 0.336 / 0.292 |
| Zero-shot, Claude Sonnet 5.5 | 5/35/4: P 0.12 R 0.56 F1 **0.20** [0.05, 0.35] | 5/6/1: P 0.45 R 0.83 F1 **0.59** [0.22, 0.82] | 20/52/0: P 0.28 R 1.00 F1 **0.43** [0.30, 0.56] | 0/9/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 3/19/5: P 0.14 R 0.38 F1 **0.20** [0.00, 0.40] | 0.357 [0.241, 0.434] / 0.364 [0.275, 0.462] / 0.351 [0.267, 0.429] | 0.357 / 0.351 |
| Rule D1 |  |  | 12/84/8: P 0.12 R 0.60 F1 **0.21** [0.11, 0.30] |  |  | 0.207 [0.113, 0.302] / 0.207 [0.113, 0.302] / 0.207 [0.113, 0.302] | - |
| Rule D2 |  | 1/0/5: P 1.00 R 0.17 F1 **0.29** [0.00, 0.80] |  |  |  | 0.286 [0.000, 0.800] / 0.286 [0.000, 0.800] / 0.286 [0.000, 0.800] | - |
| Rule D3 |  |  |  | 0/22/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 2/6/6: P 0.25 R 0.25 F1 **0.25** [0.00, 0.50] | 0.250 [0.000, 0.500] / 0.250 [0.000, 0.500] / 0.250 [0.000, 0.500] | - |

**Amey/test: 183 clauses; positives {'ambiguous': 6, 'discretionary': 6, 'undefined_term': 15, 'conflicting': 1, 'hidden_limitation': 4}; owner-average flags ['ambiguous', 'discretionary', 'undefined_term']**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 2/23/4: P 0.08 R 0.33 F1 **0.13** [0.00, 0.30] | 5/6/1: P 0.45 R 0.83 F1 **0.59** [0.22, 0.82] | 15/72/0: P 0.17 R 1.00 F1 **0.29** [0.18, 0.41] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/11/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.38] | 0.337 [0.214, 0.440] / 0.323 [0.221, 0.439] / 0.293 [0.207, 0.384] | 0.284 / 0.277 |
| Classifier, retrained (shipped) | 4/26/2: P 0.13 R 0.67 F1 **0.22** [0.06, 0.41] | 4/6/2: P 0.40 R 0.67 F1 **0.50** [0.15, 0.76] | 14/70/1: P 0.17 R 0.93 F1 **0.28** [0.17, 0.40] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/12/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.36] | 0.335 [0.200, 0.447] / 0.318 [0.222, 0.427] / 0.291 [0.200, 0.380] | 0.281 / 0.274 |
| Pre-labels, Claude Haiku 5.5 | 3/32/3: P 0.09 R 0.50 F1 **0.15** [0.00, 0.29] | 5/7/1: P 0.42 R 0.83 F1 **0.56** [0.19, 0.80] | 14/66/1: P 0.17 R 0.93 F1 **0.29** [0.18, 0.41] | 1/2/0: P 0.33 R 1.00 F1 **0.50** [0.00, 1.00] | 4/26/0: P 0.13 R 1.00 F1 **0.24** [0.06, 0.42] | 0.332 [0.207, 0.434] / 0.320 [0.217, 0.439] / 0.286 [0.194, 0.374] | 0.308 / 0.277 |
| Pre-labels, Gemini Flash-Lite | 2/27/4: P 0.07 R 0.33 F1 **0.11** [0.00, 0.26] | 4/4/2: P 0.50 R 0.67 F1 **0.57** [0.18, 0.84] | 10/66/5: P 0.13 R 0.67 F1 **0.22** [0.11, 0.33] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/12/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.33] | 0.302 [0.158, 0.408] / 0.275 [0.168, 0.389] / 0.229 [0.142, 0.313] | 0.256 / 0.217 |
| Zero-shot, Claude Sonnet 5.5 | 4/35/2: P 0.10 R 0.67 F1 **0.18** [0.04, 0.33] | 6/5/0: P 0.55 R 1.00 F1 **0.71** [0.36, 0.93] | 14/57/1: P 0.20 R 0.93 F1 **0.33** [0.20, 0.45] | 1/7/0: P 0.12 R 1.00 F1 **0.22** [0.00, 0.57] | 3/19/1: P 0.14 R 0.75 F1 **0.23** [0.00, 0.44] | 0.403 [0.283, 0.494] / 0.377 [0.274, 0.491] / 0.324 [0.229, 0.412] | 0.360 / 0.310 |
| Rule D1 |  |  | 10/82/5: P 0.11 R 0.67 F1 **0.19** [0.10, 0.29] |  |  | 0.187 [0.097, 0.288] / 0.187 [0.097, 0.288] / 0.187 [0.097, 0.288] | - |
| Rule D2 |  | 1/0/5: P 1.00 R 0.17 F1 **0.29** [0.00, 0.75] |  |  |  | 0.286 [0.000, 0.750] / 0.286 [0.000, 0.750] / 0.286 [0.000, 0.750] | - |
| Rule D3 |  |  |  | 0/21/1: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 0/8/4: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] | - | - |

**Reading (adjudicated).**
* **The retrained classifier (shipped) on the human test set:** macro-F1 **0.347** [0.229, 0.435]
  (document-cluster 0.347 [0.226, 0.453]), weighted 0.358, micro **0.346** [0.258, 0.426], over
  ambiguous, discretionary, undefined_term and hidden_limitation. First training 0.348 / 0.361 / 0.350.
  Retraining still moves `ambiguous` (F1 0.13 → 0.22 on test; 0.14 → 0.35 on all 300, 0.15 → 0.50 on
  dev) and costs `discretionary` one clause on test (0.67 → 0.59); the averages do not move.
* **No arm is distinguishable from another on the test set.** Macro: Sonnet 5.5 zero-shot 0.393, Claude
  pre-labels 0.384, first training 0.348, retrained 0.347, Gemini 0.288; every interval overlaps every
  other widely.
* **Precision is still the problem, not recall.** On `undefined_term` (22 test positives) the model arms
  find 68% to 95% of positives at precision 0.19 to 0.30. The adjudication settled 9 of the test
  `undefined_term` disputes to 1, and the classifier had already flagged 8 of them (TP 12 → 20, FN
  1 → 2, FP 64 unchanged), so its `undefined_term` F1 rose 0.27 → 0.38 and micro-F1 0.292 → 0.346.
* **Rule detectors:** D1 (undefined terms) F1 0.22 (P 0.14, R 0.59); D2 (discretion phrases) P 1.00 but
  R 0.14 (1 of 7); D3 flags 22 test clauses for `conflicting`, which has no human positive; **D4 finds 2
  of the 7 hidden limitations (F1 0.27, P 0.25, R 0.29), level with the best model arm on that flag**
  (Sonnet 0.28, Claude pre-labels 0.32, classifier 0.20; D4 [0.00, 0.55], the others from [0.00, 0.42]
  to [0.12, 0.49]: all overlap).
* **Against each person alone** nothing changes (those blocks do not use the adjudication).

**silver-dev, classifier_v1 (silver v1): 1311 clauses; positives {'ambiguous': 185, 'discretionary': 78, 'undefined_term': 402, 'conflicting': 0, 'hidden_limitation': 50}; A3 silver thresholds {'ambiguous': 0.63, 'discretionary': 0.5, 'undefined_term': 0.5, 'hidden_limitation': 0.5}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| at 0.50 | 123/37/62: P 0.77 R 0.66 F1 **0.71** [0.66, 0.76] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 370/41/32: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] | 0/0/0: P - R - F1 **-** | 37/8/13: P 0.82 R 0.74 F1 **0.78** [0.69, 0.87] | 0.830 [0.798, 0.859] / 0.851 [0.831, 0.872] / 0.854 [0.835, 0.874] | 0.830 / 0.854 |
| at A3 silver thresholds | 118/29/67: P 0.80 R 0.64 F1 **0.71** [0.66, 0.76] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 370/41/32: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] |  | 37/8/13: P 0.82 R 0.74 F1 **0.78** [0.69, 0.87] | 0.830 [0.798, 0.858] / 0.850 [0.828, 0.872] / 0.855 [0.834, 0.875] | 0.830 / 0.855 |
| human test, A3 silver thresholds | 1/21/6: P 0.05 R 0.14 F1 **0.07** [0.00, 0.21] | 6/5/1: P 0.55 R 0.86 F1 **0.67** [0.33, 0.89] | 21/66/1: P 0.24 R 0.95 F1 **0.39** [0.26, 0.50] |  | 2/10/5: P 0.17 R 0.29 F1 **0.21** [0.00, 0.43] | 0.333 [0.228, 0.406] / 0.351 [0.254, 0.451] / 0.343 [0.260, 0.424] | 0.333 / 0.343 |

**silver-dev, classifier (silver v2): 1311 clauses; positives {'ambiguous': 219, 'discretionary': 78, 'undefined_term': 402, 'conflicting': 0, 'hidden_limitation': 50}; A3 silver thresholds {'ambiguous': 0.52, 'discretionary': 0.5, 'undefined_term': 0.5, 'hidden_limitation': 0.53}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| at 0.50 | 158/40/61: P 0.80 R 0.72 F1 **0.76** [0.71, 0.80] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 368/39/34: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] | 0/0/0: P - R - F1 **-** | 38/10/12: P 0.79 R 0.76 F1 **0.78** [0.68, 0.86] | 0.840 [0.810, 0.868] / 0.857 [0.838, 0.876] / 0.859 [0.840, 0.877] | 0.840 / 0.859 |
| at A3 silver thresholds | 157/39/62: P 0.80 R 0.72 F1 **0.76** [0.71, 0.80] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 368/39/34: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] |  | 37/8/13: P 0.82 R 0.74 F1 **0.78** [0.68, 0.86] | 0.841 [0.811, 0.868] / 0.857 [0.837, 0.875] / 0.859 [0.840, 0.877] | 0.841 / 0.859 |
| human test, A3 silver thresholds | 4/25/3: P 0.14 R 0.57 F1 **0.22** [0.06, 0.40] | 5/5/2: P 0.50 R 0.71 F1 **0.59** [0.22, 0.82] | 20/64/2: P 0.24 R 0.91 F1 **0.38** [0.25, 0.49] |  | 2/11/5: P 0.15 R 0.29 F1 **0.20** [0.00, 0.42] | 0.347 [0.229, 0.435] / 0.358 [0.268, 0.453] / 0.346 [0.258, 0.426] | 0.347 / 0.346 |

The silver-dev rows do not depend on the human labels and are unchanged. **The A3 silver-dev thresholds
applied to the adjudicated human test set** give macro 0.333 / micro 0.343 (first training) and 0.347 /
0.346 (retrained).

### R2-interim. Items 1, 4 and 6 on the interim gold (27 Nov; superseded 28 Nov by R2 above)

`python scripts/score_b6_on_gold.py` → `results/b6_gold_scores.json` (`item1`). Each cell: TP/FP/FN,
precision, recall, **F1** [95% clause bootstrap, 1,000]. The pre-registered document-cluster intervals
(10,000) for the primary blocks are in the file (`f1_ci`). Two averages are shown: the owner's (macro,
weighted and micro over flags with **>= 5 positives**; on the test set that is ambiguous,
discretionary and undefined_term, with hidden_limitation (3) and conflicting (0) listed separately) and
the pre-registered one (macro and micro over flags with >= 1 positive: the same plus
hidden_limitation; document-cluster intervals). **The old macro, 0.368** (`387f786`, one reader, hub set),
is not comparable: different labels, and it included not-a-clause clauses.

**primary/test: 183 clauses; positives {'ambiguous': 6, 'discretionary': 5, 'undefined_term': 13, 'conflicting': 0, 'hidden_limitation': 3}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 2/21/4: P 0.09 R 0.33 F1 **0.14** [0.00, 0.32] | 5/5/0: P 0.50 R 1.00 F1 **0.67** [0.29, 0.91] | 13/66/0: P 0.16 R 1.00 F1 **0.28** [0.16, 0.40] | 0/0/0: P - R - F1 **-** | 1/10/2: P 0.09 R 0.33 F1 **0.14** [0.00, 0.40] | 0.362 [0.231, 0.472] / 0.327 [0.219, 0.456] / 0.294 [0.202, 0.384] | 0.307 [0.193, 0.414] / 0.280 [0.186, 0.379] |
| Classifier, retrained (shipped) | 4/24/2: P 0.14 R 0.67 F1 **0.24** [0.06, 0.43] | 4/5/1: P 0.44 R 0.80 F1 **0.57** [0.18, 0.83] | 12/64/1: P 0.16 R 0.92 F1 **0.27** [0.15, 0.39] | 0/0/0: P - R - F1 **-** | 1/11/2: P 0.08 R 0.33 F1 **0.13** [0.00, 0.40] | 0.359 [0.211, 0.475] / 0.324 [0.227, 0.440] / 0.292 [0.190, 0.385] | 0.302 [0.167, 0.425] / 0.276 [0.176, 0.380] |
| Pre-labels, Claude Haiku 5.5 | 3/30/3: P 0.09 R 0.50 F1 **0.15** [0.00, 0.30] | 5/6/0: P 0.45 R 1.00 F1 **0.62** [0.25, 0.86] | 12/60/1: P 0.17 R 0.92 F1 **0.28** [0.15, 0.40] | 0/2/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 3/24/0: P 0.11 R 1.00 F1 **0.20** [0.00, 0.40] | 0.354 [0.219, 0.459] / 0.322 [0.220, 0.454] / 0.286 [0.191, 0.373] | 0.315 [0.206, 0.401] / 0.271 [0.180, 0.362] |
| Pre-labels, Gemini Flash-Lite | 2/25/4: P 0.07 R 0.33 F1 **0.12** [0.00, 0.28] | 4/4/1: P 0.50 R 0.80 F1 **0.62** [0.20, 0.89] | 9/61/4: P 0.13 R 0.69 F1 **0.22** [0.10, 0.33] | 0/0/0: P - R - F1 **-** | 1/11/2: P 0.08 R 0.33 F1 **0.13** [0.00, 0.38] | 0.318 [0.160, 0.428] / 0.276 [0.169, 0.404] / 0.233 [0.144, 0.317] | 0.272 [0.142, 0.380] / 0.222 [0.133, 0.310] |
| Zero-shot, Claude Sonnet 5.5 | 4/34/2: P 0.11 R 0.67 F1 **0.18** [0.05, 0.33] | 5/5/0: P 0.50 R 1.00 F1 **0.67** [0.29, 0.92] | 13/50/0: P 0.21 R 1.00 F1 **0.34** [0.20, 0.47] | 0/7/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 2/18/1: P 0.10 R 0.67 F1 **0.17** [0.00, 0.39] | 0.397 [0.267, 0.496] / 0.370 [0.268, 0.489] / 0.326 [0.225, 0.417] | 0.341 [0.240, 0.418] / 0.304 [0.210, 0.392] |
| Rule D1 |  |  | 9/79/4: P 0.10 R 0.69 F1 **0.18** [0.08, 0.28] |  |  | 0.178 [0.083, 0.281] / 0.178 [0.083, 0.281] / 0.178 [0.083, 0.281] | - |
| Rule D2 |  | 1/0/4: P 1.00 R 0.20 F1 **0.33** [0.00, 0.80] |  |  |  | 0.333 [0.000, 0.800] / 0.333 [0.000, 0.800] / 0.333 [0.000, 0.800] | - |
| Rule D3 |  |  |  | 0/21/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 0/6/3: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] | - | - |


**primary/all: 272 clauses; positives {'ambiguous': 17, 'discretionary': 9, 'undefined_term': 22, 'conflicting': 0, 'hidden_limitation': 4}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 4/32/13: P 0.11 R 0.24 F1 **0.15** [0.03, 0.29] | 8/5/1: P 0.62 R 0.89 F1 **0.73** [0.47, 0.92] | 22/99/0: P 0.18 R 1.00 F1 **0.31** [0.21, 0.40] | 0/0/0: P - R - F1 **-** | 2/13/2: P 0.13 R 0.50 F1 **0.21** [0.00, 0.46] | 0.395 [0.300, 0.483] / 0.331 [0.242, 0.432] / 0.312 [0.235, 0.392] | 0.349 [0.262, 0.435] / 0.304 [0.224, 0.381] |
| Classifier, retrained (shipped) | 12/36/5: P 0.25 R 0.71 F1 **0.37** [0.21, 0.51] | 7/5/2: P 0.58 R 0.78 F1 **0.67** [0.38, 0.88] | 21/98/1: P 0.18 R 0.95 F1 **0.30** [0.20, 0.39] | 0/0/0: P - R - F1 **-** | 2/14/2: P 0.12 R 0.50 F1 **0.20** [0.00, 0.43] | 0.445 [0.331, 0.540] / 0.392 [0.304, 0.483] / 0.352 [0.275, 0.428] | 0.383 [0.285, 0.476] / 0.340 [0.257, 0.418] |
| Pre-labels, Claude Haiku 5.5 | 9/42/8: P 0.18 R 0.53 F1 **0.26** [0.13, 0.39] | 9/6/0: P 0.60 R 1.00 F1 **0.75** [0.52, 0.93] | 21/90/1: P 0.19 R 0.95 F1 **0.32** [0.21, 0.41] | 0/3/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 3/42/1: P 0.07 R 0.75 F1 **0.12** [0.00, 0.25] | 0.444 [0.350, 0.525] / 0.379 [0.297, 0.473] / 0.347 [0.267, 0.423] | 0.363 [0.283, 0.427] / 0.307 [0.229, 0.383] |
| Pre-labels, Gemini Flash-Lite | 6/38/11: P 0.14 R 0.35 F1 **0.20** [0.07, 0.33] | 7/5/2: P 0.58 R 0.78 F1 **0.67** [0.37, 0.88] | 18/94/4: P 0.16 R 0.82 F1 **0.27** [0.17, 0.36] | 0/0/0: P - R - F1 **-** | 1/16/3: P 0.06 R 0.25 F1 **0.10** [0.00, 0.29] | 0.377 [0.270, 0.465] / 0.318 [0.231, 0.410] / 0.287 [0.214, 0.360] | 0.307 [0.217, 0.390] / 0.270 [0.194, 0.342] |
| Rule D1 |  |  | 16/119/6: P 0.12 R 0.73 F1 **0.20** [0.12, 0.29] |  |  | 0.204 [0.122, 0.289] / 0.204 [0.122, 0.289] / 0.204 [0.122, 0.289] | - |
| Rule D2 |  | 2/0/7: P 1.00 R 0.22 F1 **0.36** [0.00, 0.67] |  |  |  | 0.364 [0.000, 0.667] / 0.364 [0.000, 0.667] / 0.364 [0.000, 0.667] | - |
| Rule D3 |  |  |  | 0/34/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 0/12/4: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] | - | - |


**Daksh/test: 187 clauses; positives {'ambiguous': 9, 'discretionary': 6, 'undefined_term': 20, 'conflicting': 0, 'hidden_limitation': 8}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 4/22/5: P 0.15 R 0.44 F1 **0.23** [0.06, 0.39] | 6/5/0: P 0.55 R 1.00 F1 **0.71** [0.31, 0.92] | 19/68/1: P 0.22 R 0.95 F1 **0.36** [0.23, 0.46] | 0/0/0: P - R - F1 **-** | 3/10/5: P 0.23 R 0.38 F1 **0.29** [0.00, 0.53] | 0.394 [0.273, 0.492] / 0.365 [0.275, 0.470] / 0.356 [0.269, 0.439] | 0.394 / 0.356 |
| Classifier, retrained (shipped) | 6/25/3: P 0.19 R 0.67 F1 **0.30** [0.12, 0.47] | 5/5/1: P 0.50 R 0.83 F1 **0.62** [0.20, 0.88] | 18/66/2: P 0.21 R 0.90 F1 **0.35** [0.23, 0.45] | 0/0/0: P - R - F1 **-** | 3/11/5: P 0.21 R 0.38 F1 **0.27** [0.00, 0.52] | 0.386 [0.256, 0.489] / 0.362 [0.276, 0.464] / 0.352 [0.266, 0.435] | 0.386 / 0.352 |
| Pre-labels, Claude Haiku 5.5 | 5/30/4: P 0.14 R 0.56 F1 **0.23** [0.05, 0.38] | 6/6/0: P 0.50 R 1.00 F1 **0.67** [0.31, 0.89] | 18/62/2: P 0.23 R 0.90 F1 **0.36** [0.23, 0.47] | 0/3/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 7/25/1: P 0.22 R 0.88 F1 **0.35** [0.14, 0.53] | 0.401 [0.292, 0.486] / 0.373 [0.286, 0.480] / 0.356 [0.269, 0.441] | 0.401 / 0.356 |
| Pre-labels, Gemini Flash-Lite | 4/25/5: P 0.14 R 0.44 F1 **0.21** [0.05, 0.38] | 4/4/2: P 0.50 R 0.67 F1 **0.57** [0.00, 0.84] | 14/63/6: P 0.18 R 0.70 F1 **0.29** [0.17, 0.41] | 0/0/0: P - R - F1 **-** | 3/11/5: P 0.21 R 0.38 F1 **0.27** [0.00, 0.50] | 0.336 [0.206, 0.433] / 0.309 [0.221, 0.408] / 0.292 [0.206, 0.376] | 0.336 / 0.292 |
| Zero-shot, Claude Sonnet 5.5 | 5/35/4: P 0.12 R 0.56 F1 **0.20** [0.05, 0.35] | 5/6/1: P 0.45 R 0.83 F1 **0.59** [0.22, 0.82] | 20/52/0: P 0.28 R 1.00 F1 **0.43** [0.30, 0.56] | 0/9/0: P 0.00 R - F1 **0.00** [0.00, 0.00] | 3/19/5: P 0.14 R 0.38 F1 **0.20** [0.00, 0.40] | 0.357 [0.241, 0.434] / 0.364 [0.275, 0.462] / 0.351 [0.267, 0.429] | 0.357 / 0.351 |
| Rule D1 |  |  | 12/84/8: P 0.12 R 0.60 F1 **0.21** [0.11, 0.30] |  |  | 0.207 [0.113, 0.302] / 0.207 [0.113, 0.302] / 0.207 [0.113, 0.302] | - |
| Rule D2 |  | 1/0/5: P 1.00 R 0.17 F1 **0.29** [0.00, 0.80] |  |  |  | 0.286 [0.000, 0.800] / 0.286 [0.000, 0.800] / 0.286 [0.000, 0.800] | - |
| Rule D3 |  |  |  | 0/22/0: P 0.00 R - F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 2/6/6: P 0.25 R 0.25 F1 **0.25** [0.00, 0.50] | 0.250 [0.000, 0.500] / 0.250 [0.000, 0.500] / 0.250 [0.000, 0.500] | - |


**Amey/test: 183 clauses; positives {'ambiguous': 6, 'discretionary': 6, 'undefined_term': 15, 'conflicting': 1, 'hidden_limitation': 4}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| Classifier, first training | 2/23/4: P 0.08 R 0.33 F1 **0.13** [0.00, 0.30] | 5/6/1: P 0.45 R 0.83 F1 **0.59** [0.22, 0.82] | 15/72/0: P 0.17 R 1.00 F1 **0.29** [0.18, 0.41] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/11/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.38] | 0.337 [0.214, 0.440] / 0.323 [0.221, 0.439] / 0.293 [0.207, 0.384] | 0.284 / 0.277 |
| Classifier, retrained (shipped) | 4/26/2: P 0.13 R 0.67 F1 **0.22** [0.06, 0.41] | 4/6/2: P 0.40 R 0.67 F1 **0.50** [0.15, 0.76] | 14/70/1: P 0.17 R 0.93 F1 **0.28** [0.17, 0.40] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/12/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.36] | 0.335 [0.200, 0.447] / 0.318 [0.222, 0.427] / 0.291 [0.200, 0.380] | 0.281 / 0.274 |
| Pre-labels, Claude Haiku 5.5 | 3/32/3: P 0.09 R 0.50 F1 **0.15** [0.00, 0.29] | 5/7/1: P 0.42 R 0.83 F1 **0.56** [0.19, 0.80] | 14/66/1: P 0.17 R 0.93 F1 **0.29** [0.18, 0.41] | 1/2/0: P 0.33 R 1.00 F1 **0.50** [0.00, 1.00] | 4/26/0: P 0.13 R 1.00 F1 **0.24** [0.06, 0.42] | 0.332 [0.207, 0.434] / 0.320 [0.217, 0.439] / 0.286 [0.194, 0.374] | 0.308 / 0.277 |
| Pre-labels, Gemini Flash-Lite | 2/27/4: P 0.07 R 0.33 F1 **0.11** [0.00, 0.26] | 4/4/2: P 0.50 R 0.67 F1 **0.57** [0.18, 0.84] | 10/66/5: P 0.13 R 0.67 F1 **0.22** [0.11, 0.33] | 0/0/1: P - R 0.00 F1 **0.00** [0.00, 0.00] | 1/12/3: P 0.08 R 0.25 F1 **0.12** [0.00, 0.33] | 0.302 [0.158, 0.408] / 0.275 [0.168, 0.389] / 0.229 [0.142, 0.313] | 0.256 / 0.217 |
| Zero-shot, Claude Sonnet 5.5 | 4/35/2: P 0.10 R 0.67 F1 **0.18** [0.04, 0.33] | 6/5/0: P 0.55 R 1.00 F1 **0.71** [0.36, 0.93] | 14/57/1: P 0.20 R 0.93 F1 **0.33** [0.20, 0.45] | 1/7/0: P 0.12 R 1.00 F1 **0.22** [0.00, 0.57] | 3/19/1: P 0.14 R 0.75 F1 **0.23** [0.00, 0.44] | 0.403 [0.283, 0.494] / 0.377 [0.274, 0.491] / 0.324 [0.229, 0.412] | 0.360 / 0.310 |
| Rule D1 |  |  | 10/82/5: P 0.11 R 0.67 F1 **0.19** [0.10, 0.29] |  |  | 0.187 [0.097, 0.288] / 0.187 [0.097, 0.288] / 0.187 [0.097, 0.288] | - |
| Rule D2 |  | 1/0/5: P 1.00 R 0.17 F1 **0.29** [0.00, 0.75] |  |  |  | 0.286 [0.000, 0.750] / 0.286 [0.000, 0.750] / 0.286 [0.000, 0.750] | - |
| Rule D3 |  |  |  | 0/21/1: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] |  | - | - |
| Rule D4 |  |  |  |  | 0/8/4: P 0.00 R 0.00 F1 **0.00** [0.00, 0.00] | - | - |



**Reading.**
* **The retrained classifier (shipped) on the human test set:** owner macro-F1 **0.359** [0.211,
  0.475], weighted 0.324, micro **0.292** [0.190, 0.385]; pre-registered macro 0.302 [0.167, 0.425]
  (old macro 0.368 beside it, not comparable). The first training: 0.362 / 0.327 / 0.294 (pre-registered
  0.307). Retraining raised `ambiguous` (F1 0.14 → 0.24 on test; 0.15 → 0.37 on all 300, where 11 of the
  17 positives carry the phrase) and lowered `discretionary` by one clause (0.67 → 0.57); macro is
  unchanged within noise.
* **No arm is distinguishable from another on the test set.** Owner macro: Sonnet 5.5 zero-shot 0.397,
  first training 0.362, retrained 0.359, Claude pre-labels 0.354, Gemini 0.318; every interval overlaps
  every other widely. With 6, 5 and 13 positives the per-flag intervals span 0.3 to 0.6.
* **Precision is the problem, not recall.** Every model arm finds nearly all `undefined_term` and
  `discretionary` positives (recall 0.80 to 1.00) but flags 4 to 6 times as many clauses as the people
  do (undefined_term precision 0.13 to 0.21). The models agree with each other far more than with the
  people: that is why silver-dev F1 (two models' agreement) is 0.83 to 0.84 and human F1 about 0.3.
* **Rule detectors:** D1 (undefined terms) F1 0.18 (P 0.10); D2 (discretion phrases) P 1.00 but R 0.20
  (1 of 5); D3 flags 21 test clauses for `conflicting`, which has no human positive; D4 finds none of the
  3 hidden limitations. All four are well below the learned and prompted arms where they can be compared.
* **Against each person alone** the ranking is the same; against Daksh every arm scores higher on
  `hidden_limitation` (8 test positives v. Amey's 4).

**silver-dev, classifier (silver v2): 1311 clauses; positives {'ambiguous': 219, 'discretionary': 78, 'undefined_term': 402, 'conflicting': 0, 'hidden_limitation': 50}; A3 silver thresholds {'ambiguous': 0.52, 'discretionary': 0.5, 'undefined_term': 0.5, 'hidden_limitation': 0.53}**

| Arm | ambiguous | discretionary | undefined_term | conflicting | hidden_limitation | owner macro / weighted / micro (>= 5 positives) | pre-registered macro / micro |
|---|---|---|---|---|---|---|---|
| at 0.50 | 158/40/61: P 0.80 R 0.72 F1 **0.76** [0.71, 0.80] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 368/39/34: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] | 0/0/0: P - R - F1 **-** | 38/10/12: P 0.79 R 0.76 F1 **0.78** [0.68, 0.86] | 0.840 [0.810, 0.868] / 0.857 [0.838, 0.876] / 0.859 [0.840, 0.877] | 0.840 / 0.859 |
| at A3 silver thresholds | 157/39/62: P 0.80 R 0.72 F1 **0.76** [0.71, 0.80] | 73/8/5: P 0.90 R 0.94 F1 **0.92** [0.87, 0.96] | 368/39/34: P 0.90 R 0.92 F1 **0.91** [0.89, 0.93] |  | 37/8/13: P 0.82 R 0.74 F1 **0.78** [0.68, 0.86] | 0.841 [0.811, 0.868] / 0.857 [0.837, 0.875] / 0.859 [0.840, 0.877] | 0.841 / 0.859 |
| human test, A3 silver thresholds | 4/24/2: P 0.14 R 0.67 F1 **0.24** [0.06, 0.43] | 4/5/1: P 0.44 R 0.80 F1 **0.57** [0.18, 0.83] | 12/64/1: P 0.16 R 0.92 F1 **0.27** [0.15, 0.39] |  | 1/11/2: P 0.08 R 0.33 F1 **0.13** [0.00, 0.40] | 0.359 [0.211, 0.475] / 0.324 [0.227, 0.440] / 0.292 [0.190, 0.385] | 0.302 / 0.276 |



**Item 6 (silver-dev) and item 7 (A3 before 27 Nov).** On each model's own silver-dev set the classifier
reaches owner macro-F1 0.830 (first training) and **0.840** (retrained), micro 0.854 / 0.859. Until
27 Nov the A3 "Terms to watch" screen used thresholds chosen on silver-dev (first training: ambiguous
0.63, the others 0.50); on silver-dev those give macro 0.830, micro 0.855 (in-sample: chosen there).
**Applied to the human test set, the same silver thresholds give owner macro 0.341, micro 0.284**
(first training) and 0.359 / 0.292 (retrained). The A3 thresholds were silver-based until this branch;
they are now replaced by the human ones (R5), under which nothing is shown as a flag.

### R3b. Item 3, before and after the retrain

| | First training (silver v1) | Retrained (silver v2) |
|---|---|---|
| silver-dev macro-F1 per seed (mean, sd) | 0.821 (0.006), `results/b6_models_silver_dev.json` | **0.827 (0.006)**, `results/b6_models_v2.json` |
| silver-dev, mean of seeds, owner macro / micro | 0.830 / 0.854 | 0.840 / 0.859 |
| human test, `ambiguous` F1 | 0.14 (2/21/4) | **0.24** (4/24/2) |
| human all 300, `ambiguous` F1 | 0.15 (4/32/13) | **0.37** (12/36/5) |
| human test, owner macro / micro | 0.362 / 0.294 | 0.359 / 0.292 |
| human test, pre-registered macro / micro | 0.307 / 0.280 | 0.302 / 0.276 |
| thresholds supported (R5) | none | none |
| *rows above with human labels: interim gold, superseded 28 Nov by the rows below* | | |
| human test (adjudicated), `ambiguous` F1 | 0.13 (2/22/5) | **0.22** (4/25/3) |
| human all 300 (adjudicated), `ambiguous` F1 | 0.14 (4/34/15) | **0.35** (12/37/7) |
| human test (adjudicated), macro / weighted / micro (4 flags) | 0.348 / 0.361 / 0.350 | 0.347 / 0.358 / 0.346 |
| thresholds supported (R5, adjudicated) | none | none |

Training: 5 seeds, 151 GPU minutes (A4000), best epoch 4 for every seed. The gain on `ambiguous` comes
mostly from the phrase clauses the check was about, so it is partly built in; the dev phrase clauses
alone gave the same decision (R3).

### R5. Item 2: thresholds by cross-validation over all labelled clauses

**Adjudicated gold (28 Nov).** `results/b6_gold_scores.json` → `item2`. **Still no flag is supported;
every flag stays "possible".** The rule on all labelled clauses gives no threshold for any flag, for either
model. Only `discretionary` now gets fold thresholds (retrained: one fold, t 0.60; first training: two
folds, 0.50 and 0.69): out-of-fold the retrained model predicts 3 clauses, 1 correct (precision 0.333
[0.000, 1.000], stratum-weighted 0.134 [0.000, 1.000], recall 0.083); the first training 8, 3 correct
(0.375 [0.000, 0.667]). Best precision with at least 10 clauses above a threshold (all labelled,
descriptive), retrained: ambiguous 0.500 (11 of 22 at t 0.99), discretionary 0.692 (9 of 13 at t 0.72),
undefined_term 0.273 (24 of 88 at t 0.99), hidden_limitation 0.300 (3 of 10 at t 0.97). Every flag now
has at least 8 positives (19, 12, 34, 9), so the interim remark that two flags could not meet the rule
at all no longer holds; none meets it.

**item 2, classifier_v1**

| Flag | Labelled / positives | Fold thresholds | OOF predicted (TP) | OOF precision [95%] | weighted [95%] | OOF recall | Rule on all 300 | Best P with >= 10 above | 20-seed OOF P range | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 275 / 19 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.108 at t 0.59 (37) | no predictions (20 seeds none) | possible |
| discretionary | 275 / 12 | [None, None, 0.5, None, 0.69] | 8 (3) | 0.375 [0.000, 0.667] | 0.289 [0.000, 0.500] | 0.250 | None | 0.692 at t 0.79 (13) | 0.000 to 0.400 (12 seeds none) | possible |
| undefined_term | 276 / 34 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.273 at t 0.99 (88) | no predictions (20 seeds none) | possible |
| hidden_limitation | 276 / 9 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.267 at t 0.70 (15) | no predictions (20 seeds none) | possible |

**item 2, classifier**

| Flag | Labelled / positives | Fold thresholds | OOF predicted (TP) | OOF precision [95%] | weighted [95%] | OOF recall | Rule on all 300 | Best P with >= 10 above | 20-seed OOF P range | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 275 / 19 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.500 at t 0.99 (22) | no predictions (20 seeds none) | possible |
| discretionary | 275 / 12 | [None, None, None, None, 0.6] | 3 (1) | 0.333 [0.000, 1.000] | 0.134 [0.000, 1.000] | 0.083 | None | 0.692 at t 0.72 (13) | 0.000 to 0.333 (13 seeds none) | possible |
| undefined_term | 276 / 34 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.273 at t 0.99 (88) | no predictions (20 seeds none) | possible |
| hidden_limitation | 276 / 9 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.300 at t 0.97 (10) | no predictions (20 seeds none) | possible |

**Interim gold (27 Nov; superseded 28 Nov by the above).** No fold's training part ever reaches 0.80 precision with 10
clauses above a threshold, for any flag, for either model, and neither does the rule on all 300; so
there are no out-of-fold predictions to put an interval on, and **no flag is supported. Every flag stays
"possible".** The best precision any threshold reaches with at least 10 clauses above it (all 300,
descriptive): retrained model ambiguous 0.52 (11 of 21 at t 0.99), discretionary 0.64 (7 of 11),
undefined_term 0.20, hidden_limitation 0.20. Two flags cannot meet the rule on this set at all:
`hidden_limitation` has 4 positives and `discretionary` 9, and the rule needs at least 8 true
positives among 10.

**item 2, classifier (interim, superseded)**

| Flag | Labelled / positives | Fold thresholds | OOF predicted (TP) | OOF precision [95%] | weighted [95%] | OOF recall | Rule on all 300 | Best P with >= 10 above | 20-seed OOF P range | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 268 / 17 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.524 at t 0.99 (21) | no predictions (20 seeds none) | possible |
| discretionary | 268 / 9 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.636 at t 0.60 (11) | no predictions (20 seeds none) | possible |
| undefined_term | 259 / 22 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.203 at t 0.99 (79) | no predictions (20 seeds none) | possible |
| hidden_limitation | 266 / 4 | [None, None, None, None, None] | 0 (0) | - | - | 0.000 | None | 0.200 at t 0.88 (10) | no predictions (20 seeds none) | possible |


### R6. Item 5: hand-off to A3

`configs/term_flags.json`: `threshold_set` `human_cv`, every flag `threshold: null`, `supported: false`
(`scripts/b6_thresholds_to_config.py`). `scripts/build_term_flags.py` rebuilt
`data/term_flags/library.json` from the retrained model's probabilities: 133 documents, **0 flags**,
possible: undefined_term 6,320 clause rows, ambiguous 3,236, discretionary 1,035, hidden_limitation 960.
Rebuilt 28 Nov from the adjudicated gold: the same (no threshold, so the same clauses are "possible"); the
config's labelled / positives per flag are now 275 / 19, 275 / 12, 276 / 34, 276 / 9, and `discretionary`
records its 3 out-of-fold predictions (`configs/term_flags.json`, `data/term_flags/library.json`).
`/api/terms` now returns `threshold: null`, `precision: null`, `provisional: true` for every kind; the
screen shows them as "possible" with the provisional banner. "Provisional" would be dropped for a flag
only if its interval supported 0.80; none does.

## Amendments

* **27 Nov, zero-shot estimate (§2.4), before submitting.** The estimate used prompt characters / 3
  (the ledger's own rule, `bima.llm.budget.estimate_usd`) instead of / 4, which is stricter; both are
  recorded ($1.344 and $1.305 against $1.465 left). No effect on the run.
* **27 Nov, scoring details, added after the first training's scores had been seen (neither changes a
  pre-registered number or decision).** An arm is scored only on a block
  whose clauses it covers entirely: the zero-shot ran on the test set only, so it has no all-300 row.
  A descriptive "best precision any threshold reaches with >= 10 clauses above it" is added to item 2's
  output; it is not used for the supported / possible decision.
* **27 Nov, retrain restarted.** The item 3 retraining died at seed 0, epoch 2, when the lead's session
  ended (no record or weights were saved); it was restarted from the beginning, unchanged, at 22:54.
* **27 Nov, the owner's "F1 everywhere" rule (lead prompt §5), added before the retrained model was
  scored.** Every F1 is computed from counts and shown with TP / FP / FN. Beside the pre-registered
  document-cluster intervals (10,000), every F1 also gets the owner's interval: 95% bootstrap, 1,000
  resamples, the **clause** as the unit. Beside the pre-registered macro (flags with >= 1 positive,
  `conflicting` out under 5), the owner's averages: **macro** (mean F1), **weighted** (F1 weighted by
  positives) and **micro** (pooled counts) over the flags with **at least 5 positives**; the others are
  listed separately. Added: C4 positive agreement per flag (F1 of Amey against Daksh) beside kappa;
  each model on its own silver-dev set at 0.50 and at the A3 silver-dev thresholds; and the A3
  silver-dev thresholds applied to the human test set. Where the two macros differ, both are shown and
  labelled.
* **28 Nov, adjudicated gold.** §1.1 item 4 as pre-registered: `tools/term_review/adjudicated.csv`
  replaces the interim gold for every disagreement; 2 cells left blank stay excluded for that flag. All
  numbers re-run with `python scripts/run_b6_human_eval.py`; the interim results are kept above, marked
  superseded. No spend (the pre-label and zero-shot rows are reused).
* **28 Nov, two additions to the output, after the interim test numbers had been seen; neither changes a
  pre-registered number or decision.** (a) A human **dev** block (`item1.primary/dev`, and per annotator),
  descriptive only, because the record asks for per-flag results on dev and test; item 2's decision still
  uses all labelled clauses. (b) The pre-label v. gold summary in `results/b6_gold.json` gives TP / FP /
  FN and F1 beside precision and recall (the owner's F1 rule).
