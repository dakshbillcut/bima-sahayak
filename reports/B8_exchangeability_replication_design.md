# B8 item 5: exchangeability replication on a second model family (pre-registration)

Written and committed **before the first forward pass** (13 Nov 2026).

## Question

R3 found that Qwen2.5-3B assigns the published order of Ombudsman awards a
higher likelihood than an equally coherent control ordering (t = +2.65,
p = 0.0105, 56 usable sequences; `reports/R3_exchangeability_3B.md`). Is that
a property of the Qwen family's training data, or does it replicate on a model
from a different developer trained on a different, documented corpus?

## Design: only the model changes

| | R3 | B8 item 5 |
|---|---|---|
| Model | Qwen/Qwen2.5-3B (Alibaba) | **HuggingFaceTB/SmolLM3-3B-Base** (Hugging Face; ~3.1B; base, not instruct; ungated) |
| Award file | `awards.jsonl` as it was on 14 Oct, sha256 `34647c33651b26ea…` | the same bytes, now `awards.with_duplicates.jsonl` (hash checked: identical) |
| Sequences / shuffles / run length / excerpt | 60 / 100 / 12 / 600 chars | same |
| Sequence seed | 20260924 | same, so the 60 sequences are identical |
| Control | insurer-sorted ordering | same |
| Weights dtype | float16 | **bfloat16** (SmolLM3 is published in bf16; float16 risks overflow in its activations. Every comparison is within one model, so dtype does not enter the test) |

Why SmolLM3-3B-Base: a different developer and pre-training mixture, the same
parameter count as the R3 model (so size is not a second variable), open
weights without a licence gate, and a published description of its training
data. Llama-3.2-3B and Gemma-2-2B were considered and not used: both need a
licence acceptance on a Hugging Face account, which this machine does not
have (the owner's HF token has not arrived).

## Primary analysis (fixed now)

Two-sided one-sample t-test of the canonical-minus-control z excess over the
sequences where the control differs from the canonical order, α = 0.05,
exactly as R3. Reported beside the uncontrolled Fisher statistic.

**Pre-registered secondary** (post-hoc in R3, fixed in advance here): the
same test excluding the sequences that contain an award duplicated in the
14 Oct deduplication (`award_duplicates.jsonl`).

## What each result would mean

* **Significant positive excess (p < 0.05):** the order effect replicates
  across families. The paper says both open models show sensitivity to the
  published order, which is consistent with exposure to the published books
  and inconsistent with a Qwen-only artefact.
* **Null:** the R3 finding is family-specific. The paper reports R3 as one
  model's result, not as evidence about open models generally. This
  **weakens** R3's claim and is reported as such.
* **Significant negative excess:** reported as is; no interpretation beyond
  "the control is favoured".

n = 60 sequences is fixed by R3 (identical sequences are the point). With R3's
observed effect size (mean excess / sd ≈ 0.35), a two-sided test at α = 0.05
on 56 sequences has power ≈ 0.75; a null here is therefore weak evidence of
absence, and is reported with that caveat.

## Command

```
BIMA_DATA_ROOT=<data checkout> python scripts/run_exchangeability.py \
  --model HuggingFaceTB/SmolLM3-3B-Base --dtype bfloat16 \
  --awards <data checkout>/data/processed/awards.with_duplicates.jsonl \
  --sequences 60 --shuffles 100 --run-length 12 --resume
```

Output: `results/exchangeability__HuggingFaceTB-SmolLM3-3B-Base.json`.
GPU: RTX A4000, about 1 hour plus a ~6 GB download.
