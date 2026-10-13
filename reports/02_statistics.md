# 02 — Statistics on existing predictions

No API spend; everything recomputed from stored predictions. 24 September 2026.
Produced by `scripts/analyse_phase2.py` on `src/bima/eval/stats.py` (34 tests).
Machine-readable: `results/paper_tables.json`.

**Headline: B4's central claim does not survive. Nothing in B4 is significant
after correction, and the effect the paper reported (+12 points from the
deterministic gate) is half the minimum this experiment could detect.** A1's
between-model comparisons are in the same position. B2, A3 and B1 survive, with
B2's intervals five times wider than previously reported once clustering is
accounted for.

Conventions: 10,000 bootstrap resamples; Wilson for proportions; clusters
resampled, never rows; every comparison paired; Benjamini-Hochberg within each
experiment; α = 0.05, power 0.80.

---

## 1. Minimum detectable effects — read this before any null result

| Experiment | n (units) | Effective n | Discordant rate | **MDE** | MDE at the Phase 5 target |
|---|---|---|---|---|---|
| **A1** | 12 claims | 12 | 0.50 | **0.700** | 0.217 at 150 claims |
| **B4** | 26 claims | 26 | 0.15 | **0.230** | 0.121 at 100 claims |
| **B2** | 2,308 awards | **≈111** | 0.09 | 0.030 (naive) | — |
| **A3** | 353 examples | ≈322 | 0.12 | **0.071** | — |
| **B1** | 200 queries | ≈200 rows, **4 documents** | — | — | — |

**A1 at n = 12 can only detect a 70-percentage-point difference.** Every
comparison between two LLM arms in A1 is therefore uninformative: the gap
between the best arm (pal@anthropic, 92%) and the third (llm_cot@anthropic,
75%) is 17 points, a quarter of what the experiment could resolve. One claim is
8.3 points.

**B4 at n = 26 can only detect 23 points.** The gate's +11.5 points is below
that.

---

## 2. A1 — deduction computation, n = 12 claims

Exact rate per arm, with two intervals: a cluster bootstrap over claims using
all 36 observations, and Wilson over the 12 claims treated as the unit.

| Arm | Exact | Clustered 95% CI | Wilson over claims |
|---|---|---|---|
| **deterministic** | 1.000 | [1.000, 1.000] | **[0.758, 1.000]** |
| pal @ anthropic | 0.917 | [0.750, 1.000] | [0.646, 0.985] |
| llm_cot @ google | 0.806 | [0.611, 0.972] | [0.552, 0.953] |
| llm_cot @ anthropic | 0.750 | [0.500, 1.000] | [0.468, 0.911] |
| pal @ google | 0.389 | [0.194, 0.611] | [0.193, 0.680] |
| pal @ openai | 0.083 | [0.000, 0.167] | [0.015, 0.354] |
| llm_direct @ google | 0.083 | [0.000, 0.250] | [0.015, 0.354] |
| llm_structured @ google | 0.056 | [0.000, 0.167] | [0.015, 0.354] |
| llm_cot @ openai | 0.028 | [0.000, 0.083] | [0.000, 0.242] |
| llm_direct @ anthropic | 0.000 | [0.000, 0.000] | [0.000, 0.242] |
| llm_structured @ anthropic | 0.000 | [0.000, 0.000] | [0.000, 0.242] |
| llm_direct @ openai | 0.000 | [0.000, 0.000] | [0.000, 0.242] |
| llm_structured @ openai | 0.000 | [0.000, 0.000] | [0.000, 0.242] |

Note the control: **twelve out of twelve exact establishes only that the true
rate exceeds 75.8%.** The engine is correct by construction, so this is not a
doubt about the engine — it is a demonstration of what twelve items can carry.

**10 of 15 comparisons survive Benjamini-Hochberg (family size 15)** — and all
ten are an LLM arm against the deterministic control, where the gap is 92 to
100 points. Every one of the five comparisons *between* LLM arms fails, as it
must at an MDE of 0.70.

**Survives:** LLM arithmetic is worse than the engine. That was never in doubt
and is now bounded: llm_direct@anthropic is 100 points worse, [−1.000, −1.000].

