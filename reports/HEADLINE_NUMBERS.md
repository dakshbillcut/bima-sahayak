# Headline numbers

Every number the paper should quote, one per row. The paper is rewritten from this
file, so it is kept complete and current (task R1). Status: **current** (use
it), **superseded** (replaced by a larger or corrected run; quote only as a
lesson), **withdrawn** (must not be claimed).

- **n** is the number of independent units, not calls or observations.
- **Interval** is 95%. Wilson for proportions; cluster bootstrap (10,000
  resamples) where units are clustered; paired bootstrap over units for
  differences. `—` means none applies (a count, or a deterministic quantity).
- "computed here" means a Wilson interval (z = 1.96) computed on 13 October from
  the counts in the row, because the source file has the count but no interval.
- **Reproduce** commands run from the repository root with `src` on
  `PYTHONPATH`. Arguments are copied from the provenance stamp in the result
  file, not reconstructed. API-calling commands cost money and use the budget
  ledger; the cost is given.

Last updated: 13 October 2026 (draft from the 9 October handoff).

> **Known gap:** `results/paper_tables.json` has empty `phase2_underpowered` and
> `phase2_current` sections. Re-running `scripts/merge_paper_tables.py` wipes
> them (see `docs/EXPLAINED.md` §8, "found during drafting"). The B2, A3 and B1
> rows below whose source is `reports/02` therefore have **no machine-readable
> file behind them** until `scripts/analyse_phase2.py` regenerates them. That
> script reads stored predictions and makes no API calls. This is being fixed
> as bug 21.

## Engine and gate (no API, synthetic claims)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| E1 | Deterministic engine exact rate on A1 claims: **100.0%** | 150 claims | [97.5%, 100.0%] | current | `results/paper_tables.json` → `A1_scaled.arms.deterministic` | `python scripts/run_a1_scaled.py` (engine arm is free; LLM arms cost $5.83) |
| E2 | Room-upgrade example: bill ₹2,61,000 → payable **₹1,48,275**; proportionate deduction **₹71,750** | 1 scenario | — | current | `prototype/scenarios.json` (room_upgrade) | `python prototype/app.py`, or `app.run()` on scenario 0 |
| E3 | Gate interval on the room-upgrade example: **[₹1,48,274.50, ₹2,12,850.50]**, width **24.7%** of bill | 1 scenario | — | current | prototype gate output | as E2 |
| G1 | Under-payment caught, old gate → new gate: **0 / 704 → 704 / 704** | 176 payable claims × 4 magnitudes | new: [99.5%, 100%] Wilson on 704 (computed here, not in file) | current | `results/gate_study.json` → `perturbation` | `python scripts/run_gate_study.py --claims 200` (seed 11) |
| G2 | Over-payment caught by new gate at +1 / +10 / +50 / +100%: **105, 109, 161, 171 of 176** | 176 | — | current | same | same |
| G3 | False alarms on the engine's own answer: **0** (200 claims, study) and **0** (560 claims, 7 seeds, tests) | 200; 560 | 0 of 560: [0%, 0.68%] Wilson (computed here) | current | `results/gate_study.json` → `false_alarms`; `tests/test_gate.py` | as G1; `pytest tests/test_gate.py` |
| G4 | Payable pinned to within paise: **105 / 176 (60%)** | 176 | — | current | `results/gate_study.json` → `interval_width.pinned_within_paise` | as G1 |
| G5 | Interval width as share of bill: median **0.0000**, mean **0.0716**, max **0.4281**, worst-decile mean **0.3100** | 176 | — | current | `results/gate_study.json` → `interval_width` | as G1 |
| G6 | Metamorphic relations passed: **9 of 9** relations, every checked case (MR8 41/41, MR10 176/176, MR11 81/81, others 200/200) | 200 claims | — | current | `results/gate_study.json` → `metamorphic` | as G1 |
| G7 | Defect classes caught by metamorphic relations but not by bound checks: **6** | 6 mutants | — | current | `reports/03` §4.2; `tests/test_metamorphic.py` | `pytest tests/test_metamorphic.py` |
| G8 | Silent bugs revert-verified: **20 / 20** | 20 | — | current | `scripts/verify_silent_bugs.py` | `python scripts/verify_silent_bugs.py` |

