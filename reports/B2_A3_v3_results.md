# B2: A3 health v3 results (re-split, retrain, prompted arms incl. Sonnet 5.5 and Opus 5.5)

Written 28 Nov 2026 (lead branch `lead/research`) from `results/a3_v3.json`, the HEADLINE rows N-A3-1 to N-A3-7
and REPORT_FOR_REVIEW Track B Report 4. Design and both amendments: `reports/B2_design.md` (split and arms fixed
11 Nov before any training; amendment 2, the Sonnet 5.5 / Opus 5.5 arms, committed `dd8d65e` before any call to
either model). Everything below is **measured** on the frozen v3 test unless marked otherwise.

Reproduce:

```
BIMA_DATA_ROOT=<data checkout> python scripts/analyse_a3_v3.py            # needs runs/a3_v3/test and runs/a3_v3_prompted
python scripts/project_a3_v3_frontier.py                                   # the L10 cost projection (dev pilot only)
```

## 1. What was tested

* **Task.** A3 health entailment: does the award's premise entail, contradict or not mention the hypothesis about a
  policy clause? Labels are made by rules from the award's outcome (`bima.eval.entailment.build`), not by people.
* **Test set.** 794 examples, 229 awards, 5 Ombudsman books (5, 6, 9, 13, 15); ENT/CON/NM 133 / 203 / 458. No award,
  normalised premise or near-duplicate pair (5-shingle Jaccard ≥ 0.8) crosses train, dev and test. Split hashes in
  `results/a3_v3_split.json`, re-checked on 27 Nov before the new calls.
* **Fine-tuned arms (5).** bert-base, legal-bert, InLegalBERT, ModernBERT-large, InLegalBERT+ContractNLI. Learning
  rate chosen on dev only (`results/a3_v3_lr.json`, `test_seen: false`), 5 seeds each, early stopping on dev, best
  epoch kept, test scored once (`results/a3_v3_models.json`, 25 models with hashes).
* **Prompted arms.** Phase 2's prompt, system prompt, 3 balanced shots from v3 train and last-label parser,
  zero-shot and 3-shot, through Message Batches. Unparsed or refused answers count as wrong (none occurred for any
  Claude arm).

| Model | Settings | Runs | Date | Spend | Ledger task |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | defaults (no temperature, default effort) | 3 | 13 Nov | $0.79 | B3_ladder |
| Gemini 2.5 Flash-Lite | temperature 0, OpenRouter | 3 | 13 Nov | ≈ $0.50 | B3_ladder |
| Claude Haiku 4.5 | temperature 0 | **1** (cap) | 16 Nov | $1.28 | B3_ladder |
| **Claude Sonnet 5.5** | defaults (adaptive thinking; default effort high) | **2** | 27 Nov | $8.80 | B2_frontier_arms |
| **Claude Opus 5.5** | defaults (adaptive thinking; default effort medium) | **2** | 27 Nov | $17.99 | B2_frontier_arms |

**Why 2 runs, not 3, for Sonnet and Opus.** Amendment 2 fixed the rule before any test call: a 30-example **dev**
pilot (seed 20261127; $0.48; 0 of 120 answers unparsed) measured tokens per call, the projection
(`results/a3_v3_frontier_projection.json`) gave $5.05 (Sonnet) and $10.99 (Opus) per test run with a 1.25 safety
factor, and the largest run count fitting the $39.52 left in the $40 cap was 2 ($32.08). Actual cost of the two test
runs was $26.80 (test answers were longer than on the pilot: mean output 124 and 136 tokens against 74 and 119). Nothing in the
prompt, shots, parser or settings changed after the pilot. Pass^k for these arms is pass^2, not pass^3, so it is not
directly comparable with Haiku 5.5's pass^3.

## 2. Results per arm (macro-F1; award-clustered percentile bootstrap, 10,000 resamples, runs averaged within each resample)

