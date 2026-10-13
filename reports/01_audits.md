# 01 — Phase 1 audits

Four audits, no API spend. 24 September 2026.
Produced by `scripts/audit_phase1.py`; machine-readable output in
`results/phase1_audit.json` with its provenance stamp.

**Three of four come back clean. The fourth — the dev split — turns out to have
been used for nothing at all, which is the best possible answer and also a
waste of 254 labelled examples.** One finding outside the brief's four
questions is more consequential than any of them, and is in §5: the stored B2
results were computed on a corpus state that no longer exists.

---

## 1.1 B2 calibration split — clean

**Question:** in the five-fold run, does the isotonic calibrator ever see the
fold whose post-calibration ECE is computed from its output?

**Answer: no.** Traced end to end through `run()` in
`src/bima/models/outcome_prediction.py`:

1. `grouped_document_folds(y, groups, 5)` → `(tr_idx, te_idx)`, grouped on
   `source_doc`.
2. `calibration_slice(tr_idx, groups)` → `(fit_idx, cal_idx)`, **both carved
   out of `tr_idx`**, split by document.
3. `model.fit(xa, y[fit_idx])` — the model sees the fit slice only.
4. `proba = model.predict_proba(xb)` where `xb` is the **test** fold.
5. `iso = IsotonicRegression().fit(model.predict_proba(xc), y[cal_idx])` where
   `xc` is the **calibration** slice.
6. `oof_cal[name][te_idx] = iso.predict(proba)`.

The calibrator is fitted on documents the model did not train on and is applied
to a third set of documents it has never seen. Feature vocabularies are also
built on `fit_rows` alone, so the calibration documents cannot shape the
feature space they are held out of.

### Exact slice boundaries

Rerun on the current corpus — 2,308 examples across 20 source documents:

| Fold | Train | = Fit | + Cal | Test | Test base rate |
|---|---|---|---|---|---|
| 1 | 1,849 (17 docs) | 1,477 (13) | 372 (4) | 459 (3) | 0.405 |
| 2 | 1,843 (16) | 1,436 (12) | 407 (4) | 465 (4) | 0.465 |
| 3 | 1,836 (16) | 1,439 (12) | 397 (4) | 472 (4) | 0.356 |
| 4 | 1,851 (16) | 1,555 (12) | 296 (4) | 457 (4) | 0.514 |
| 5 | 1,853 (15) | 1,727 (12) | 126 (3) | 455 (5) | 0.640 |

Eight invariants checked per fold, all zero across all five:
`cal ∩ test` (rows **and** documents), `fit ∩ test` (rows and documents),
`fit ∩ cal` (rows and documents), `fit ∪ cal ≠ train`, `train ∩ test`.
Every example is in exactly one test fold.

**Verdict: clean, no action.** Note the test base rate ranges 0.356 to 0.640
across folds — that spread is precisely why a single held-out split was
indefensible, and it is unchanged by any of this.

Fold 5's calibration slice is the thin one at 126 rows over 3 documents. That
is the quarter-of-the-documents rule biting on the fold that happens to hold
the fewest, not a leak; but it is the fold whose calibrated ECE is least
trustworthy and Phase 2's intervals should show it.

---

## 1.2 A3 few-shot exemplars — clean

**Question:** were the 3-shot exemplars drawn from train, fixed before
evaluation, and never selected using dev or test?

**Answer: yes on all three.** `scripts/run_a3_llm.py` reads `train.jsonl` and
passes it to `build_shots(train_rows, 3)`. The selection rule is positional and
label-cycling — the *i*-th example of each label in file order — so it is
deterministic, computable, and cannot consult a score.

The three exemplars actually sent:

| Label | example_id | award_id | Source document |
|---|---|---|---|
| ENTAILED | `51e773375805de8e` | `0c252749db1597a1` | `GIC__mediclaim__MediClaim-Book10.pdf` |
| CONTRADICTED | `9330b63e95156825` | `04a456a772c7f75d` | `GIC__mediclaim__MediClaim-Book10.pdf` |
| NOT_MENTIONED | `19634ccc2987c15d` | `04a456a772c7f75d` | `GIC__mediclaim__MediClaim-Book10.pdf` |

All three from train, one per label, 6,574 characters. An independent check
scanned every dev and test example for a verbatim 400-character premise match
inside the block that was sent: **zero matches**.

**Verdict: the prompted arms are valid. No re-run needed.**

Two things worth recording rather than leaving implicit:

- All three exemplars come from **one source document** and **two awards**. The
  balance is across labels, not across documents. With a document-grouped test
  split this is not leakage, but it does mean the few-shot arm saw one
  bundle's house style and no other. That is a plausible partial explanation
  for why few-shot bought Anthropic +0.013 macro-F1 and cost Google −0.051.
- My first pass at this audit reported **five** exemplars by matching premise
  substrings. That was my own measurement error, not a finding: ~3.35 examples
  share an award and therefore share a premise, so substring matching
  over-counts. Corrected to reproduce the selection rule exactly.

---

## 1.3 Sample units

Every reported *n* is now the number of independent units, not observations.

| Experiment | Independent unit | n units | Observations | Clusters |
|---|---|---|---|---|
| **A1** | claim | **12** | 432 calls | — (synthetic, independent) |
| **B4** | claim | **26** | 312 checks | — (synthetic, independent) |
| **B2** | award | **2,308** | 2,308 OOF predictions | **20 source documents** |
| **A3** | test example | **353** | 353 | **99 awards**, 3 documents |
| **B1** | query | **200** | 200 | **4 held-out documents** |
| **A2** | CIS document | **77** | 77 | — |