**Withdrawn:** every A1 claim that one prompting method or one provider beats
another. "PAL wins", "chain-of-thought at Google is the efficient frontier",
"structured output actively hurts" — none is supported at n = 12. The
structured-output result is the most suggestive (0% and 6% against 75% and 81%
for the same models) and the most worth re-testing at scale in Phase 5.

---

## 3. B2 — outcome prediction, n = 2,308 in 20 documents

**The design effect is 21 to 30.** The effective sample size is 77 to 111, not
2,308. Clustering by source document is not a technicality here; it is most of
the uncertainty.

| Arm | Accuracy | Clustered 95% CI | Naive CI | Design effect | Effective n |
|---|---|---|---|---|---|
| lightgbm (metadata + tfidf) | 0.847 | **[0.757, 0.911]** | [0.832, 0.862] | 20.8 | 111 |
| lightgbm (metadata) | 0.834 | [0.739, 0.899] | [0.818, 0.849] | 21.8 | 106 |
| logreg (metadata) | 0.789 | [0.675, 0.866] | [0.772, 0.805] | 24.3 | 95 |
| majority | 0.466 | [0.313, 0.588] | [0.446, 0.487] | 30.0 | 77 |

The clustered interval on the best arm is **5.2 times wider** than the naive
one. Any paper table quoting ±0.015 on B2 accuracy is quoting the wrong number.

**5 of 6 comparisons survive BH (family size 6):**

| Comparison | Difference | 95% CI | p raw → adj |
|---|---|---|---|
| lightgbm+tfidf − majority | +0.381 | [+0.246, +0.542] | 0.0000 → 0.0000 |
| lightgbm − majority | +0.368 | [+0.236, +0.524] | 0.0000 → 0.0000 |
| logreg − majority | +0.323 | [+0.195, +0.467] | 0.0000 → 0.0000 |
| lightgbm+tfidf − logreg | +0.058 | [+0.024, +0.110] | 0.0000 → 0.0000 |
| lightgbm − logreg | +0.045 | [+0.016, +0.085] | 0.0000 → 0.0000 |
| **lightgbm+tfidf − lightgbm** | +0.013 | **[−0.012, +0.046]** | 0.0971 → 0.0971 |

**Withdrawn: adding TF-IDF text features beats metadata alone.** +0.013 with an
interval spanning zero. The paper should report the two lightgbm arms as
indistinguishable.

### Calibration, equal-mass bins

| Bins | Raw ECE | 95% CI | After isotonic | 95% CI |
|---|---|---|---|---|
| 5 | 0.1227 | [0.075, 0.194] | 0.0655 | [0.025, 0.132] |
| 10 | 0.1227 | [0.075, 0.194] | 0.0719 | [0.034, 0.136] |
| 15 | 0.1227 | [0.075, 0.194] | 0.0766 | [0.039, 0.141] |
| 20 | 0.1227 | [0.075, 0.194] | 0.0774 | [0.043, 0.142] |
| 30 | 0.1227 | [0.075, 0.194] | 0.0840 | [0.048, 0.149] |

**The raw ECE is identical at every bin count, and that is a finding rather
than a bug.** ECE is a mass-weighted mean of |confidence − accuracy|. This
model is overconfident in *every* equal-mass bin, so the absolute value never
bites, the weighted sum telescopes, and ECE equals mean(confidence) − accuracy
exactly — 0.9701 − 0.8475 = 0.1227 — independent of binning. All four arms are
in that regime.

I checked this rather than assuming it: a control with piecewise-constant
miscalibration is *also* flat, and only miscalibration that oscillates *within*
a coarse bin makes ECE bin-dependent. Both properties are now pinned by tests.

**So the sweep the brief asked for is uninformative here, and the reason is the
result:** this is uniform one-directional overconfidence, not a binning
artefact. After isotonic the sign does flip in some bins, and ECE then rises
with resolution (0.066 → 0.084) — the calibrator fixes the average and leaves
local structure behind.

The reliability table is unchanged in substance: the 0.8–0.9 confidence bin
holds 82 predictions at mean confidence 0.849 and **50.0% accuracy**.