| Arm | Macro-F1 [95% CI] | Runs (sd) | Pass^k | F1 ENT / CON / NM | v2 (old) |
|---|---|---|---|---|---|
| **3-shot Opus 5.5** | **0.793** [0.754, 0.830] | 2 (0.004) | 0.831 (k=2) | 0.769 / 0.688 / 0.923 | 0.809 |
| 3-shot Sonnet 5.5 | 0.790 [0.752, 0.825] | 2 (0.006) | 0.829 (k=2) | 0.737 / 0.708 / 0.925 | 0.804 |
| zero-shot Opus 5.5 | 0.789 [0.750, 0.826] | 2 (0.005) | 0.821 (k=2) | 0.764 / 0.687 / 0.916 | 0.780 |
| zero-shot Sonnet 5.5 | 0.778 [0.738, 0.816] | 2 (0.000) | 0.817 (k=2) | 0.746 / 0.681 / 0.906 | 0.782 |
| 3-shot Haiku 5.5 | 0.745 [0.707, 0.781] | 3 (0.008) | 0.777 (k=3) | 0.647 / 0.669 / 0.919 | 0.770 |
| zero-shot Haiku 5.5 | 0.739 [0.702, 0.775] | 3 (0.002) | 0.751 (k=3) | 0.678 / 0.653 / 0.888 | 0.734 |
| ModernBERT-large (lr 1e-5) | 0.727 [0.690, 0.761] | 5 seeds (0.016) | — | 0.606 / 0.637 / 0.937 | 0.836 |
| 3-shot Haiku 4.5 | 0.708 [0.665, 0.748] | 1 | — | 0.626 / 0.592 / 0.905 | 0.828 |
| bert-base (lr 1e-5) | 0.699 [0.664, 0.732] | 5 (0.030) | — | 0.515 / 0.657 / 0.925 | 0.814 |
| InLegalBERT (lr 3e-5) | 0.696 [0.662, 0.729] | 5 (0.022) | — | 0.526 / 0.625 / 0.938 | 0.836 |
| legal-bert (lr 2e-5) | 0.695 [0.660, 0.728] | 5 (0.054) | — | 0.493 / 0.646 / 0.947 | 0.831 |
| InLegalBERT+CNLI (lr 3e-5) | 0.685 [0.653, 0.715] | 5 (0.036) | — | 0.478 / 0.635 / 0.943 | 0.837 |
| zero-shot Gemini 2.5 Flash-Lite | 0.680 [0.637, 0.720] | 3 (0.000) | 0.756 (k=3) | 0.566 / 0.580 / 0.893 | 0.763 |
| zero-shot Haiku 4.5 | 0.668 [0.625, 0.711] | 1 | — | 0.482 / 0.627 / 0.895 | 0.702 |
| 3-shot Gemini 2.5 Flash-Lite | 0.579 [0.535, 0.621] | 3 (0.000) | 0.712 (k=3) | 0.535 / 0.293 / 0.908 | 0.693 |

Item sd (bootstrap) is 0.016–0.022 for every arm; seed sd for the encoders is 0.016–0.054, so for legal-bert the seed
is a bigger source of variation than the test items. Pass^k is the share of items right on every run (accuracy-based,
so it can exceed macro-F1). "v2 (old)" is each arm on the 2-book v2 test (351–353 examples; `results/a3_v2.json`,
`results/a3_v2_claude_models.json`); v2 and v3 are different test sets, so the column shows direction only.

**Per book** (macro-F1). Awards / examples per book: Book 13 89 / 309, Book 15 15 / 57, Book 5 6 / 23, Book 6 75 / 247, Book 9 44 / 158.

| Arm | Book 13 | Book 15 | Book 5 | Book 6 | Book 9 |
|---|---|---|---|---|---|
| 3-shot Opus 5.5 | 0.832 | **0.434** | 0.591 | 0.839 | 0.706 |
| 3-shot Sonnet 5.5 | 0.829 | 0.457 | 0.530 | 0.826 | 0.736 |
| 3-shot Haiku 5.5 | 0.782 | 0.452 | 0.613 | 0.792 | 0.593 |
| ModernBERT-large | 0.667 | **0.584** | 0.504 | 0.787 | 0.683 |
| InLegalBERT+CNLI | 0.614 | 0.591 | 0.517 | 0.696 | 0.758 |

The best prompted arm beats ModernBERT on four books and loses on Book 15 by 0.15; every prompted arm scores
0.29–0.46 on Book 15 and every encoder 0.56–0.61. Book 15 has only 15 awards and Book 5 only 6, so these book
scores carry no intervals and the Book 15 reversal is weak evidence on its own.

## 3. Paired differences (same examples, award-clustered bootstrap, two-sided bootstrap p, BH within each family)

**Primary family (6; fixed in the design): each fine-tuned arm minus the best prompted arm, now 3-shot Opus 5.5;
plus InLegalBERT+CNLI minus InLegalBERT.**