## A1, settlement computation by LLMs

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| A1-1 | PAL @ Anthropic exact **82.3%** | 150 claims | [75.8, 87.9] | current | `paper_tables.json` → `A1_scaled` (transcribed from console log; per-claim records lost, bug 15) | `python scripts/run_a1_scaled.py` (2,400 calls, $5.83) |
| A1-2 | CoT @ Google **62.0%**; CoT @ Anthropic **59.0%** | 150 | [54.0, 69.4]; [50.7, 66.2] | current | same | same |
| A1-3 | PAL @ Google **39.0%** | 150 | [31.2, 46.7] | current | same | same |
| A1-4 | Structured JSON @ Anthropic **0.0%**; @ Google **6.0%** | 150 | [0.0, 2.5]; [3.2, 11.0] | current | same | same |
| A1-5 | Direct @ Anthropic **2.0%**; @ Google **2.7%** | 150 | [0.7, 5.7]; [1.0, 6.7] | current | same | same |
| A1-6 | PAL − CoT at Anthropic **+23.3 pts** | 150, paired | [+15.0, +31.3] | current | `A1_scaled.comparisons` | same |
| A1-7 | CoT@Anthropic − structured@Google **+53.0 pts** | 150, paired | [+44.0, +61.7] | current | same | same |
| A1-8 | CoT@Google − CoT@Anthropic **+3.0 pts**, not resolved | 150, paired | [−4.7, +10.3] | current (null) | same | same |
| A1-9 | Minimum detectable effect **16.0 pts** (was 70.0 at n = 12) | 150 | — | current | `A1_scaled.mde_at_n`; `reports/02` §1 | — |
| A1-10 | Paraphrase range, direct: **1.3% to 17.3%** (16.0 pts); CoT **58.0% to 62.0%** (4.0 pts); PAL 7.3; structured 2.0 | 150 × 5 paraphrases, Google | — | current | `paper_tables.json` → `A1_prompt_variation`; `runs/a1_scaled/n150_r1_v5_google.json` | `python scripts/run_a1_scaled.py` with 5 variants, Google (2,992 calls, $1.25; exact argv not in file, see PAPER_FACTS) |
| A1-s | n = 12: PAL@Anthropic 91.7%, CoT@Google 80.6%, … ; 432 calls, $0.6969 | 12 | Wilson e.g. [0.646, 0.985] | **superseded** | `reports/02` §2 | — |
| A1-w | "144 calls, $0.058" | — | — | **withdrawn** (bug 12) | `reports/00` §2 | — |
| A1-w2 | "CoT at Google is the efficient frontier" | — | — | **withdrawn** | `reports/02` §7 | — |

## A2, CIS extraction

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| A2-1 | Rule-field fill rate: regex **18.0%**, LLM **53.6%** (+35.6 pts) | 77 CIS | not computed (descriptive) | current | `docs/MODELS.md` A2; `runs/a2/` | see PAPER_FACTS item 7 ($0.046) |
| A2-2 | Schema-valid outputs **77 / 77** | 77 | — | current | same | same |
| A2-3 | Executable PolicySpecs **10 / 76 (13%) → 76 / 76** after binding specimen schedules (sum insured assumed, labelled) | 76 | — | current | `docs/STATUS_REPORT.md` §4 | `python scripts/bind_policy_schedules.py` |

