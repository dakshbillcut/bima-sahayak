# B3: fresh claim sets and the model ladder: results

Track B, 12 November 2026. Design: `reports/B3_design.md` (fixed before any
call, with two amendments: the owner's scope, and the measured-cost
reservations). Data: `data/benchmarks/b3/` (frozen). Analysis:
`python scripts/analyse_b3.py` → `results/b3_analysis.json`,
`results/figures/b3_ladder.csv`. **All claims are synthetic.**

## The plain answers

1. **No model reaches 100% on the full hard stratum or the stress set.**
   * Best single cells: Fable 5.2 PAL 0.99, Opus 5.5 PAL 0.99 (hard stratum); Sonnet 5.5 CoT and structured 0.99 (stress).
   * pass^3 on the hard stratum: best is Opus 5.5 PAL 0.99 [0.95, 1.00].
2. **Most remaining errors of the strongest models fall on the 11 test claims the answer-key audit flagged** (post hoc; generator wording defects: "calculus", accident carve-out). Excluding them:
   * Fable 5.2 scores **1.000** on both methods it ran;
   * Opus 5.5 PAL scores 0.990, with pass^3 on hard **1.000** (98/98).
   * So what separates the newest models is now mostly the benchmark's own ambiguity, not arithmetic.
3. **The method still matters for weaker and older models.**
   * Haiku 4.5: direct 8%, structured JSON 17%, CoT 70%, PAL 72%.
   * Sonnet 4.6 (temperature 0, no thinking): 73–85%.
   * Haiku 5.5: 58–77%, below Haiku 4.5's PAL; its own best is structured JSON.
4. **Effort can switch thinking off.** On the direct method, Sonnet 5.5 at effort low or medium produced **0 thinking tokens** and fell from 97.3% (default, high) to 78.3% (low) and 73.3% (medium). Opus 5.5 is flat across effort (95.3–97.0%). Haiku 5.5 drops from 65.3% to 59.7% at low.
5. **Fable 5.2 is not distinguishable from Opus 5.5** on direct or PAL (McNemar, p_BH = 0.65 on PAL), at 2.2× (direct) to 2.6× (PAL) Opus 5.5's cost on these runs.

## Test set (300 claims; 100 easy / 100 medium / 100 hard; run 0, default effort)