| Comparison | Difference [95% CI] | p (BH) |
|---|---|---|
| ModernBERT-large − 3-shot Opus 5.5 | **−0.067** [−0.115, −0.019] | 0.0065 |
| bert-base − 3-shot Opus 5.5 | −0.094 [−0.144, −0.046] | < 0.0002 |
| InLegalBERT − 3-shot Opus 5.5 | −0.097 [−0.146, −0.049] | < 0.0002 |
| legal-bert − 3-shot Opus 5.5 | −0.098 [−0.149, −0.049] | < 0.0002 |
| InLegalBERT+CNLI − 3-shot Opus 5.5 | −0.108 [−0.156, −0.060] | < 0.0002 |
| InLegalBERT+CNLI − InLegalBERT | −0.011 [−0.029, +0.007] | 0.24 |

("< 0.0002": no bootstrap resample of 10,000 crossed zero.) All five fine-tuned − best-prompted differences are
negative and survive BH. Four are larger than the design's detectable size (≈ 0.076). ModernBERT's −0.067 is below
it; under the pre-registered rule its size counts as unresolved, though its sign is clear.

**Continuity family (6; amendment 2): the same contrasts against 3-shot Haiku 5.5, the best prompted arm before
27 Nov.** Unchanged from N-A3-6: −0.018 (ModernBERT, [−0.066, +0.028]) to −0.060 (InLegalBERT+CNLI,
[−0.107, −0.012]); none significant after BH (p_BH 0.075 to 0.44; ContractNLI p_BH 0.29 in this family).

**Secondary family (4; amendment 2): each new arm minus 3-shot Haiku 5.5.**

| Comparison | Difference [95% CI] | p (BH) |
|---|---|---|
| 3-shot Opus 5.5 − 3-shot Haiku 5.5 | +0.049 [+0.017, +0.081] | 0.0056 |
| 3-shot Sonnet 5.5 − 3-shot Haiku 5.5 | +0.045 [+0.016, +0.076] | 0.0056 |
| zero-shot Opus 5.5 − 3-shot Haiku 5.5 | +0.045 [+0.014, +0.076] | 0.0072 |
| zero-shot Sonnet 5.5 − 3-shot Haiku 5.5 | +0.033 [−0.000, +0.067] | 0.050 |

Three of four are clear of zero after BH. All four are smaller than the detectable size, so under the pre-registered
rule the size of the gain over Haiku 5.5 is unresolved: it lies roughly between +0.015 and +0.08. Opus 5.5 v. Sonnet
5.5 (3-shot, 0.793 v. 0.790) was not a pre-registered comparison; the point gap is 0.004, far below anything this
test set can resolve.

## 4. What this means

1. **Fine-tuned encoders lose to prompted frontier models on A3 v3, and now by a resolvable margin.** Every encoder is
   0.067–0.108 below 3-shot Opus 5.5, all significant after BH. Before 27 Nov the claim was only "fine-tuning does
   not beat prompting" (N-A3-6, no difference significant). The stronger statement is now supported. It rests on
   rule-made labels and 229 awards from 5 books, and it reverses on one small book (Book 15, 15 awards).
2. **Model size buys about 0.03–0.05 macro-F1 over Haiku 5.5**, at about 17× (Sonnet) and 34× (Opus) Haiku 5.5's
   cost per run ($4.40 and $9.00 per run v. $0.26).
3. **Shots barely matter for the 5.5-generation models** (3-shot minus zero-shot: Opus +0.004, Sonnet +0.012,
   Haiku 5.5 +0.005; not tested formally). They hurt Gemini Flash-Lite (−0.101) and help Haiku 4.5 (+0.040).
4. **ContractNLI pretraining doesn't help on health v3:** −0.011 [−0.029, +0.007].
5. **Old v. new.** From v2 to v3 the encoders fell 0.10–0.15 and Haiku 4.5 3-shot fell 0.12, but the 5.5-generation
   models moved by −0.025 to +0.009 (Opus 3-shot 0.809 → 0.793, zero-shot 0.780 → 0.789; Sonnet 3-shot 0.804 →
   0.790; Haiku 5.5 3-shot 0.770 → 0.745, zero-shot 0.734 → 0.739). So the drop depends on the model: the v3 books
   are harder for Haiku 4.5 and the encoders, much less so for the newest models. The encoders may also have lost
   the benefit of v2's train–test overlap, which a prompted model never had. This is an interpretation of two
   different test sets, not a tested contrast.

