# 07 — The life-line entailment set

Phase 7. No API spend; local GPU. Built 24 September 2026, **rebuilt and
re-analysed 25 September 2026** after silent bugs 18 and 19.
Builder: `scripts/build_life_entailment.py`. Analysis:
`scripts/analyse_a3_life.py`. Data: `data/processed/a3_life_entailment/`.
Results: `runs/a3_life/`, `results/a3_life.json`.

> **This report has been rewritten.** Its first version was computed against a
> dataset in which 2,622 of the 5,930 life award rows were exact duplicates and
> the negative sampler could emit the same ground twice. Every headline it
> carried has been withdrawn. The corrected findings are narrower, and they
> point in the opposite direction on the question the phase was built to answer.
> §6 lists exactly what changed.

**The corrected result: ContractNLI pretraining helps every encoder tried, and
the Indian-legal rung buys nothing on the life line. The transfer chain that
Phase 7 was built to validate does not survive its own dataset being fixed.**

---

## 1. The dataset, corrected

Two defects inflated it. `build()` generated one example set per award *row*,
and 44% of the life rows are exact duplicates of another row — same id, same
text, because the source bundle printed the award twice (**silent bug 18**).
Separately, the negative sampler stepped through the unpleaded grounds with a
stride of 7 modulo their count; with exactly seven remaining, stride 7 is stride
0, so both "negatives" were the same ground with the same example id
(**silent bug 19**). Restricting the life sampler to eight grounds made that
fire on every award pleading exactly one.

| | Health (A3) | Life, as first reported | **Life, corrected** |
|---|---|---|---|
| Source awards | 3,525 | 5,930 | **3,308 distinct** |
| Examples | 3,419 | 4,226 | **2,314** |
| Train / dev / test | 2,812 / 254 / 353 | 3,450 / 38 / 738 | **1,870 / 29 / 415** |
| Distinct test examples | 353 | **294** | **415** |
| Source documents | 15 / 2 / 3 | 36 / 4 / 6 | 36 / 4 / 6 |

The test set reported as 738 examples contained **294 distinct** (premise,
hypothesis, label) triples. The duplicates carried double weight in macro-F1 and
every interval was computed against an *n* that did not exist.

Health was unaffected: 3,525 rows, 3,525 distinct, and zero duplicate example
ids in any split. That is why neither defect showed on the line the code was
developed against.

### Integrity, now checked *within* splits as well as between

The original builder verified that no pair of splits shared a document or an
example id. It passed, and it could not have failed — the duplication was inside
each split, not across it. Both checks now run:

```
train/dev/test: no shared documents, no shared example ids   (as before)
train: 1870 rows, 1870 distinct example ids                  (new check)
test:   415 rows,  415 distinct example ids                  (new check)
```

Seven train rows remain identical in premise, hypothesis and label. Those are
two genuinely distinct awards with identical text — real-world duplication, not
a code defect, and confined to train.

Label distribution on test: NOT_MENTIONED 268, ENTAILED 96, CONTRADICTED 51.

---

## 2. The ladder on life

Eight arms: four encoders, each with and without ContractNLI pretraining. Three
seeds each, identical hyperparameters to A3 (3 epochs, batch 8, lr 2e-5, 512
tokens, zero tuning). n = 415.

| Arm | Params | macro-F1 | Accuracy | ms/example |
|---|---|---|---|---|
| **ModernBERT-large +CNLI** | **396M** | **0.676 ±0.006** | **0.820** | 17.9 |
| ModernBERT-large | 396M | 0.641 ±0.021 | 0.792 | 17.9 |
| InLegalBERT +CNLI | 109M | 0.634 ±0.019 | 0.789 | 4.6 |
| legal-bert-base-uncased +CNLI | 109M | 0.632 ±0.010 | 0.796 | 4.6 |
| legal-bert-base-uncased | 109M | 0.612 ±0.008 | 0.769 | 4.6 |
| InLegalBERT | 109M | 0.608 ±0.037 | 0.765 | 4.6 |
| bert-base-uncased +CNLI | 109M | 0.591 ±0.009 | 0.757 | 4.6 |
| bert-base-uncased | 109M | 0.548 ±0.028 | 0.757 | 4.6 |

---

## 3. The statistic the first version got wrong

Two tests are reported for every comparison, because they answer different
questions and on this dataset they disagree.

**McNemar on per-item correctness** is a test about *accuracy*. It is the right
paired test when the question is "does this arm get more items right".

**A paired bootstrap on macro-F1** (10,000 resamples of the test examples) is
the right test when the question is about macro-F1, which is what this phase
reports — because macro-F1 weights the three classes equally and the test set is
65% NOT_MENTIONED.

They come apart exactly where it matters:

> `bert-base +CNLI` and `bert-base` have **identical accuracy** — 0.757 and
> 0.757, McNemar p = 0.92 — and differ by **+0.043 macro-F1**. ContractNLI did
> not reduce the number of errors; it moved them off the rare classes.
> Reporting only McNemar would have called that no difference. Reporting only
> macro-F1 would have called it a win.

### Every macro-F1 interval spans zero

| Comparison | Δ macro-F1 | 95% CI | Excludes zero |
|---|---|---|---|
| +CNLI, bert-base | +0.043 | [−0.020, +0.127] | No |
| +CNLI, ModernBERT-large | +0.036 | [−0.027, +0.108] | No |
| +CNLI, InLegalBERT | +0.026 | [−0.049, +0.121] | No |
| +CNLI, legal-bert-base | +0.021 | [−0.029, +0.085] | No |
| ModernBERT-large +CNLI − best 109M | +0.042 | [−0.022, +0.119] | No |
| ModernBERT-large − best 109M | +0.007 | [−0.053, +0.065] | No |
| InLegalBERT − legal-bert (plain) | −0.004 | [−0.074, +0.073] | No |
| InLegalBERT − legal-bert (+CNLI) | +0.002 | [−0.061, +0.060] | No |