| Model | Method | All [95% CI] | Easy | Medium | Hard | Excl. flagged | Catastrophic | MAE (Rs) | Thinking tokens | Cost $ |
|---|---|---|---|---|---|---|---|---|---|---|
| fable-5-2 | pal | **0.990** [0.971, 0.997] | 0.99 | 0.99 | 0.99 | 1.000 | 3 | 1,880.82 | 111,149 | 11.85 |
| fable-5-2 | llm_direct | **0.987** [0.966, 0.995] | 0.98 | 0.99 | 0.99 | 1.000 | 4 | 2,280.02 | 110,503 | 4.07 |
| opus-5-5 | pal | **0.983** [0.962, 0.993] | 0.99 | 0.97 | 0.99 | 0.990 | 2 | 924.64 | 93,264 | 4.58 |
| sonnet-5-5 | llm_structured | **0.980** [0.957, 0.991] | 0.96 | 0.99 | 0.99 | 0.990 | 6 | 3,094.07 | 205,168 | 2.45 |
| sonnet-5-5 | llm_direct | **0.973** [0.948, 0.986] | 0.96 | 0.97 | 0.99 | 0.986 | 6 | 2,234.56 | 171,382 | 1.32 |
| opus-5-5 | llm_cot | **0.970** [0.944, 0.984] | 0.97 | 0.96 | 0.98 | 0.983 | 4 | 1,603.07 | 122,601 | 5.20 |
| sonnet-5-5 | llm_cot | **0.967** [0.940, 0.982] | 0.95 | 0.97 | 0.98 | 0.986 | 8 | 3,231.75 | 221,718 | 2.73 |
| opus-5-5 | llm_structured | **0.963** [0.935, 0.979] | 0.95 | 0.95 | 0.99 | 0.976 | 4 | 1,384.06 | 118,957 | 4.47 |
| opus-5-5 | llm_direct | **0.953** [0.923, 0.972] | 0.97 | 0.92 | 0.97 | 0.965 | 9 | 4,672.51 | 90,389 | 1.89 |
| sonnet-5-5 | pal | **0.923** [0.888, 0.948] | 0.92 | 0.92 | 0.93 | 0.941 | 13 | 3,489.56 | 181,390 | 2.00 |
| sonnet-4-6 | llm_structured | **0.847** [0.801, 0.883] | 0.81 | 0.85 | 0.88 | 0.862 | 19 | 9,736.35 | 0 | 2.35 |
| sonnet-4-6 | llm_direct | **0.787** [0.737, 0.829] | 0.79 | 0.73 | 0.84 | 0.806 | 30 | 6,826.77 | 0 | 1.72 |
| haiku-5-5 | llm_structured | **0.767** [0.716, 0.811] | 0.66 | 0.76 | 0.88 | 0.765 | 37 | 9,029.17 | 456,191 | 0.19 |
| sonnet-4-6 | llm_cot | **0.763** [0.712, 0.808] | 0.73 | 0.75 | 0.81 | 0.775 | 32 | 8,894.76 | 0 | 3.48 |
| sonnet-4-6 | pal | **0.730** [0.677, 0.777] | 0.76 | 0.72 | 0.71 | 0.747 | 50 | 8,098.13 | 0 | 3.52 |
| haiku-4-5 | pal | **0.717** [0.663, 0.765] | 0.63 | 0.70 | 0.82 | 0.723 | 46 | 14,486.0 | 0 | 1.07 |
| haiku-4-5 | llm_cot | **0.700** [0.646, 0.749] | 0.74 | 0.67 | 0.69 | 0.702 | 49 | 10,938.34 | 0 | 0.75 |
| haiku-5-5 | llm_direct | **0.653** [0.598, 0.705] | 0.62 | 0.65 | 0.69 | 0.661 | 40 | 6,788.65 | 341,672 | 0.11 |
| haiku-5-5 | pal | **0.613** [0.557, 0.667] | 0.63 | 0.55 | 0.66 | 0.626 | 52 | 9,298.32 | 435,054 | 0.23 |
| haiku-5-5 | llm_cot | **0.577** [0.520, 0.631] | 0.50 | 0.58 | 0.65 | 0.592 | 51 | 9,276.07 | 466,085 | 0.21 |
| haiku-4-5 | llm_structured | **0.170** [0.132, 0.217] | 0.30 | 0.12 | 0.09 | 0.163 | 180 | 42,857.54 | 0 | 0.82 |
| haiku-4-5 | llm_direct | **0.080** [0.054, 0.116] | 0.13 | 0.06 | 0.05 | 0.083 | 195 | 58,851.68 | 0 | 0.18 |

**pass^3, hard stratum (100 claims)**

| Model | Method | pass^3 [95% CI] | Excl. flagged | Run-to-run disagreements |
|---|---|---|---|---|
| opus-5-5 | pal | 0.99 [0.95, 1.00] | 1.000 | 0 |
| opus-5-5 | llm_cot | 0.98 [0.93, 0.99] | 0.990 | 0 |
| opus-5-5 | llm_structured | 0.97 [0.92, 0.99] | 0.980 | 3 |
| sonnet-5-5 | llm_cot | 0.97 [0.92, 0.99] | 0.990 | 2 |
| sonnet-5-5 | llm_structured | 0.97 [0.92, 0.99] | 0.980 | 2 |
| opus-5-5 | llm_direct | 0.95 [0.89, 0.98] | 0.959 | 3 |
| sonnet-5-5 | llm_direct | 0.92 [0.85, 0.96] | 0.939 | 7 |
| sonnet-5-5 | pal | 0.91 [0.84, 0.95] | 0.929 | 7 |
| haiku-4-5 | pal | 0.65 [0.55, 0.74] | 0.653 | 26 |
| haiku-4-5 | llm_cot | 0.64 [0.54, 0.73] | 0.653 | 16 |
| haiku-4-5 | llm_structured | 0.06 [0.03, 0.12] | 0.061 | 4 |
| haiku-4-5 | llm_direct | 0.05 [0.02, 0.11] | 0.051 | 0 |

