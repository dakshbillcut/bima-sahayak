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

## Results

(added after each method's commit)

## Amendments

(none yet)
