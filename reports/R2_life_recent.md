# R2: the recent life awards folded into Phase 7

Track B, 14 October 2026. Design fixed before running:
`reports/R2_R3_design.md`. Data: `results/r2_life_dataset.json`. Results:
`results/r2_life.json`. 24 runs on the GPU (4 encoders × with and without
ContractNLI × seeds 0, 1, 2), about 3.6 hours.

## Question

Phase 7 found ContractNLI pretraining raised macro-F1 on 4 of 4 encoders
(+0.021 to +0.043), but no single interval cleared zero at n = 415 and 1,870
training examples. With 2.3 times the training data (4,387 examples), does
the effect become clear, stay null, or reverse?

## Primary result (pre-registered): the ContractNLI effect on `test_old`

| Encoder | +CNLI − plain, seed-mean macro-F1 | 95% interval (award-clustered) | Excludes zero? |
|---|---|---|---|
| bert-base-uncased | **+0.050** | [+0.015, +0.083] | yes, positive |
| InLegalBERT | **+0.030** | [+0.005, +0.055] | yes, positive |
| ModernBERT-large | +0.024 | [−0.003, +0.051] | no |
| legal-bert-base-uncased | **−0.025** | [−0.048, −0.003] | yes, **negative** |

**3 of 4 intervals exclude zero, but not in one direction: two encoders gain
from ContractNLI and legal-bert loses.** Phase 7's "positive on 4 of 4"
pattern of point estimates does not hold with more data. The effect depends
on the encoder; it is not a general gain.

## The recent test set (431 examples, 136 awards, 17 held-out recent documents)

| Encoder | +CNLI − plain | 95% interval |
|---|---|---|
| bert-base-uncased | +0.054 | [+0.014, +0.093] |
| InLegalBERT | +0.051 | [+0.022, +0.083] |
| legal-bert-base-uncased | +0.063 | [+0.026, +0.099] |
| ModernBERT-large | +0.027 | [−0.005, +0.060] |

On awards from the recent period (2018–2023), ContractNLI helps 3 of 4
encoders clearly, legal-bert included. legal-bert's sign flips between the
two test sets, which is a reason to report the effect per encoder and per
test set, not as one number.

## Best scores

| Arm | `test_old` macro-F1 | `test_recent` macro-F1 |
|---|---|---|
| ModernBERT-large +CNLI | **0.662** [0.604, 0.717] | **0.674** [0.625, 0.723] |
| legal-bert | 0.647 | 0.605 |
| InLegalBERT +CNLI | 0.647 | 0.660 |
| bert-base-uncased | 0.551 (lowest) | 0.582 (lowest) |

## More data barely moved the old test set

Each arm against its Phase 7 score on the same 415 examples: changes run from
**−0.014 to +0.036** (legal-bert +0.036, ModernBERT +CNLI −0.014). With 2.3×
the training data, life entailment did not get materially easier. The task
looks limited by its labels (regex-derived outcomes and grounds) more than by
the amount of data.

## Caveats

* The recent awards were deduplicated by text when the R2 dataset was built
  (8,249 → 8,179); the corpus-wide deduplication done later the same day does
  not change this dataset.
* Seeds are averaged within each bootstrap resample, never pooled as extra
  examples (the Phase 7 McNemar did that, PAPER_FACTS Q3).
* No dev-set tuning: same hyperparameters as Phase 7.

## For the paper

Replace "ContractNLI pretraining helps every encoder on life awards" with:
"With 4,387 training examples, ContractNLI pretraining helped bert-base
(+0.050) and InLegalBERT (+0.030) and hurt legal-bert (−0.025) on the original
life test set, all with intervals clear of zero. ModernBERT's +0.024 was not
resolved. On recent awards it helped three of four encoders. The effect is
encoder-specific, not universal."