**Hard stress set (100 claims, at least 4 interacting rules)**

| Model | Method | Exact [95% CI] | Excl. flagged | Catastrophic |
|---|---|---|---|---|
| sonnet-5-5 | llm_cot | 0.99 [0.95, 1.00] | 1.000 | 1 |
| sonnet-5-5 | llm_structured | 0.99 [0.95, 1.00] | 0.990 | 1 |
| sonnet-5-5 | pal | 0.98 [0.93, 0.99] | 0.990 | 2 |
| sonnet-5-5 | llm_direct | 0.96 [0.90, 0.98] | 0.979 | 3 |
| opus-5-5 | llm_direct | 0.94 [0.88, 0.97] | 0.948 | 2 |
| opus-5-5 | llm_structured | 0.94 [0.88, 0.97] | 0.948 | 1 |
| opus-5-5 | llm_cot | 0.93 [0.86, 0.97] | 0.948 | 2 |
| opus-5-5 | pal | 0.93 [0.86, 0.97] | 0.948 | 2 |
| haiku-4-5 | llm_cot | 0.72 [0.63, 0.80] | 0.729 | 14 |
| haiku-4-5 | pal | 0.72 [0.63, 0.80] | 0.729 | 22 |
| haiku-4-5 | llm_structured | 0.05 [0.02, 0.11] | 0.052 | 79 |
| haiku-4-5 | llm_direct | 0.03 [0.01, 0.08] | 0.031 | 89 |

**M2 / M3: direct method by effort (test, 300 claims)**

| Model | Effort | Exact [95% CI] | Hard | Thinking tokens | Cost $ |
|---|---|---|---|---|---|
| fable-5-2 | default | 0.987 [0.966, 0.995] | 0.99 | 110,503 | 4.07 |
| haiku-4-5 | default | 0.080 [0.054, 0.116] | 0.05 | 0 | 0.18 |
| haiku-5-5 | default | 0.653 [0.598, 0.705] | 0.69 | 341,672 | 0.11 |
| haiku-5-5 | low | 0.597 [0.540, 0.651] | 0.68 | 285,505 | 0.09 |
| opus-5-5 | default | 0.953 [0.923, 0.972] | 0.97 | 90,389 | 1.89 |
| opus-5-5 | high | 0.967 [0.940, 0.982] | 0.97 | 100,404 | 1.98 |
| opus-5-5 | low | 0.970 [0.944, 0.984] | 0.97 | 65,777 | 1.62 |
| sonnet-4-6 | default | 0.787 [0.737, 0.829] | 0.84 | 0 | 1.72 |
| sonnet-5-5 | default | 0.973 [0.948, 0.986] | 0.99 | 171,382 | 1.32 |
| sonnet-5-5 | low | 0.783 [0.733, 0.826] | 0.81 | 0 | 1.23 |
| sonnet-5-5 | medium | 0.733 [0.681, 0.780] | 0.83 | 0 | 1.25 |

McNemar (test, run 0, per method, every model pair): 50 comparisons, 43 significant after Benjamini-Hochberg. Those involving Opus 5.5 on direct and PAL:

