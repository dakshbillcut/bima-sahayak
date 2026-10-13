# R2 and R3: designs fixed before running

Committed 14 October 2026, before either job started, so that neither the
model, the sample size nor the analysis can be chosen after seeing results.

## R2: the recent life awards folded into Phase 7

**Question.** Phase 7 found ContractNLI pretraining raises macro-F1 on 4 of 4
encoders (+0.021 to +0.043) but no single interval cleared zero at n = 415 and
1,870 training examples. With 2.3 times the training data, does the effect
become clear, stay null, or reverse?

**Data** (`scripts/build_life_entailment_r2.py`, `results/r2_life_dataset.json`):

| | Phase 7 | R2 |
|---|---|---|
| Recent life awards available | — | 8,249 → 8,179 after text dedup (69 same-text, 1 id already present) |
| Recent awards yielding examples (outcome determined, ground pleaded) | — | 998 |
| Train | 1,870 | **4,387** (old 1,870 + 2,517 recent) |
| Dev | 29 | 226 (unused, as before) |
| Test, old (unchanged) | 415 | **415**, byte-identical |
| Test, recent (new, held-out recent documents) | — | **431** (136 awards, 17 documents) |
| Train/test premise overlap | not checked then; 0 now | **0** (checked) |

Old documents keep their Phase 7 split; recent documents are split 75/10/15
among themselves by the same document-hash rule.

**Arms.** bert-base-uncased, legal-bert-base-uncased, InLegalBERT,
ModernBERT-large; each plain and +ContractNLI (from the saved ContractNLI
checkpoints, same seed); seeds 0, 1, 2: **24 runs**. Hyperparameters identical
to Phase 7 (3 epochs, batch 8 × accumulation 2, lr 2e-5, 512 tokens). No
tuning; dev is not used.

**Analysis** (`scripts/analyse_r2_life.py`), on each test set separately:

1. Per arm: seed-mean macro-F1 and accuracy, award-clustered percentile
   bootstrap (10,000 resamples), seeds averaged within each resample.
2. ContractNLI effect per encoder: paired difference (+CNLI − plain) of
   seed-mean macro-F1, same clustered bootstrap. **Primary result: the
   number of the 4 encoders whose interval excludes zero on `test_old`.**
3. Before/after on `test_old`: each arm's R2 score against its Phase 7 score
   (`results/a3_life.json`), same test examples.
4. No pooling of seeds as independent items (the Phase 7 McNemar did that).

Reported whatever the direction, including if the result gets weaker.

## R3: exchangeability on a larger open-weights model

**Question.** The Phase 4 exchangeability test on Qwen2.5-0.5B (494M) found
the canonical-order excess over an equally coherent control to be null
(t = +1.26, p = 0.21, 60 sequences). Does that hold on a model six times
larger, which has seen more of the web?

**Design.** Only the model changes:

| | Phase 4 | R3 |
|---|---|---|
| Model | Qwen/Qwen2.5-0.5B | **Qwen/Qwen2.5-3B** (same family, ~3.1B parameters, fp16) |
| Sequences | 60 | 60 |
| Shuffles per sequence | 100 | 100 |
| Run length | 12 awards | 12 |
| Excerpt | 600 characters | 600 |
| Seed (sequence sampling) | 20260924 | 20260924 (identical sequences) |
| Control | insurer-sorted ordering | same |

Why 3B and not 7B: a 7B model in fp16 needs ~15 GB for weights alone, which
does not fit the RTX A4000's 16 GB with 2,000-token sequences; quantisation
would change the model being tested. Primary result: the t-test on the
canonical-minus-control excess (two-sided, α = 0.05), reported beside the
uncontrolled Fisher statistic, as in Phase 4.

Caveat recorded in advance: the sequences come from `awards.jsonl`, which
contains duplicated books (the same awards twice under one filename); R3 keeps
the identical sampling so that only the model differs from Phase 4.

Command: `python scripts/run_exchangeability.py --model Qwen/Qwen2.5-3B
--sequences 60 --shuffles 100 --run-length 12` →
`results/exchangeability__Qwen-Qwen2-5-3B.json` (the 0.5B file cannot be
overwritten).

## Order and machine

Both run on the lab PC's GPU, one after the other (R3 first, ~1 h including
the ~6 GB download; then R2, ~2.5 h), with `RUNNING:` lines in `PROGRESS.md`
so Track A does not take latency measurements meanwhile.
