# B8 item 5: exchangeability replication on SmolLM3-3B-Base (result)

Design pre-registered before the first forward pass:
`reports/B8_exchangeability_replication_design.md` (commit `2e44d07`).
Run finished 12 Nov 2026, 23:17 UTC, on the RTX A4000 (bfloat16).

## Result

| | Qwen2.5-3B (R3, re-scored as the check) | **SmolLM3-3B-Base** |
|---|---|---|
| Sequences with p < 0.05 (canonical v. shuffled) | 29/60 | 36/60 (3.0 expected under the null) |
| Mean z, canonical v. shuffled | — | +1.83 |
| Mean z, insurer-sorted control | — | +1.55 |
| Control identical to canonical | 4/60 | 4/60 |
| **Primary: canonical − control excess, one-sample t** | +0.581, t = +2.65, **p = 0.0105** (n = 56) | **+0.303, t = +1.66, p = 0.102** (n = 56) |
| Secondary (pre-registered): without sequences holding a duplicated award | +0.518, t = +2.31, p = 0.025 (n = 51) | +0.309, t = +1.66, p = 0.103 (n = 51) |
| Sequences holding a duplicated award | +1.22, p = 0.26 (n = 5) | +0.25, p = 0.79 (n = 5) |
| Fisher combined p, canonical v. shuffled (no control) | — | 6.0 × 10⁻²⁸ |

The check row reproduces R3's published p = 0.0105 and its post-hoc
p = 0.025 exactly from the stored per-sequence rows, so the secondary
script applies the same rule to both models.

## What it means (as fixed in the design)

**Null on the primary test.** By the design's own rule this **weakens R3**:
the order effect is reported as one model family's result (Qwen2.5-3B), not
as evidence about open models generally.

What the run does show:

1. Both models strongly prefer the published order to random shuffles
   (Fisher p ≈ 10⁻²⁸), but SmolLM3 prefers the never-published
   insurer-sorted order almost as much. Local topical coherence explains
   most of the preference, for both families.
2. The excess has the same sign on SmolLM3 and is about half Qwen's size
   (+0.30 v. +0.58). With the design's stated power (≈ 0.75 for Qwen's
   effect size), a null at half the effect is weak evidence of absence,
   not evidence that SmolLM3 never saw the books.
3. Duplicated awards do not drive either result.

**Paper wording:** "On Qwen2.5-3B the published order is favoured over an
equally coherent control (p = 0.0105); a pre-registered replication on
SmolLM3-3B-Base, a different developer and documented pre-training mix,
shows the same direction at about half the size and is not significant
(p = 0.10, n = 56). We therefore do not claim the corpus is in open-model
pre-training data in general."

## Provenance

- Model `HuggingFaceTB/SmolLM3-3B-Base`, 3,075,098,624 parameters, bfloat16.
- Awards file sha256 `34647c33651b26ea…` (identical to R3's input);
  sequence seed 20260924; 60 sequences × 100 shuffles, run length 12,
  600-character excerpts.
- Git at run time `bd16d8d`, marked dirty only by the untracked working
  paper (`docs/paper/track_b_paper.html`); no tracked file differed.
- Python 3.11.16, torch 2.14.0+cu126, transformers 5.16.1, scipy 1.17.1.
- GPU time: about 1 hour (log `runs/b8_exch_smollm3.log`, not committed).

## Reproduce

```
BIMA_DATA_ROOT=<data checkout> python scripts/run_exchangeability.py \
  --model HuggingFaceTB/SmolLM3-3B-Base --dtype bfloat16 \
  --awards <data checkout>/data/processed/awards.with_duplicates.jsonl \
  --sequences 60 --shuffles 100 --run-length 12 --resume
BIMA_DATA_ROOT=<data checkout> python scripts/b8_replication_secondary.py
```

Outputs: `results/exchangeability__HuggingFaceTB-SmolLM3-3B-Base.json`,
`results/b8_replication_secondary.json`.