| Method | A | B | A minus B | p (BH) |
|---|---|---|---|---|
| llm_direct | fable-5-2 | opus-5-5 | +0.033 | 0.007557 |
| llm_direct | haiku-4-5 | opus-5-5 | -0.873 | 0 |
| llm_direct | haiku-5-5 | opus-5-5 | -0.300 | 0 |
| llm_direct | opus-5-5 | sonnet-4-6 | +0.167 | 0 |
| llm_direct | opus-5-5 | sonnet-5-5 | -0.020 | 0.2335 |
| pal | fable-5-2 | opus-5-5 | +0.007 | 0.651 |
| pal | haiku-4-5 | opus-5-5 | -0.267 | 0 |
| pal | haiku-5-5 | opus-5-5 | -0.370 | 0 |
| pal | opus-5-5 | sonnet-4-6 | +0.253 | 0 |
| pal | opus-5-5 | sonnet-5-5 | +0.060 | 0.000365 |

## With and without the ambulance-rule-ambiguous cases (owner decision, 27 Nov 2026)

The engine now applies IRDAI List I item 67 (road ambulance is payable only as the policy's own
capped benefit; lead prompt L8(b), `reports/A0b_engine_rules.md`). The B3 generator adds an
"Ambulance charges" line to about a fifth of bills under a policy that states no ambulance benefit,
so today's engine would pay **36 of the 300 test claims and 12 of the 100 stress claims** differently
from their frozen keys. The keys stay frozen; those 48 claims are flagged as an "ambulance-rule
ambiguity" (`results/engine_rule_impact.json`, `ambulance_rule_ambiguous`) and every score is given
with and without them, and without them together with the 11 + 4 answer-key-audit flags (57 claims;
6 are in both lists). Offline re-scoring of the stored outputs; no call was made. No model's wrong
answer on the 36 test claims equals today's engine answer (models are told which lines are
non-payable), so the higher scores without them mean those claims were harder, not that a model
applied item 67. `python scripts/analyse_b3.py`.

**Test set, all strata (run 0, default effort).**

| Model | Method | All 300 [95% CI] | Excl. audit flags | Excl. ambulance (n 264) [95% CI] | Excl. both (n 259) |
|---|---|---|---|---|---|
| fable-5-2 | pal | 0.990 [0.971, 0.997] | 1.000 | 0.996 [0.979, 0.999] | 1.000 |
| fable-5-2 | llm_direct | 0.987 [0.966, 0.995] | 1.000 | 0.996 [0.979, 0.999] | 1.000 |
| opus-5-5 | pal | 0.983 [0.962, 0.993] | 0.990 | 0.996 [0.979, 0.999] | 1.000 |
| sonnet-5-5 | llm_structured | 0.980 [0.957, 0.991] | 0.990 | 0.981 [0.956, 0.992] | 0.988 |
| sonnet-5-5 | llm_direct | 0.973 [0.948, 0.986] | 0.986 | 0.977 [0.951, 0.990] | 0.985 |
| opus-5-5 | llm_cot | 0.970 [0.944, 0.984] | 0.983 | 0.992 [0.973, 0.998] | 1.000 |
| sonnet-5-5 | llm_cot | 0.967 [0.940, 0.982] | 0.986 | 0.977 [0.951, 0.990] | 0.985 |
| opus-5-5 | llm_structured | 0.963 [0.935, 0.979] | 0.976 | 0.992 [0.973, 0.998] | 0.996 |
| opus-5-5 | llm_direct | 0.953 [0.923, 0.972] | 0.965 | 0.974 [0.946, 0.987] | 0.981 |
| sonnet-5-5 | pal | 0.923 [0.888, 0.948] | 0.941 | 0.928 [0.890, 0.953] | 0.938 |
| sonnet-4-6 | llm_structured | 0.847 [0.801, 0.883] | 0.862 | 0.867 [0.821, 0.903] | 0.873 |
| sonnet-4-6 | llm_direct | 0.787 [0.737, 0.829] | 0.806 | 0.818 [0.767, 0.860] | 0.830 |
| haiku-5-5 | llm_structured | 0.767 [0.716, 0.811] | 0.765 | 0.773 [0.719, 0.819] | 0.772 |
| sonnet-4-6 | llm_cot | 0.763 [0.712, 0.808] | 0.775 | 0.780 [0.727, 0.826] | 0.788 |
| sonnet-4-6 | pal | 0.730 [0.677, 0.777] | 0.747 | 0.765 [0.710, 0.812] | 0.776 |
| haiku-4-5 | pal | 0.717 [0.663, 0.765] | 0.723 | 0.731 [0.674, 0.781] | 0.738 |
| haiku-4-5 | llm_cot | 0.700 [0.646, 0.749] | 0.702 | 0.705 [0.647, 0.756] | 0.710 |
| haiku-5-5 | llm_direct | 0.653 [0.598, 0.705] | 0.661 | 0.663 [0.604, 0.717] | 0.672 |
| haiku-5-5 | pal | 0.613 [0.557, 0.667] | 0.626 | 0.629 [0.569, 0.685] | 0.637 |
| haiku-5-5 | llm_cot | 0.577 [0.520, 0.631] | 0.592 | 0.606 [0.546, 0.663] | 0.614 |
| haiku-4-5 | llm_structured | 0.170 [0.132, 0.217] | 0.163 | 0.151 [0.113, 0.200] | 0.143 |
| haiku-4-5 | llm_direct | 0.080 [0.054, 0.116] | 0.083 | 0.091 [0.062, 0.132] | 0.093 |