Consequences the paper has to live with:

- **A1's n is 12.** Every A1 percentage is a percentage of twelve claims; 432
  is the call count and is not a sample size. The 3 repeats measure
  within-claim instability, not between-claim variance, and the 3 providers are
  a factor, not replication.
- **B4's n is 26**, and the 312 checks are 12 arms over the same 26 claims with
  one shared draft per claim per generator. Arms are paired by construction,
  which Phase 2 exploits and which also means independent intervals on two arms
  would be the wrong comparison.
- **B1's 200 queries come from only 4 documents.** That is a far smaller
  effective sample than 200, and it is the tightest clustering in the project.

---

## 1.4 A3 dev split — used for nothing

**Question:** what were the 254 dev examples used for — checkpoint selection,
early stopping, or nothing?

**Answer: nothing.** Established structurally rather than by grepping for the
word "dev":

| Check | Finding |
|---|---|
| Split files read | `train.jsonl`, and **one of** `dev`/`test` as the scoring set |
| `--eval-split` default | `"test"` |
| `evaluate()` call sites | line 222 — **one**, and it is *after* the epoch loop |
| `evaluate()` inside the epoch loop | **False** |
| Selection mechanisms present | **none** — no `load_best_model_at_end`, no `metric_for_best_model`, no early stopping, no metric-keyed scheduler |

`train_one()` runs a fixed number of epochs and calls `evaluate()` exactly once
when the loop has finished. Its result is reported and never consumed. Passing
`--eval-split dev` *replaces* the scoring set rather than adding a selection
set, so dev and test are alternatives, not a pipeline. The `cnli_dev` variable
is ContractNLI's own dev file, used as the transfer stage's scoring set — also
evaluated once, after training.

Hyperparameters are argparse defaults throughout: 3 epochs, ContractNLI 2
epochs, batch 8, lr 2e-5, max_length 512. **Zero sweeps, zero trials.**

### What this means

**Good:** nothing was tuned on any locked split. The A3 test figures are not
selection-contaminated, and the ladder is a fair comparison because every rung
ran identical hyperparameters.

**Bad:** it is also an *unoptimised* comparison. No arm got the benefit of
tuning, so the ladder measures five models at one arbitrary operating point.
And 254 labelled examples — 7.4% of the entailment corpus — sit entirely
unused when they could have been training data or a genuine development set.

Neither of these invalidates a result. Both belong in the paper's limitations,
and the second is cheap to fix later by folding dev into train.

---

## 5. Outside the brief: the stored B2 results were not reproducible

Found while reproducing the fold boundaries, and more serious than anything in
§1.1–§1.4.

`runs/b2/results.json` reported **n = 2,209**. Rebuilding `build_examples()`
from the corpus gives:

| Corpus state | B2 examples |
|---|---|
| Current `awards.jsonl` (after the outcome reclassification) | **2,308** |
| `awards.jsonl.bak` (before it) | **2,204** |
| **What the stored results claim** | **2,209** |

**2,209 matches neither.** The scored B2 run was computed against a third state
of the award corpus that no longer exists on disk — most likely an intermediate
during the outcome-rule work. The results file carried no record of its input,
so there is no way to recover which.

This is the failure mode `src/bima/runprov.py` was built for, demonstrated on
real data: a results file that cannot name the corpus it was computed over is
not reproducible, however correct its arithmetic was at the time.

### Action taken

1. **B2 re-run on the current corpus**, n = 2,308, with an input digest.
2. **Per-example predictions now saved** to `runs/b2/predictions.json` — the
   out-of-fold probability for every arm, raw and calibrated, with each
   example's `source_doc` cluster and fold index. Phase 2 needs these for
   clustered standard errors, paired comparisons and equal-mass ECE; without
   them every re-analysis would require a full re-run.

### What moved

| Arm | Accuracy (stored, n=2,209) | Accuracy (re-run, n=2,308) | macro-F1 stored → re-run |
|---|---|---|---|
| majority | 0.533 | **0.466** | 0.348 → 0.405 |
| logreg (metadata) | 0.799 | **0.789** | 0.799 → 0.788 |
| lightgbm (metadata) | 0.833 | **0.834** | 0.832 → 0.834 |
| lightgbm (+ tfidf) | 0.852 | **0.847** | 0.852 → 0.847 |

The ordering is unchanged and every model arm moves by ≤ 0.010. The majority
baseline moves most (−0.067 accuracy), which is expected: reclassification
added 290 determined outcomes and shifted the class balance, and a constant
predictor is exactly the arm most sensitive to that.

**The headline finding is untouched and, if anything, sharper.** In the best
arm's reliability table the 0.8–0.9 confidence bin now holds 82 predictions at
mean confidence **0.849** and **50.0% accuracy** — a coin flip announced with
85% confidence, on the re-run as on the original. The 0.7–0.8 bin is 55.0%
accurate and the 0.6–0.7 bin 50.0%. Isotonic moves overall ECE 0.1227 → 0.0692.

All figures in the paper that cite B2 must be updated to the n = 2,308 run.

---

## Actions carried into Phase 2

- Use `runs/b2/predictions.json` (n = 2,308), not the superseded summary file.
- A1 is **n = 12 claims**; B4 is **n = 26 claims**.
- Cluster A3 by **award** (99 clusters, 3.57 examples each), B2 by
  **source document** (20 clusters), B1 by **held-out document** (4 clusters).
- A1, B4 and B2 arms are **paired** on the same items; comparisons must be
  paired differences.
- No re-run needed for the prompted A3 arms.
- Fold 5's 126-row calibration slice is the weakest point in the B2 calibration
  numbers and should be visible in the intervals.