**At n = 415 with three seeds, this ladder cannot resolve macro-F1 differences
of the size it exhibits.** The CONTRADICTED class has 51 test examples, and its
F1 drives most of the width.

### What survives on accuracy, after Benjamini-Hochberg

Family of 8 comparisons.

| Comparison | Raw p | Adjusted | Significant |
|---|---|---|---|
| **+CNLI, legal-bert-base** | 0.0024 | **0.0062** | **Yes** |
| **+CNLI, ModernBERT-large** | 0.0026 | **0.0062** | **Yes** |
| **+CNLI, InLegalBERT** | 0.0031 | **0.0062** | **Yes** |
| **ModernBERT-large +CNLI − InLegalBERT +CNLI** | 0.0015 | **0.0062** | **Yes** |
| +CNLI, bert-base | 0.9151 | 0.9151 | No |
| InLegalBERT − legal-bert (+CNLI) | 0.4214 | 0.6742 | No |
| InLegalBERT − legal-bert (plain) | 0.6336 | 0.8447 | No |
| ModernBERT-large − InLegalBERT +CNLI | 0.7824 | 0.8942 | No |

---

## 4. What this establishes

**ContractNLI pretraining helps.** It raises macro-F1 on **4 of 4** encoders
(+0.021 to +0.043) and accuracy significantly on **3 of 4** after correction. No
single macro-F1 interval clears zero, so the evidence is the *consistency of the
sign*, not any one comparison. Four of four in the same direction is suggestive
(a sign test gives p = 0.125) and is stated as such.

**ContractNLI also stabilises training**, on 3 of 4 models:

| Model | Seed sd before | after |
|---|---|---|
| ModernBERT-large | 0.021 | **0.006** |
| InLegalBERT | 0.037 | **0.019** |
| bert-base | 0.028 | **0.009** |
| legal-bert-base | 0.008 | 0.010 |

That is arguably the more useful finding: for a 512-token encoder trained on
1,870 examples, a run whose seed sd is 0.006 is one you can report from three
seeds. One at 0.037 is not.

**The Indian legal register buys nothing on life.** InLegalBERT against
legal-bert-base is −0.004 plain and +0.002 with ContractNLI; McNemar p = 0.63
and 0.42. A clean null, and the direct contradiction of what this phase set out
to confirm.

**The 396M model is ahead.** ModernBERT-large +CNLI leads the best 109M arm by
+0.042 macro-F1 (interval spanning zero) and significantly on accuracy
(adjusted p = 0.0062), at four times the latency.

---

## 5. Per-class

| Arm | ENTAILED | CONTRADICTED | NOT_MENTIONED |
|---|---|---|---|
| ModernBERT-large +CNLI | 0.652 | 0.411 | 0.951 |
| InLegalBERT +CNLI | 0.667 | 0.346 | 0.946 |

**CONTRADICTED remains the hard class on life**, best F1 0.411, and it is
substantively hard rather than statistically hard. On life, CONTRADICTED means
the ombudsman considered a Section 45 non-disclosure defence and rejected it,
which turns on whether the suppression was *material* and whether the insurer
discharged its burden. Those awards reason at length before reversing, and 512
tokens of premise frequently does not reach the turn.

A CONTRADICTED F1 of 0.411 is not deployable for a claimant-facing system, and
that conclusion is unchanged from the first version of this report.

---

## 6. What changed in the paper's claims

**Withdrawn — all four headlines of the first version:**

1. ~~"InLegalBERT + ContractNLI is the best rung on life."~~ ModernBERT-large
   +CNLI is, by +0.042.
2. ~~"Every rung adds, in the order the transfer hypothesis predicts."~~
   InLegalBERT does not beat legal-bert-base; it is 0.004 *behind* plain and
   0.002 ahead with ContractNLI, both nulls.
3. ~~"The 109M transfer chain beats the 396M model by 0.050, reversing the
   health ordering."~~ Reversed again by the fix: the 396M model leads.
4. ~~"The ladder separates where it did not on health (sd 0.061 < spread
   0.116)."~~ That comparison was computed on duplicated data. No macro-F1
   difference in the corrected ladder clears zero.

**Withdrawn — dataset:**

5. ~~"4,226 examples from 5,930 life awards, split 3,450 / 38 / 738."~~
   2,314 examples from 3,308 distinct awards, split 1,870 / 29 / 415.

**New:**

6. ContractNLI pretraining raises macro-F1 on 4 of 4 encoders and accuracy
   significantly on 3 of 4 (BH-adjusted p = 0.0062). This is the transfer result
   that survives, and it is about the entailment rung, not the Indian-legal one.
7. ContractNLI lowers seed variance on 3 of 4 encoders, by up to 3.5×.
8. The Indian legal register is a **null** on the life line, against a clear
   positive on health. Whatever InLegalBERT contributes is line-specific.
9. Macro-F1 and accuracy dissociate on this task: an arm can gain 0.043 macro-F1
   at identical accuracy. Any paper reporting macro-F1 and testing with McNemar
   is testing the wrong quantity.

**Unchanged:**

10. CONTRADICTED is the hard class on life (best F1 0.411), inverting health.
11. The dev split is unusably small (29 examples, 4 documents) and was used for
    nothing, so it costs no validity.

**Still open:** whether any of these macro-F1 differences is real. The corrected
test set is 415 examples and the intervals are 0.06–0.15 wide. Settling the
ContractNLI question needs either more life awards — 8,249 more are parsed and
unused in `awards_recent.jsonl` — or more seeds.