---

## 4. A3 — entailment, n = 353 in 99 awards

Design effect ≈ 1.1, effective n 298–330. Clustering matters far less here than
in B2, because examples from one award carry genuinely different hypotheses.

| Arm | macro-F1 | Clustered 95% CI | Kind | Effective n |
|---|---|---|---|---|
| ModernBERT-large | 0.839 | [0.764, 0.878] | fine-tuned | 324 |
| InLegalBERT + CNLI | 0.828 | [0.755, 0.884] | fine-tuned | 318 |
| InLegalBERT | 0.794 | [0.744, 0.870] | fine-tuned | 322 |
| bert-base-uncased | 0.774 | [0.681, 0.812] | fine-tuned | 316 |
| legal-bert-base | 0.774 | [0.701, 0.833] | fine-tuned | 298 |
| 3-shot @ anthropic | 0.683 | [0.609, 0.754] | prompted | 330 |
| zero-shot @ anthropic | 0.670 | [0.602, 0.737] | prompted | 353 |
| zero-shot @ google | 0.608 | [0.545, 0.673] | prompted | 353 |
| 3-shot @ google | 0.557 | [0.496, 0.617] | prompted | 353 |

**25 of 36 comparisons survive BH (family size 36).** MDE 0.071.

**Holds — fine-tuning beats prompting, decisively:**

| Comparison | Difference | 95% CI | p adj |
|---|---|---|---|
| ModernBERT-large − 3-shot@google | +0.180 | [+0.129, +0.230] | 0.0000 |
| InLegalBERT+CNLI − 3-shot@google | +0.176 | [+0.125, +0.227] | 0.0000 |
| ModernBERT-large − zero-shot@anthropic | +0.129 | [+0.081, +0.176] | 0.0000 |
| ModernBERT-large − 3-shot@anthropic | +0.110 | [+0.064, +0.156] | 0.0000 |
| legal-bert-base − 3-shot@google | +0.145 | [+0.087, +0.203] | 0.0000 |

Even the *weakest* fine-tuned encoder beats the *best* prompted arm with an
interval clear of zero.

**Does not hold — every comparison within the encoder ladder:**

| Comparison | Difference | 95% CI | p adj |
|---|---|---|---|
| InLegalBERT − bert-base | +0.014 | [−0.008, +0.037] | 0.7563 |
| InLegalBERT − legal-bert-base | +0.009 | [−0.010, +0.030] | 0.8501 |
| legal-bert-base − bert-base | +0.005 | [−0.015, +0.024] | 0.7175 |
| 3-shot@anthropic − zero-shot@anthropic | +0.020 | [−0.020, +0.058] | 0.3804 |
| zero-shot@google − 3-shot@google | +0.023 | [−0.009, +0.056] | 0.2508 |

**Withdrawn: that few-shot prompting helps or hurts.** Both the +0.020 at
Anthropic and the −0.051 at Google fail; the Google direction is suggestive but
its interval crosses zero.

### Significance across all three seeds, not seed 0

| Pair | seed 0 | seed 1 | seed 2 | Significant in |
|---|---|---|---|---|
| InLegalBERT+CNLI vs ModernBERT-large | 1.0000 (21/20) | 0.4292 (17/23) | 0.8445 (13/13) | **0 of 3** |
| InLegalBERT vs ModernBERT-large | 1.0000 (22/23) | 0.0660 (18/32) | 0.0668 (12/24) | **0 of 3** |
| InLegalBERT vs legal-bert-base | 0.3768 | 0.8501 | 0.8551 | 0 of 3 |
| bert-base vs legal-bert-base | 0.1003 | 0.6069 | 1.0000 | 0 of 3 |
| InLegalBERT vs bert-base | 0.0062 | 0.8774 | 1.0000 | 1 of 3 |
| InLegalBERT vs InLegalBERT+CNLI | 0.8145 | 0.1859 | 0.0310 | 1 of 3 |
| InLegalBERT+CNLI vs legal-bert-base | 0.2299 | 0.1003 | 0.0216 | 1 of 3 |
| InLegalBERT+CNLI vs bert-base | 0.0013 | 0.3912 | 0.0259 | 2 of 3 |
| ModernBERT-large vs bert-base | 0.0104 | 0.1124 | 0.0311 | 2 of 3 |
| ModernBERT-large vs legal-bert-base | 0.2482 | 0.0237 | 0.0398 | 2 of 3 |