**What would weaken these claims:** labels made by rules (`docs/LIMITATIONS.md`; the 200-example hand label check
in `tools/b8_a3_labels` would test them); 5 test books, with Book 15 reversing the ranking; training data that is 31%
smaller than v2's (1,850 v. 2,670), stated in advance as a cost to the encoders; and 2 runs, not 3, for the new arms.

## 5. M2 and M3: what they covered (they are B3 runs, not B2)

The lead prompt asks this report to state what M2 and M3 covered. **Neither touched A3.** Both are runs of the B3
model ladder on the 300 synthetic test claims (claim arithmetic; synthetic bills only), direct method, 1 run each
(`reports/B3_design.md`, `reports/B3_results.md`, `results/b3_m2_low.json`, `results/b3_m3_high.json`,
`results/b3_m3_medium.json`).

* **M2, planned as "the newest 4 models, direct arm, default v. lowest effort".** Run at effort **low** for 3 models:
  Haiku 5.5 (0.597 [0.540, 0.651]), Sonnet 5.5 (0.783 [0.733, 0.826]) and Opus 5.5 (0.970 [0.944, 0.984]), each
  against its default-effort cell from the main run (0.653, 0.973, 0.953). **The fourth model, Fable 5.2 at low
  effort, was refused by the ledger** (reservation $4.92, `reserve_nov` spent) and was not run; Fable 5.2 has only
  its default-effort cell (0.987).
* **M3, planned as "an effort sweep at 3 levels".** Opus 5.5: low / medium (its default) / high = 0.970 / 0.953 /
  0.967. Sonnet 5.5: low / medium / high (its default) = 0.783 / 0.733 / 0.973. Assembled from the main run, M2 and
  M3. No `xhigh` or `max` cell, no Haiku 5.5 or Fable 5.2 sweep, and no repeated runs. Sonnet 5.5 recorded 0
  thinking tokens at low and medium; that is what the API reported, not a measured absence of reasoning.
* Neither was run on A3. The A3 arms above use each model's **default** effort only; no effort sweep exists for A3.

## 6. R2 (life, recent awards), re-checked against `results/r2_life.json` (unchanged since 14 Oct)

The design asks for R2 in full here. All numbers below match `reports/R2_life_recent.md` and the result file.

* **ContractNLI effect, original life test** (415 examples, 134 awards, 3 seeds, 4,387 training examples):
  bert-base +0.050 [+0.015, +0.083], InLegalBERT +0.030 [+0.005, +0.055], legal-bert −0.025 [−0.048, −0.003],
  ModernBERT +0.024 [−0.003, +0.051].
* **Recent test** (431 examples, 136 awards, 2018–2023 documents): bert-base +0.054 [+0.014, +0.093], InLegalBERT
  +0.051 [+0.022, +0.083], legal-bert +0.063 [+0.026, +0.099], ModernBERT +0.027 [−0.005, +0.060].
* **Best life arm:** ModernBERT-large+CNLI 0.662 [0.604, 0.717] (old test), 0.674 [0.625, 0.723] (recent).
* **2.3× the training data moved old-test scores by −0.014 to +0.036.**
* No prompted arm and no dev tuning in R2 (Phase 7 hyperparameters), so R2 says nothing about fine-tuning v. prompting
  on life. ContractNLI's effect is encoder- and test-set-specific on life; on health v3 it is null.

## 7. Spend and provenance

* `B2_frontier_arms` ($40): pilot $0.48 (2 batches, 120 requests), test $26.80 (2 batches, 6,352 requests); total
  **$27.27**, $12.73 left. A first pilot attempt reserved $0.90 and failed on a missing key before any request was
  sent; that reservation was cancelled in the ledger.
* Batches: pilot `msgbatch_013fThtHqbLZnaJ4JphQVtNf` (Sonnet), `msgbatch_01QB9ztZWb3PaGD1FosVowdd` (Opus); test
  `msgbatch_01BU1ubZweU7xyGqcAQrZjXk` (Sonnet), `msgbatch_01MAdTU7tD2ZqHBKv28TgUci` (Opus).
* Per-request rows: `runs/a3_v3_prompted/rows.jsonl` (gitignored; 17,468 rows; copied from the Track B checkout's
  `runs/` and extended), pilot rows in `runs/a3_v3_frontier_pilot/`.
* Earlier prompted arms: Haiku 5.5 and Gemini charged to `B3_ladder`, Haiku 4.5 after the owner moved $0.60 (16 Nov).