## A3, clause-denial entailment, health

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| A3-1 | ModernBERT-large macro-F1 **0.839** | 353 ex / 99 awards | [0.764, 0.878] cluster | current | `reports/02` §4 (paper_tables gap) | `python scripts/analyse_phase2.py` (no API) |
| A3-2 | InLegalBERT + ContractNLI **0.828** | 353 | [0.755, 0.884] | current | same | same |
| A3-3 | InLegalBERT **0.794**; bert-base **0.774**; legal-bert **0.774** | 353 | [0.744, 0.870]; [0.681, 0.812]; [0.701, 0.833] | current | same | same |
| A3-4 | Prompted: 3-shot Anthropic **0.683**, zero-shot Anthropic **0.670**, zero-shot Google **0.608**, 3-shot Google **0.557** | 353 | [0.609, 0.754]; [0.602, 0.737]; [0.545, 0.673]; [0.496, 0.617] | current | same | same |
| A3-5 | ModernBERT − 3-shot Anthropic **+0.110** | 353, paired | [+0.064, +0.156] | current | same | same |
| A3-6 | ModernBERT vs InLegalBERT+CNLI: significant on **0 of 3 seeds** | 3 seeds | McNemar p 1.00, 0.43, 0.84 | current | `reports/02` §4 | same |
| A3-7 | Latency: encoder **4.5 ms/example** (109M) vs **1,111 ms** (3-shot Anthropic) | — | — | current | `reports/02` §4 compute table | — |
| A3-8 | Comparisons surviving BH: **25 of 36** | 36 | — | current | `reports/02` §4 | same |
| A3-w | Few-shot helps (+0.020 Anthropic) / hurts (−0.051 Google) | — | span zero | **withdrawn** | `reports/02` §4 | — |

## A3-life, Phase 7

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| L1 | Dataset **2,314 examples** from **3,308 distinct** life awards; split 1,870 / 29 / 415 | — | — | current | `data/processed/a3_life_entailment/manifest.json`; `reports/07` §1 | `python scripts/build_life_entailment.py` |
| L2 | Best arm ModernBERT-large + CNLI macro-F1 **0.676 ± 0.006** (seed sd), accuracy **0.820** | 415 | per-arm CI: see PAPER_FACTS Q3 | current | `results/a3_life.json` | `python scripts/analyse_a3_life.py` (no API) |
| L3 | ContractNLI raises macro-F1 on **4 of 4** encoders, +0.021 to +0.043; no single interval clears zero | 415, paired | e.g. bert-base +0.043 [−0.020, +0.127] | current | `results/a3_life.json`; `reports/07` §3 | same |
| L4 | ContractNLI raises accuracy significantly on **3 of 4** encoders, BH-adjusted **p = 0.0062** | 415, family 8 | — | current | same | same |
| L5 | ContractNLI lowers seed sd on 3 of 4 (ModernBERT **0.021 → 0.006**) | 3 seeds | — | current | `reports/07` §4 | same |
| L6 | InLegalBERT − legal-bert: **−0.004** plain, **+0.002** with CNLI; McNemar p 0.63, 0.42 | 415 | [−0.074, +0.073]; [−0.061, +0.060] | current (null) | same | same |
| L7 | CONTRADICTED F1, best arm: **0.411** | 51 test examples | not recorded | current | `reports/07` §5 | same |
| L-w | "InLegalBERT + CNLI best at 0.719"; "109M beats 396M by 0.050"; 3,450 / 38 / 738 | — | — | **withdrawn** (bugs 18, 19) | `reports/07` §6 | — |

## B1, precedent retrieval

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B1-1 | nDCG@10: random **0.2875**, BM25 **0.3497**, BGE-M3 **0.4585**, RRF **0.4353** | 200 queries, 4 documents | see differences | current | `runs/b1/results.json`; `docs/STATUS_REPORT.md` §3 | see PAPER_FACTS item 8 |
| B1-2 | BGE-M3 − random **+0.171** | 200 | [+0.136, +0.206] (queries treated as independent: a lower bound on width) | current | `reports/02` §6 | `python scripts/analyse_phase2.py` |
| B1-3 | BM25 − random **+0.062** | 200 | [+0.031, +0.094] | current | same | same |
| B1-4 | BGE-M3 − RRF **+0.023**, not established | 200 | [−0.003, +0.050] | current (null) | same | same |
| B1-5 | Relevance-proxy density **41.2%**; 70% of awards plead one ground | — | — | current | `docs/MODELS.md` B1 | — |
| B1-w | nDCG 0.72 (bug 4); "hybrid worse than dense" | — | — | **withdrawn** | | |

