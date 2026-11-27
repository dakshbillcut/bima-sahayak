# B6 dicey terms: human labels (C4) and the clause classifier's reporting

Branch `lead/b6`, started 27 Nov 2026. Lead prompt section 2.2 (C4 part) and section 2.4 (items 1 to 5),
owner decisions L2, L3 and L12.

**How to read this file.** Each methods section below was committed **before** the numbers it describes
were computed (the commit that adds a section's results comes after the commit that adds its method;
`git log -- reports/B6_dicey_terms.md` shows the order). Changes to a method after it was committed go
under "Amendments" at the end, dated, with the reason, before the affected numbers are computed.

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

### R1. C4 agreement and the interim gold (27 Nov 2026)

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
* **Interim primary gold** (§1.1): 28 clauses out because either person marked them not a clause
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
  hidden_limitation, 0 conflicting. Every per-flag number below carries that.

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
  human `ambiguous` label is largely this phrase.
* **Action (as pre-registered):** the guideline's Changes section now says the phrase earns
  `ambiguous` (`docs/TERM_LABELS.md`, 27 Nov entry); the silver labels are relabelled (`ambiguous` = 1
  on all 208 phrase clauses, `undefined_term` unchanged); ModernBERT-large is retrained once (seeds 0 to
  4). Caveat: the check looked at 3 test clauses' labels; the dev clauses alone give the same decision,
  and the relabel touches only silver training clauses, never the 300.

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