**pass^3 on the hard stratum (runs 0-2).**

| Model | Method | All (n 100) | Excl. audit flags | Excl. ambulance | Excl. both |
|---|---|---|---|---|---|
| opus-5-5 | pal | 0.99 | 1.000 | 0.989 (n 91) | 1.000 (n 90) |
| opus-5-5 | llm_cot | 0.98 | 0.990 | 0.989 (n 91) | 1.000 (n 90) |
| opus-5-5 | llm_structured | 0.97 | 0.980 | 0.989 (n 91) | 1.000 (n 90) |
| sonnet-5-5 | llm_cot | 0.97 | 0.990 | 0.978 (n 91) | 0.989 (n 90) |
| sonnet-5-5 | llm_structured | 0.97 | 0.980 | 0.967 (n 91) | 0.978 (n 90) |
| opus-5-5 | llm_direct | 0.95 | 0.959 | 0.967 (n 91) | 0.978 (n 90) |
| sonnet-5-5 | llm_direct | 0.92 | 0.939 | 0.934 (n 91) | 0.944 (n 90) |
| sonnet-5-5 | pal | 0.91 | 0.929 | 0.934 (n 91) | 0.944 (n 90) |
| haiku-4-5 | pal | 0.65 | 0.653 | 0.670 (n 91) | 0.667 (n 90) |
| haiku-4-5 | llm_cot | 0.64 | 0.653 | 0.670 (n 91) | 0.678 (n 90) |
| haiku-4-5 | llm_structured | 0.06 | 0.061 | 0.066 (n 91) | 0.067 (n 90) |
| haiku-4-5 | llm_direct | 0.05 | 0.051 | 0.055 (n 91) | 0.056 (n 90) |

**Stress set (100 claims).**

| Model | Method | All (n 100) | Excl. audit flags | Excl. ambulance (n 88) | Excl. both (n 84) |
|---|---|---|---|---|---|
| sonnet-5-5 | llm_cot | 0.99 | 1.000 | 0.989 | 1.000 |
| sonnet-5-5 | llm_structured | 0.99 | 0.990 | 0.989 | 0.988 |
| sonnet-5-5 | pal | 0.98 | 0.990 | 0.977 | 0.988 |
| sonnet-5-5 | llm_direct | 0.96 | 0.979 | 0.955 | 0.976 |
| opus-5-5 | llm_direct | 0.94 | 0.948 | 0.977 | 0.988 |
| opus-5-5 | llm_structured | 0.94 | 0.948 | 0.989 | 1.000 |
| opus-5-5 | llm_cot | 0.93 | 0.948 | 0.977 | 1.000 |
| opus-5-5 | pal | 0.93 | 0.948 | 0.977 | 1.000 |
| haiku-4-5 | llm_cot | 0.72 | 0.729 | 0.739 | 0.750 |
| haiku-4-5 | pal | 0.72 | 0.729 | 0.727 | 0.738 |
| haiku-4-5 | llm_structured | 0.05 | 0.052 | 0.057 | 0.059 |
| haiku-4-5 | llm_direct | 0.03 | 0.031 | 0.034 | 0.036 |