## B2, outcome prediction and calibration

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B2-1 | LightGBM + TF-IDF accuracy **0.847** | 2,308 awards / 20 docs | [0.757, 0.911] cluster | current | `runs/b2/predictions.json`; `reports/02` §3 | `python scripts/analyse_phase2.py` |
| B2-2 | LightGBM **0.834**; logreg **0.789**; majority **0.466** | 2,308 | [0.739, 0.899]; [0.675, 0.866]; [0.313, 0.588] | current | same | same |
| B2-3 | Models beat majority by **+0.323 to +0.381** | paired | e.g. +0.381 [+0.246, +0.542] | current | same | same |
| B2-4 | LightGBM+TF-IDF − LightGBM **+0.013**, not established | paired | [−0.012, +0.046] | current (null) | same | same |
| B2-5 | Design effect **21 to 30**; effective n **≈ 111** | — | — | current | same | same |
| B2-6 | ECE raw **0.1227** → isotonic **0.0719** (10 equal-mass bins) | 2,308 | [0.075, 0.194] → [0.034, 0.136] | current | same | same |
| B2-7 | 0.8–0.9 confidence bin: **82** predictions, mean confidence **0.849**, accuracy **50.0%** | 82 | Wilson [39.4%, 60.6%] (computed here) | current | `reports/01` §5 | same |
| B2-s | n = 2,209 results (0.852 etc.) | — | — | **superseded** (corpus state not on disk) | `reports/01` §5 | — |
| B2-w | 0.917 (bug 1), ECE 0.0000 (bug 2), majority 0.812 (bug 3); "TF-IDF beats metadata" | — | — | **withdrawn** | | |

## B4, verification ladder

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B4-1 | Deterministic gate: Δ exact **+42.0** (Google drafts), **+38.0** (Anthropic) | 100 claims, paired | [+32, +52]; [+29, +47] | current | `runs/b4_scaled/results.json`; `reports/05` §4 | `python scripts/run_b4_scaled.py --claims 100 --providers anthropic,google --workers 8 --budget 4.5` (seed 11, $3.38) |
| B4-2 | Deterministic gate false alarms **0%** (0 of 200 checks) | 200 | [0%, 1.9%] Wilson (computed here) | current | same | same |
| B4-3 | Claude-Haiku judge: Δ **0.0**; flagged **0 / 100** own-family, **1 / 100** other; miss rate **100%** [93, 100] and **98%** [89, 100] | 100 | as stated | current | same | same |
| B4-4 | Gemini judge: Δ **−27.0** (Anthropic drafts), **−29.0** (Google) | 100 | [−36, −18]; [−38, −20] | current | same | same |
| B4-5 | Line-item reconciliation succeeds: Anthropic **43 / 100**, Google **0 / 98** | 100; 98 | — | current | same | same |
| B4-6 | Models mis-transcribe the bill by **₹20 to ₹870** on nearly every claim; stated total contradicts own working by up to **₹16,970** | 100 | — | current | `reports/05` §4 | same |
| B4-7 | Self-consistency (+6, +10) and CoVe (+8, −9): not established | 100 | all span zero | current (null) | same | same |
| B4-8 | Minimum detectable effect **10.7 pts** (was 23.0 at n = 26) | — | — | current | `B4_scaled.mde_at_n` | — |
| B4-x | "Line-item gate +48 pts" | — | — | **must not be claimed** (98–100% false alarms) | `reports/05` §4 | — |
| B4-s | n = 26: gate +11.5 [+0.0, +26.9], adj p 0.625 | 26 | | **superseded** | `reports/02` §5 | — |

## Contamination (Phase 4)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| C1 | Usable date-split cutoffs: **0 of 6** (2019–2024); corpus ends 2023 | — | — | current | `results/contamination.json` → `date_split` | `python scripts/run_contamination.py` (date split is free) |
| C2 | Guided-completion gap, Gemini 2.5 Flash-Lite: **+0.0073** ROUGE-L (control baseline 0.197) | 200 awards | [+0.0002, +0.0143] | current | `contamination.json` → `guided_completion_runs` | `python scripts/run_contamination.py --guided 200 --providers google --budget 0.6` ($0.10) |
| C3 | Guided-completion gap, Claude Haiku 4.5: **−0.0030** | 115 | [−0.0074, +0.0013] | current (null) | same | `--guided 120 --providers anthropic,google --budget 1.5` |
| C4 | Recency, Gemini old − recent: **−0.0030** (old +0.0087, recent +0.0117) | 160 per cohort | cohort CIs [+0.0013, +0.0163], [+0.0039, +0.0197] | current | `contamination.json` → `recency_contrast` | `--recency 160 --providers google --budget 0.8` |
| C5 | Recency, Claude Haiku: old − recent **+0.0003**; both cohorts negative (−0.0086, −0.0089) | 80 per cohort | [−0.0130, −0.0041]; [−0.0162, −0.0022] | current | same | `--recency 80 --providers anthropic --budget 1.4` |
| C6 | Exchangeability excess over control (Qwen2.5-0.5B): **t = +1.26, p = 0.21** | 60 sequences × 100 shuffles | — | current (null) | `results/exchangeability.json` | `python scripts/run_exchangeability.py --sequences 60 --shuffles 100 --run-length 12` (GPU, no API) |
| C7 | Uncontrolled exchangeability: 30 / 60 sequences p < 0.05 (3 expected), Fisher p = 2.2 × 10⁻²¹ | 60 | — | current, reported only beside C6 | same | same |
| C-w | Gemini recency gradient +0.0108 (n = 80); excess p = 0.053 (25 seq); "null on both models" | — | — | **withdrawn** | `reports/04` | — |