**Strengthened:** the previous report's claim that a 396M model buys nothing
over the 109M transfer chain was based on seed 0 alone (p = 1.0000). It now
holds on all three seeds and on the aggregate — **0 of 3 significant**, and the
discordant counts run in opposite directions across seeds (21/20, 17/23,
13/13). That is as clean a null as this data can produce.

**Note the seed instability:** `InLegalBERT vs bert-base` is p = 0.0062 at seed
0 and p = 1.0000 at seed 2. Reporting any single seed would have been reporting
the seed.

### Compute and cost budget

| Arm | Train ex | HP trials | Seeds | Epochs | Train s | ms/example | $ |
|---|---|---|---|---|---|---|---|
| ModernBERT-large | 2,812 | 0 | 3 | 3 | 1,441 | 17.8 | 0 |
| InLegalBERT | 2,812 | 0 | 3 | 3 | 386 | 4.4 | 0 |
| InLegalBERT + CNLI | 2,812 | 0 | 3 | 3 | 386 | 4.5 | 0 |
| bert-base-uncased | 2,812 | 0 | 3 | 3 | 385 | 4.5 | 0 |
| legal-bert-base | 2,812 | 0 | 3 | 3 | 386 | 4.4 | 0 |
| 3-shot @ anthropic | 3 | 0 | 1 | — | 0 | 1,111 | **0.9525** |
| zero-shot @ anthropic | 0 | 0 | 1 | — | 0 | 1,055 | 0.2552 |
| 3-shot @ google | 3 | 0 | 1 | — | 0 | 833 | 0.0564 |
| zero-shot @ google | 0 | 0 | 1 | — | 0 | 817 | 0.0241 |

Token counts are not recoverable: the A3 prompted runs stored cost and latency
but not prompt/completion tokens. Fixed in the client for future runs; recorded
as missing rather than back-estimated from price.

**Zero hyperparameter trials for every arm**, confirmed in §1.4 of the audits.
The ladder is a fair comparison at one arbitrary operating point.

---

## 5. B4 — the verification ladder, n = 26 claims

**Nothing survives correction. 0 of 10 comparisons (family size 10).**

| Rung | Δ exact | 95% CI | p raw → adj | Miss rate | 95% CI |
|---|---|---|---|---|---|
| anthropic / deterministic gate | **+0.115** | **[+0.000, +0.269]** | 0.2500 → 0.6250 | 77% | [50%, 92%] |
| google / deterministic gate | **+0.115** | **[+0.000, +0.269]** | 0.2500 → 0.6250 | 67% | [35%, 88%] |
| anthropic / chain-of-verification | +0.038 | [−0.115, +0.192] | 1.0000 → 1.0000 | 15% | [4%, 42%] |
| google / chain-of-verification | +0.038 | [−0.115, +0.192] | 1.0000 → 1.0000 | 0% | [0%, 30%] |
| anthropic / judge @ claude-haiku | 0.000 | [0.000, 0.000] | 1.0000 → 1.0000 | 100% | [77%, 100%] |
| google / judge @ claude-haiku | 0.000 | [0.000, 0.000] | 1.0000 → 1.0000 | 100% | [70%, 100%] |
| google / self-consistency | −0.038 | [−0.192, +0.115] | 1.0000 → 1.0000 | 56% | [27%, 81%] |
| anthropic / self-consistency | −0.077 | [−0.192, +0.000] | 0.5000 → 1.0000 | 46% | [23%, 71%] |
| google / judge @ gemini | **−0.231** | [−0.385, −0.077] | 0.0312 → 0.1562 | 78% | [45%, 94%] |
| anthropic / judge @ gemini | **−0.269** | [−0.462, −0.115] | 0.0156 → 0.1562 | 77% | [50%, 92%] |