**Direct method by effort (test set).**

| Model | Effort | All 300 | Excl. ambulance (n 264) | Excl. both (n 259) |
|---|---|---|---|---|
| fable-5-2 | default | 0.987 | 0.996 | 1.000 |
| haiku-4-5 | default | 0.080 | 0.091 | 0.093 |
| haiku-5-5 | default | 0.653 | 0.663 | 0.672 |
| haiku-5-5 | low | 0.597 | 0.617 | 0.622 |
| opus-5-5 | default | 0.953 | 0.974 | 0.981 |
| opus-5-5 | high | 0.967 | 0.985 | 0.988 |
| opus-5-5 | low | 0.970 | 0.989 | 0.992 |
| sonnet-4-6 | default | 0.787 | 0.818 | 0.830 |
| sonnet-5-5 | default | 0.973 | 0.977 | 0.985 |
| sonnet-5-5 | low | 0.783 | 0.818 | 0.819 |
| sonnet-5-5 | medium | 0.733 | 0.761 | 0.764 |

What changes in the plain answers: Opus 5.5 gains most (structured 0.963 → 0.992, direct
0.953 → 0.974, PAL 0.983 → 0.996 on test; 0.93-0.94 → 0.977-0.989 on stress), so part of its
gap to Fable 5.2 sits on these claims; Sonnet 5.5 barely moves. No ranking of models changes
enough to alter answers 1 to 5, and the McNemar tests above are on all 300 claims.

## What was run, and what was not (owner's option 2, ~$99)

| Run | Status | Ledger |
|---|---|---|
| main (Haiku 4.5, Sonnet 5.5, Opus 5.5 × 4 methods) | done | B3_ladder |
| hard_repeats (runs 1–2 on the hard stratum) | done | B3_ladder |
| stress (same 3 models, 4 methods) | done | B3_ladder |
| Haiku 5.5 (4 methods) | done | B3_ladder |
| M2 low effort (Haiku 5.5, Sonnet 5.5, Opus 5.5; direct) | done | B3_ladder |
| M3 high (Opus 5.5), medium (Sonnet 5.5); direct | done | B3_ladder |
| Sonnet 4.6 (4 methods) | done | reserve_nov |
| Fable 5.2 (direct, PAL) | done | reserve_nov |
| **Opus 4.5 (direct, PAL)** | **refused by the ledger** (reserve $26.99 spent; reservation $8.10) | — |
| **Fable 5.2 low effort (M2)** | **refused** (reservation $4.92) | — |

**Spend:**
* `B3_ladder` $65.25 settled (+$1.21 held for B2's Haiku 5.5 batch) of $70;
* `reserve_nov` $26.99 of $30.

Sonnet 4.6 and Fable 5.2 cost about $27 against the $21 estimated. Two runs are not done; finishing them needs about $13 more, which is the owner's call.

## Threats to validity

* **Synthetic claims:** one bill layout family, no handwriting, the generator's own price bands. This is a stress distribution chosen to make rules interact, not a sample of Indian claims.
* **Answer-key defects** were found post hoc (11/300 test, 4/100 stress). Numbers are reported both ways.
* **Single runs**, except the hard-stratum repeats. Temperature is pinned only for the 4-generation models (Haiku 4.5, Sonnet 4.6); the 5-generation models run at their default sampling (the API refuses temperature on them).
* **The bill marks non-payable lines.** These results measure applying the rules, not finding non-payables on a raw bill (that is B7 / A4).