## Wordings (Phase 6)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| W1 | Wordings with discretionary language: **75 / 93 (81%)** | 93 | not recorded (Wilson [71.5%, 87.4%] computed here) | current | `results/dispute_signals.json`; `reports/06` | `python scripts/run_dispute_signals.py` |
| W2 | "In the opinion of the Company" **72** of 122 discretionary occurrences; "sole discretion" **2** | 93 | — | current | same | same |
| W3 | Restate a standard exclusion without its code: **50.5%** | 93 | [40.6%, 60.5%] | current | same | same |
| W4 | Dangling cross-references: **48 / 93** | 93 | — | current | same | same |
| W5 | Median **276** numbered clauses (max 925); median **30** repeated undefined terms | 93 | — | current | same | same |
| W6 | Mean discretionary phrases per wording **1.31** | 93 | [1.15, 1.47] | current | same | same |
| W7 | Has a findable Definitions section: **67.7%** | 93 | [57.7%, 76.4%] | current | same | same |
| W8 | Proportionate deduction imposed **38 / 93**; of those, exempt heads named in only **9** (76% silent) | 93 | — | current | `data/reference/proportionate_deduction_exemptions.csv`; `docs/MODELS.md` | not recorded (script that wrote the CSV to be identified) |
| W9 | Insurers linkable for the predictive test: **2** (≥ 20 decided health awards) | — | — | current | `reports/06` §3 | as W1 |
| W-w | Median defined terms 0 | — | — | **withdrawn** (bug 20) | | |

## Corpus

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| K1 | Awards, distinct: **15,814** (awards.jsonl 7,203 + awards_recent 8,612); rows 18,444 | — | — | current | `reports/08` §6 | count distinct ids in both files |
| K2 | Life award rows that are exact duplicates: **2,622 of 5,930 (44%)**; health **0 of 3,525** | — | — | current | same | same |
| K3 | Recent corpus: **8,612** awards, **3,527** dated 2018+; 8,249 life, 113 health | — | — | current | `reports/04` §4; `reports/08` §6 | `python scripts/<award re-parse>` (see PAPER_FACTS item 1) |
| K4 | Outcome determined on **67.8%** of awards.jsonl | 9,832 rows | — | current | `docs/STATUS_REPORT.md` §2 | `python scripts/reclassify_outcomes.py` (dry run by default) |
| K5 | e-Jagriti consumer judgments: **1,242** across 54 commissions | — | — | current | same | — |

## Spend

| # | Number | Status | Source |
|---|---|---|---|
| S1 | API spend to 25 Sept: $4.76 (to Phase 1) + $10.46 (Phase 5) + $2.04 (Phase 4 re-runs); see PAPER_FACTS item 9 for the reconciled total | to reconcile | `reports/00` §4, `reports/05` §1, `reports/04` |

## Pending from the build plan (filled as each lands)

V1 detector precision and score sensitivity; V2 fact-lock violation rate; V3
answer accuracy; R2 life ladder with the recent corpus; R3 exchangeability at
a larger model; R5 Anthropic paraphrase study and guided completion n = 200;
R4 CIS re-check; R8 link rate; W5 red-flag frequencies; R7 synthetic bill
reading.