**Withdrawn: "the deterministic gate is the only rung that improves accuracy,
+12 points."** The point estimate is +11.5 points and the interval's lower
bound is exactly zero. Adjusted p = 0.625. The MDE is 23 points. This
experiment could not have established the effect it reported.

**Withdrawn: "detection and improvement are nearly opposed."** That was a
pattern across point estimates, none of which is individually significant.

**Weakened but the strongest thing left: the Gemini judge is harmful.** Both
arms are negative with intervals clear of zero (−0.231 [−0.385, −0.077] and
−0.269 [−0.462, −0.115]) and raw p of 0.031 and 0.016 — but both fail BH at a
family of 10. This is the one B4 finding worth re-testing at n = 100, where the
MDE falls to 12 points.

**Survives as descriptive, not inferential: the Claude-Haiku judge is a rubber
stamp.** It flagged nothing, changed nothing, and its miss rate is 100% with a
Wilson interval of [77%, 100%] on anthropic drafts and [70%, 100%] on google's.
A 100% miss rate on 13 and 9 wrong drafts is a strong observation; it needs no
comparison to be reportable, and the interval is the honest statement of it.

---

## 6. B1 — precedent retrieval, 200 queries from 4 documents

| Comparison | Difference | 95% CI | p adj |
|---|---|---|---|
| BGE-M3 − random | +0.171 | [+0.136, +0.206] | 0.0000 |
| BM25 + BGE-M3 (RRF) − random | +0.148 | [+0.113, +0.183] | 0.0000 |
| BM25 − random | +0.062 | [+0.031, +0.094] | 0.0007 |
| **BGE-M3 − RRF hybrid** | +0.023 | **[−0.003, +0.050]** | 0.1259 |

**3 of 4 survive BH (family size 4).** Dense retrieval beats both the random
baseline and BM25.

**Withdrawn: "the hybrid is worse than dense alone."** +0.023 with an interval
that includes zero. The honest statement is that RRF does not *help*, not that
it hurts.

**Unresolvable caveat:** the 200 queries come from **4 held-out source
documents**. A document-clustered interval cannot be formed from four clusters
— the bootstrap would resample four things — so the intervals above treat
queries as independent, which they are not. They are therefore *lower bounds on
the true width*. The only fix is more source documents, which is a data
problem, not an analysis one. This is flagged in `paper_tables.json` and should
be a stated limitation.

---

## 7. What changed

**Withdrawn (8):**

1. A1: PAL beats chain-of-thought.
2. A1: chain-of-thought at Google is the efficient frontier.
3. A1: structured output actively hurts (suggestive; re-test in Phase 5).
4. B2: TF-IDF features beat metadata alone.
5. B4: the deterministic gate improves accuracy by 12 points.
6. B4: detection and improvement are opposed.
7. B1: the RRF hybrid is worse than dense alone.
8. A3: few-shot prompting helps (Anthropic) or hurts (Google).

**Holds, now with intervals (5):**

1. A1: every LLM arm is worse than the deterministic engine, by 92–100 points.
2. B2: all three models beat the majority baseline by 32–38 points.
3. B2: both lightgbm arms beat logreg by 4.5–5.8 points.
4. A3: fine-tuning beats prompting; the weakest encoder beats the best prompted
   arm by +0.145 [+0.087, +0.203].
5. B1: dense retrieval beats BM25 and random.

**Strengthened (2):**

1. A3: a 396M model buys nothing over the 109M transfer chain — now 0 of 3
   seeds, not one seed's p = 1.0000.
2. B2: the calibration failure. The 0.8–0.9 bin at 50.0% accuracy survives
   re-running on a larger corpus, and the raw ECE is now explained exactly as
   uniform overconfidence.

**New (2):**

1. B2's design effect is 21–30; the effective sample is ~111, not 2,308.
2. B4 and A1 are underpowered by roughly 4× and 6× for the effects they report.
   Phase 5's targets (150 A1 claims, 100 B4 claims) bring the MDEs to 0.217 and
   0.121 respectively — enough for the structured-output and harmful-judge
   effects, not enough for fine distinctions between prompting methods.
