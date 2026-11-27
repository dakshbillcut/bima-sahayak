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

Last updated: **28 November 2026** (lead, B10 records refresh on `7afcaec`): Track A's
November rows added in one section (A0, A2, A4, A5, A1 voice and advisor, A3 terms to watch,
A7; A6 was already in), G6 and G8 restated (G6b, G8b), October rows that November rows
replace marked superseded with the reason, every changed row checked against the repository.
Voice adaptation (`lead/voice`, merged 28 Nov) is rows N-V-1 to N-V-6; the A1 step-5
evaluations (`lead/a1-evals`, merged 28 Nov) are rows N-A1-1 to N-A1-15. The B10 rows written
before those merges were renamed so as not to collide (N-A1-P1, N-A1-P2, N-A1-S5).
Earlier: 14 October 2026, after R3, R5, W1 disclosures and V1 steps 2–4; November rows from
11 November on (sections after "November 2026").

> **Read first.** (1) The A3 health test set overlaps train: 212 of 353 test
> examples have premises that are in train. The A3 rows give both the reported
> figure (now **superseded**) and the clean-subset figure (**current**).
> (2) B4 is reported as gate **detection** (B4-1, B4-2); the +38/+42 points
> are an oracle-repair upper bound (B4-u), because flagged drafts were
> replaced with the engine's answer, which is the answer key. (3) All LLM experiments use
> one nested seed-11 claim sequence with no held-out tuning set.
> The Phase 2 B2/A3/B1 tables, lost from `results/paper_tables.json` (bug 21),
> were regenerated on 14 Oct into `results/phase2_tables.json` and merged back;
> B2 reproduces exactly.
> (4) **November supersedes.** The A3 health split was replaced twice (v2 by source
> book, then v3 with five test books and a near-duplicate check): quote A3 health from
> N-A3-1 to N-A3-10, not from A3-1c..A3-5c or A3v2-1..3. The policy library is 130 parsed
> and 110 standalone hospitalisation products (V1-1c), not "133 executable".

## Engine and gate (no API, synthetic claims)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| E1 | Deterministic engine exact rate on A1 claims: **100.0%** | 150 claims | [97.5%, 100.0%] | current | `results/paper_tables.json` → `A1_scaled.arms.deterministic` | `python scripts/run_a1_scaled.py` (engine arm is free; LLM arms cost $5.83) |
| E2 | Room-upgrade example: bill ₹2,61,000 → payable **₹1,48,275**; proportionate deduction **₹71,750** | 1 scenario | — | current | `prototype/scenarios.json` (room_upgrade) | `python prototype/app.py`, or `app.run()` on scenario 0 |
| E3 | Gate interval on the room-upgrade example: **[₹1,48,274.50, ₹2,12,850.50]**, width **24.7%** of bill | 1 scenario | — | current | prototype gate output | as E2 |
| G1 | Under-payment caught, old gate → new gate: **0 / 704 → 704 / 704** | 176 payable claims × 4 magnitudes | new: [99.5%, 100%] Wilson on 704 (computed here, not in file) | current | `results/gate_study.json` → `perturbation` | `python scripts/run_gate_study.py --claims 200` (seed 11) |
| G2 | Over-payment caught by new gate at +1 / +10 / +50 / +100%: **105, 109, 161, 171 of 176** | 176 | — | current | same | same |
| G3 | False alarms on the engine's own answer: **0 of 560** (7 seeds × 80) and **0 of 4,000** (20 seeds × 200); also 0/200 in the study | 560; 4,000 | Wilson upper 0.68%; 0.096% | current (the "560" was cited before 14 Oct with no test behind it) | `results/gate_soundness.json` | `python scripts/gate_soundness_sweep.py` (2 s) |
| G4 | Payable pinned to within paise: **105 / 176 (60%)** | 176 | — | current | `results/gate_study.json` → `interval_width.pinned_within_paise` | as G1 |
| G5 | Interval width as share of bill: median **0.0000** (0.0000118), IQR **0.140**, mean **0.0716**, max **0.4281**, worst-decile mean **0.3100**; bimodal: 104 non-breach claims all pinned, 72 room-breach claims median 0.153 | 176 | — | current | `results/gate_study.json`; `docs/PAPER_FACTS.md` item 12 | as G1 |
| G6 | Metamorphic relations passed: **9 of 9** relations, every checked case (MR8 41/41, MR10 176/176, MR11 81/81, others 200/200) | 200 claims | — | superseded 11 Nov 2026 by G6b (A0 added MR4, MR5, MR9 and MR13; the gate study's file still holds these nine, unchanged) | `results/gate_study.json` → `metamorphic` | as G1 |
| G6b | Metamorphic relations: **13** (MR1–MR13; was 9), all passing on every checked case: MR4, MR5, MR9, MR13 200/200 on 200 claims (seed 11) and 300/300 on 300 (seed 7); the first nine unchanged (MR8 41/41, MR10 176/176, MR11 81/81 on seed 11). **10 of the 13 have a planted-mutant test** (MR1, 3, 4, 5, 6, 7, 9, 10, 12, 13), so "each kills a planted mutant" is not claimed for MR2, MR8, MR11. The ambulance rule (L8(b)) kept all 13 passing on 24 ambulance bills | 200; 300 claims | — | current (A0, 11 Nov; mutant count corrected `0972a97`; checked on `7afcaec`: `tests/test_metamorphic.py` has 10 `test_mr*_catches_*` tests and asserts ids MR1–MR13) | `reports/A0_engine_fixes.md` §2; `reports/A0b_engine_rules.md` §2; `tests/test_metamorphic.py` | `python -m pytest tests/test_metamorphic.py` |
| G7 | Defect classes caught by metamorphic relations but not by bound checks: **6** | 6 mutants | — | current | `reports/03` §4.2; `tests/test_metamorphic.py` | `pytest tests/test_metamorphic.py` |
| G8 | Silent bugs revert-verified: **20 / 20** | 20 | — | superseded by G8b (bugs added to the revert table since October) | `scripts/verify_silent_bugs.py` | `python scripts/verify_silent_bugs.py` |
| G8b | Silent bugs revert-verified: **23 / 23** (the `REVERTS` table holds 23 entries, labelled 1–21, 28 and 30; A0 reported 22/22 on 11 Nov, 23/23 since the scorecard bug 30) | 23 | — | current (re-run on `lead/records`, 28 Nov; see the run in `PROGRESS.md`) | `scripts/verify_silent_bugs.py` | `python scripts/verify_silent_bugs.py` |
| E4 | Frozen answer keys the L8(b) ambulance rule would change (keys not edited): B3 dev **8 / 60**, B3 test **36 / 300**, B3 hard **12 / 100**, B7 **27 / 200**; every one by an ambulance step; 4 of the 40 C3 hand-calc cases among them | 660 cases | — | current (27 Nov 2026, lead/engine) | `results/engine_rule_impact.json` | `python scripts/engine_rule_impact.py` |
| E5 | A4 text reading, test set, re-run on main after Excl02 (1bce868): policy-should-pay exact **140 / 140** (unchanged); wrongful found **116 / 117** (was 122 / 123), precision **116 / 116** (was 122 / 122), correct cuts called unsupported **0 / 436** (was 0 / 451), owed exact **123 / 123** (was 128 / 128), truth repudiates **17** (was 12). Denominators moved because 56 of 200 cases drew other policies (library 133 → 130, a91c075) and 7 now hit Excl02; the engine changes of L8(b)/(d) moved no row | 140 | recall [0.953, 0.999]; precision [0.968, 1.00]; pays [0.973, 1.00] | current; supersedes the 11 Nov figures in `reports/A4_claim_understander.md` §5.3 (cases redrawn, not a product change) | `results/a4_claims_eval_text_postexcl02.json`, `results/a4_claims_eval_text_engine.json` | `python scripts/eval_a4_claims.py` |
| E5-F1 | A4 wrongful-deduction detection F1, same run as E5: TP **116**, FP **0**, FN **1** → **F1 = 232/233 = 0.996** (micro); per deduction category co-pay 29/0/0, deductible 17/0/0, proportionate 22/0/0, room 24/0/0 (F1 1.000 each), non-payable 24/0/1 (**0.980** [0.931, 1.000]); macro over the 5 categories 0.996; per injected kind macro 0.997 over 6 kinds, `W_prop_exempt_heads` (2 positives, both found) left out. The lead prompt's 0.996 from 122/123 is the superseded 11 Nov run; the value from today's counts is also 0.996 | 123 letters (140 cases) | [0.986, 1.000] bootstrap over letters, 1,000 resamples; no FP to resample, so the lower bound is optimistic | current (28 Nov, F1 everywhere) | `results/a4_wrongful_f1.json`; `reports/A4_claim_understander.md` §5.3 | `python scripts/score_f1.py a4` |
| E6 | A2 personal estimate re-run on main after Excl02: users exact **30 / 30** (unchanged); repudiated room options **15** (was 6): 6 users drew other policies (library 133 → 130), U11 and U19 now repudiated under Excl02, U18 gains an Excl02 ground; the engine changes of L8(b)/(d) moved nothing | 30 users, 90 rooms | users [0.887, 1.00] | current; supersedes the 15 Nov run (a976da2) | `results/a2_personal_eval_postexcl02.json`, `results/a2_personal_eval.json` | `python scripts/eval_a2_personal.py` |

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
| A1-11 | **R5, Claude paraphrases v1–v4** (v0 from A1-1..5): PAL 83.3 / 84.7 / 82.0 / **86.0%** (all 5 wordings 82.0–86.0, **4 pts**); CoT 54 / 65 / 59 / 61% (11 pts); structured 0 / 1 / 0 / 0%; direct 55 / 59 / 51 / 60% (**58 pts** with v0's 2.0%) | 150 claims per cell | PAL v4 [79.5, 90.7] | current | `reports/R5_prompt_sensitivity.md`; PAL `runs/a1_scaled/*_pal.json`; direct/CoT/structured from `results/logs/r5_paraphrase.log` (rows not saved, bug 22) | `python scripts/run_r5.py paraphrase|pal|pal_v4` |
| A1-12 | "direct" paraphrases make Claude reason before answering despite "digits only": **10 / 10** inspected v1 answers begin with step-by-step working, mean 451 output tokens (v0: ~9) | 10 claims | — | current | `runs/a1_scaled/n10_r1_v1_anthropic_from-v1_direct.rows.jsonl` | `python scripts/run_r5.py inspect_direct` ($0.03) |
| A1-13 | v0 direct re-run on Claude: **2.0%**, identical to Phase 5 (no drift) | 150 | [0.7, 5.7] | current | `runs/a1_scaled/n150_r1_v1_anthropic_direct.json` | `python scripts/run_r5.py control` ($0.14) |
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

Source for clean-subset rows: `results/a3_leakage_audit.json`, reproduce with
`python scripts/audit_a3_leakage.py` (no training, no API; award-clustered
bootstrap, 10,000 resamples, seed 20261014).

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| A3-0 | Test examples whose premise is in train: **212 of 353** (60 of 99 awards); exact triple copies **122** | 353 | — | current | `results/a3_leakage_audit.json` | `python scripts/audit_a3_leakage.py` |
| A3-1c | Clean subset macro-F1: ModernBERT **0.755**, InLegalBERT+CNLI **0.727**, bert-base **0.702**, legal-bert **0.675**, InLegalBERT **0.668** | 141 ex / 39 awards | [0.672, 0.824]; [0.656, 0.788]; [0.620, 0.780]; [0.587, 0.759]; [0.594, 0.737] | superseded for A3 health by N-A3-1..10 (the Phase 2 split was replaced by v2, split by source book, then by v3 on 13 Nov with 5 test books and a near-duplicate check); kept as the Phase 2 clean-subset measurement | same | same |
| A3-2c | Clean subset, prompted: zero-shot Claude **0.705**, 3-shot Claude **0.669**, zero-shot Gemini **0.565**, 3-shot Gemini **0.498** | 141 | [0.601, 0.801]; [0.557, 0.781]; [0.469, 0.659]; [0.420, 0.574] | superseded for A3 health by N-A3-1..10 (the Phase 2 split was replaced by v2, split by source book, then by v3 on 13 Nov with 5 test books and a near-duplicate check); kept as the Phase 2 clean-subset measurement | same | same |
| A3-3c | Encoders vs Claude prompting on clean: **0 of 10** differences exclude zero (e.g. ModernBERT − zero-shot Claude +0.050 [−0.063, +0.159]) | 141, paired | as stated | superseded for A3 health by N-A3-1..10 (the Phase 2 split was replaced by v2, split by source book, then by v3 on 13 Nov with 5 test books and a near-duplicate check); kept as the Phase 2 clean-subset measurement | same | same |
| A3-4c | Encoders vs Gemini prompting on clean: **9 of 10** exclude zero (e.g. ModernBERT − 3-shot Gemini +0.257 [+0.152, +0.351]) | 141, paired | | superseded for A3 health by N-A3-1..10 (the Phase 2 split was replaced by v2, split by source book, then by v3 on 13 Nov with 5 test books and a near-duplicate check); kept as the Phase 2 clean-subset measurement | same | same |
| A3-5c | InLegalBERT + CNLI − InLegalBERT on clean: **+0.059** | 141, paired | [+0.009, +0.109] | superseded for A3 health by N-A3-1..10 (the Phase 2 split was replaced by v2, split by source book, then by v3 on 13 Nov with 5 test books and a near-duplicate check); kept as the Phase 2 clean-subset measurement | same | same |
| A3-1 | ModernBERT-large macro-F1 **0.839** (full 353) | 353 / 99 awards | [0.764, 0.878] | superseded (leaked test) | `results/phase2_tables.json` → A3 | `python scripts/analyse_phase2.py` (no API) |
| A3-2 | InLegalBERT + ContractNLI **0.828** (full) | 353 | [0.755, 0.884] | superseded | same | same |
| A3-3 | InLegalBERT **0.794**; bert-base **0.774**; legal-bert **0.774** (full) | 353 | [0.744, 0.870]; [0.681, 0.812]; [0.701, 0.833] | superseded | same | same |
| A3-4 | Prompted (full): 3-shot Claude **0.683**, zero-shot Claude **0.670**, zero-shot Gemini **0.608**, 3-shot Gemini **0.557** | 353 | [0.609, 0.754]; [0.602, 0.737]; [0.545, 0.673]; [0.496, 0.617] | superseded | same | same |
| A3-5 | ModernBERT − 3-shot Claude **+0.110** (full) | 353, paired | [+0.064, +0.156] | superseded (not significant on clean) | same | same |
| A3-6 | ModernBERT vs InLegalBERT+CNLI: significant on **0 of 3 seeds** | 3 seeds | McNemar p 1.00, 0.43, 0.84 | superseded with the Phase 2 split (see N-A3-1..10); kept as the Phase 2 seed result | `reports/02` §4 | same |
| A3-7 | Latency: encoder **4.5 ms/example** (109M) vs **1,111 ms** (3-shot Claude) | — | — | current | `reports/02` §4 | — |
| A3-8 | InLegalBERT+CNLI − InLegalBERT, full set: accuracy +0.021 [+0.008, +0.035], BH-adjusted McNemar p **0.18** | 353 | | superseded with the Phase 2 split; v3 contrast is N-A3-3 (−0.011, p_BH 0.24) | `results/phase2_tables.json` | same |
| A3-w | "Fine-tuning beats prompting decisively"; few-shot helps / hurts | — | — | **withdrawn** (clean subset; intervals) | `docs/EXPLAINED.md` §4 | — |
| A3-d | Demo model (retrained 14 Oct, seed 0): full test **0.8192** (reported seed 0: 0.8232), clean **0.6818** | 353; 141 | — | current | `models/build_records/entailment.json` | `python scripts/build_demo_models.py entailment` (GPU, 2 min) |

## A3-life, Phase 7

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| L1 | Dataset **2,314 examples** from **3,308 distinct** life awards; split 1,870 / 29 / 415 | — | — | current | `data/processed/a3_life_entailment/manifest.json`; `reports/07` §1 | `python scripts/build_life_entailment.py` |
| L2 | Best arm ModernBERT-large + CNLI macro-F1 **0.676** (seed sd 0.006), accuracy **0.820** | 415 / 134 awards | [0.622, 0.729]; [0.791, 0.850] award-clustered | current | `results/a3_life.json`; `docs/PAPER_FACTS.md` Q3 | `python scripts/analyse_a3_life.py` (no API) |
| L3 | ContractNLI raises macro-F1 on **4 of 4** encoders, +0.021 to +0.043; no single interval clears zero | 415, paired | e.g. bert-base +0.043 [−0.020, +0.127] | current | `results/a3_life.json`; `reports/07` §3 | same |
| L4 | ContractNLI raises accuracy on **3 of 4** encoders, BH-adjusted **p = 0.0062**, but with the three seeds **pooled as n = 1,245** (the same 415 items three times); each is significant on only 1 of 3 seeds individually | 415, family 8 | — | current, **quote with the pooling caveat** | same | same |
| L5 | ContractNLI lowers seed sd on 3 of 4 (ModernBERT **0.021 → 0.006**) | 3 seeds | — | current | `reports/07` §4 | same |
| L6 | InLegalBERT − legal-bert: **−0.004** plain, **+0.002** with CNLI; McNemar p 0.63, 0.42 | 415 | [−0.074, +0.073]; [−0.061, +0.060] | current (null) | same | same |
| L7 | CONTRADICTED F1, best arm: **0.411** | 51 test examples | not recorded | current | `reports/07` §5 | same |
| L-0 | Life split train/test overlap: **0** test premises in train | 415 | — | current | checked 14 Oct | `docs/PAPER_FACTS.md` item 3 |
| L-w | "InLegalBERT + CNLI best at 0.719"; "109M beats 396M by 0.050"; 3,450 / 38 / 738 | — | — | **withdrawn** (bugs 18, 19) | `reports/07` §6 | — |

## A3-life with recent awards (R2)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| L-R2a | **R2 (pre-registered primary):** ContractNLI effect on the original life test set with 4,387 training examples: bert-base **+0.050** [+0.015, +0.083], InLegalBERT **+0.030** [+0.005, +0.055], legal-bert **−0.025** [−0.048, −0.003], ModernBERT +0.024 [−0.003, +0.051]. 3 of 4 exclude zero, in both directions | 415 examples, 134 awards; 3 seeds | award-clustered bootstrap | current | `results/r2_life.json`; `reports/R2_life_recent.md` | `python scripts/run_r2_life_ladder.py` (GPU ~3.6 h), then `python scripts/analyse_r2_life.py` |
| L-R2b | R2 on recent awards (held-out 2018–2023 documents): ContractNLI helps bert-base +0.054, InLegalBERT +0.051, legal-bert +0.063 (all exclude zero), ModernBERT +0.027 (not) | 431 examples, 136 awards | as stated in the report | current | same | same |
| L-R2c | Best life arm: ModernBERT-large +CNLI **0.662** (old test), **0.674** (recent); 2.3× training data changed old-test scores by −0.014 to +0.036 | 415; 431 | [0.604, 0.717]; [0.625, 0.723] | current | same | same |

## V1 step 1, policy documents to PolicySpecs

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| V1-1 | Health documents: 214 PDFs → **205 distinct** → **133 parsed** (123 in-patient indemnity), **133 executable**, 107 informative | 205 | — | superseded 27 Nov 2026 by V1-1b (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed"); 133 was already 130 since the 16 Nov travel fix (a91c075) | `results/v1_step1_parse.json` | `python scripts/parse_health_wordings.py` |
| V1-1b | 214 PDFs → **205 distinct** → **130 parsed**, 130 executable, 107 informative; of the 130, **110 standalone hospitalisation** (110 executable, 96 informative), 8 add-ons (riders), 3 narrow in-patient, 1 package, 8 not hospitalisation (out of the demo library) | 130; 110 | — | superseded 28 Nov 2026 by V1-1c (co-pay parser fix, lead/product: three co-pays read as "always" were conditional or additional; Care Supreme had no other engine field, so it is no longer informative) | `results/v1_step1_parse.json`; `results/spec_product_lines.json`; `reports/L6_library_restated.md` §3 | `python scripts/parse_health_wordings.py` |
| V1-1c | 214 PDFs → **205 distinct** → **130 parsed**, 130 executable, **106 informative**; of the 130, **110 standalone hospitalisation** (110 executable, **95 informative**), 8 add-ons (riders), 3 narrow in-patient, 1 package, 8 not hospitalisation. Only change from V1-1b: Care Supreme (`0ee0258712855b18`) and both Aspire wordings (`ecb9091c62ef48f5`, `e970f2d6593535b5`) no longer have a co-pay, and Care Supreme (its only engine field) is no longer informative | 130; 110 | — | current | `results/v1_step1_parse.json`; `results/spec_product_lines.json`; `reports/L6_library_restated.md` §3 | `python scripts/parse_health_wordings.py` |
| V1-2 | Not parsed: 69 not health indemnity (17 fixed-benefit, 12 PA, 10 travel, 6 motor, 2 life, 22 unclear), 3 no text | 72 | — | current | same | same |
| V1-3 | Field precision, current extractor: **46 / 50 = 0.92** (fresh fixed-seed sample; Claude-reviewed, not human) | 50 fields | [0.81, 0.97] Wilson | superseded 16 Nov 2026 by V1-3b for the current parser (the 16 Nov parser fixes changed the extractor this sample measured); kept as the 14 Oct extractor's fresh-sample precision | `results/v1_field_sample_v3.json` | `python scripts/sample_spec_fields.py --seed 20261016` |
| V1-3b | Same 50 fields after the 16 Nov parser fixes with Excl02 lists attached: **45 / 50 = 0.90** as measured (one list wrong: 'retina' from 'other than retinal detachment'; fixed after, 46/50 post-hoc, not independent). Agent-judged against source text | 50 fields | [0.79, 0.96] Wilson | current | `results/v1_field_sample_v3_recheck_lists_on.json`; `reports/B_parser_fixes_nov.md` §6 | `python scripts/recheck_v1_field_sample.py` |
| V1-4 | Field precision of earlier versions: 0.72 [0.58, 0.83], 0.76 [0.63, 0.86] | 50 each | | superseded (kept) | `results/v1_field_sample*.json` | |
| V1-5 | Fill rates: waiting periods 69%, room cap 26%, co-pay 25%, ICU cap 13%, proportionate deduction 8%, sub-limits 5%, deductible 2%, exempt heads 1% | 133 | — | superseded 27 Nov 2026 by V1-5b (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed") | `results/v1_step1_parse.json` | |
| V1-5b | Fill rates on the **110**: waiting periods **78.2%** (86), room cap **29.1%** (32), co-pay 27.3% (30), ICU cap 13.6% (15), proportionate deduction 8.2% (9), sub-limits 4.5% (5), deductible 1.8% (2), exempt heads 0% (0). On all 130: 70.8%, 26.9%, 23.1%, 13.1%, 8.5%, 5.4%, 2.3%, 0.8% | 110 | — | superseded 28 Nov 2026 by V1-5c (co-pay parser fix, lead/product: 3 co-pays removed, see V1-1c) | same; `reports/L6_library_restated.md` §3 | same |
| V1-5c | Fill rates on the **110**: waiting periods **78.2%** (86), room cap **29.1%** (32), co-pay **24.5% (27)** [17.5, 33.4], ICU cap 13.6% (15), proportionate deduction 8.2% (9), sub-limits 4.5% (5), deductible 1.8% (2), exempt heads 0% (0). On all 130: 70.8%, 26.9%, **20.8%**, 13.1%, 8.5%, 5.4%, 2.3%, 0.8%. Only the co-pay figure moved | 110 | Wilson 95% on co-pay | current | same; `reports/L6_library_restated.md` §3 | same |
| V1-6 | **Track A, V1 steps 2–4.** Issue-detector precision on 50 sampled hits each: D1 49/50, D2 50/50, D3 50/50, D4 50/50; all four eligible (floor 0.80). Labelled by a rule in code, not by a human; D2's check is close to tautological | 50 per detector | D1 [0.895, 0.997]; D2–D4 [0.929, 1.0] | **D3 and D4 withdrawn as precision estimates** (judged by the rule that generated them, circular; the human re-check C6 was dropped by the owner on 18 Nov; see "Superseded or withdrawn (November)"); D1 and D2 current, builder-checked only | `results/v1_detector_precision.json`; `reports/V1_scores.md` §1 | `python scripts/check_detector_precision.py` |
| V1-7 | Clarity scored **133 / 133**; coverage scored **35 / 133** (a room-rent rule is stated in only 35, **26.3%**); 8 distinct coverage scores; mean 3.54 assumed defaults | 133 | — | superseded 16 Nov 2026 by V1-7b: scored without the policies' own exclusions, so the basket's maternity claim was paid on policies excluding maternity | `results/v1_scores.json` → `summary`; `reports/V1_scores.md` | `python scripts/run_policy_scores.py` |
| V1-7b | **Coverage with each policy's own exclusions** (owner's decision, 16 Nov): **24 of 35** scores moved, all via the basket's maternity claim (Excl18), each down 4.0–8.4 points; mean **60.6** (was 65.4), range 37.4–84.1, **12** distinct scores (was 8), Kendall tau-b v. basket B **+0.930** (was +0.976). Clarity unchanged; 133 / 133 and 35 / 133 scored as before | 35 | — | superseded 27 Nov 2026 by V1-7c (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed"; and Care Heart's co-pay misread fixed) | `results/v1_scores.json` → `summary`; `reports/V1_exclusions_amendment.md` | `python scripts/run_policy_scores.py` |
| V1-7c | **On the 110 standalone hospitalisation products:** clarity scored **110 / 110**, mean **69.09** (28.0–97.0); coverage scored **32 / 110 (29.1%)**, mean **59.66** (37.4–80.0), **11** distinct scores, Kendall tau-b v. basket B **+0.921** (32), mean 3.59 assumed defaults. On all 130 parsed: clarity 130 / 130, mean 69.24; coverage 35 / 130, mean 60.83, tau-b +0.927. One score moved apart from the population: Care Heart coverage 64.5 → 71.6 (co-pay fix) | 110 | — | current | `results/v1_scores.json` → `summary` (110) and `summary_all_parsed` (130); `reports/L6_library_restated.md` §2 | `python scripts/run_policy_scores.py` |
| V1-8 | No findable definitions section **93 / 133 (69.9%)**; dangling cross-reference 57 / 133; discretionary language 49 / 133; standard exclusion without its code 48 / 133 | 133 | — | superseded 27 Nov 2026 by V1-8b (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed") | `reports/V1_scores.md` §6 | same |
| V1-8b | On the **110**: no findable definitions section **78 / 110 (70.9%)**; dangling cross-reference 49 (44.5%); discretionary language 42 (38.2%); standard exclusion without its code 33 (30.0%); reference chains ≥ 3 35; undefined terms used more than once 32. On 130: 91, 56, 48, 45, 39, 39 | 110 | — | current | `results/v1_scores.json` → `summary.findings_policies`; `reports/L6_library_restated.md` §2 | same |
| V1-9 | Clarity ranking under ±25% weight changes, 20 draws: Kendall tau-b **0.835–0.981**, median 0.916 | 20 draws | — | superseded 27 Nov 2026 by V1-9b (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed") | `results/v1_scores.json` → `summary` | same |
| V1-9b | Clarity ranking under ±25% weight changes, 20 draws, on the 110: Kendall tau-b **0.839–0.982**, median **0.919** (130: 0.829–0.981, median 0.916) | 20 draws | — | current | `results/v1_scores.json` → `summary` | same |
| V1-10 | **Eligibility facts** (27 Nov, for A1): stated in the wording, of the 110: any entry age **13 (11.8%)**, adult min 11, adult max 11, child min / max 10; sum-insured options **11 (10.0%)**; maternity cover **90 (81.8%)** (60 excluded, 19 base, 11 optional; 20 not determined); maternity waiting period 7 (6.4%); maternity sub-limit 3 (2.7%) | 110 | — | current | `results/eligibility_facts.json` | `python scripts/sample_eligibility_facts.py` |
| V1-10b | Eligibility-fact precision, fixed-seed sample stratified by field, agent-judged against the source page (not a person): sample 2 (seed 20261128, after fixes) **46 / 47 = 0.979**; entry ages 12/12, SI options 10/10, maternity cover 15/15, wait 5/6, sub-limit 4/4. Sample 1 as measured before its 9 errors were fixed: 40 / 49 = 0.816 [0.686, 0.900]. The samples share 14 items, so sample 2 is not fully independent of the fixes | 47 | [0.889, 0.996] Wilson | current | `results/eligibility_facts.json` → `precision_sample`, `sample_1_as_measured` | same |

## B1, precedent retrieval

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B1-1 | nDCG@10: random **0.2875**, BM25 **0.3497**, BGE-M3 **0.4585**, RRF **0.4353** | 200 queries, 4 documents | see differences | current | `runs/b1/results.json`; `docs/STATUS_REPORT.md` §3 | see PAPER_FACTS item 8 |
| B1-2 | BGE-M3 − random **+0.171** | 200 | [+0.136, +0.206] (queries treated as independent: a lower bound on width) | current | `results/phase2_tables.json` → B1 | `python scripts/analyse_phase2.py` |
| B1-3 | BM25 − random **+0.062** | 200 | [+0.031, +0.094] | current | same | same |
| B1-4 | BGE-M3 − RRF **+0.023**, not established | 200 | [−0.003, +0.050] | current (null) | same | same |
| B1-5 | Relevance-proxy density **41.2%**; 70% of awards plead one ground; proxy **never validated by a person** | — | — | current | `docs/MODELS.md` B1; `docs/PAPER_FACTS.md` Q4 | — |
| B1-d | Demo BM25 index reproduces the B1 BM25 arm at nDCG@10 **0.3489** (reported 0.3497) | 200 | — | current | `models/build_records/bm25.json` | `python scripts/build_demo_models.py bm25` |
| B1-w | nDCG 0.72 (bug 4); "hybrid worse than dense" | — | — | **withdrawn** | | |

## B2, outcome prediction and calibration

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B2-1 | LightGBM + TF-IDF accuracy **0.847** | 2,308 awards / 20 docs (19 distinct PDFs) | [0.757, 0.911] cluster | current, read with B2-dup | `results/phase2_tables.json` → B2 (regenerated 14 Oct, matches `reports/02`) | `python scripts/analyse_phase2.py` |
| B2-2 | LightGBM **0.834**; logreg **0.789**; majority **0.466** | 2,308 | [0.739, 0.899]; [0.675, 0.866]; [0.313, 0.588] | current | same | same |
| B2-3 | Models beat majority by **+0.323 to +0.381** | paired | e.g. +0.381 [+0.246, +0.542] | current | same | same |
| B2-4 | LightGBM+TF-IDF − LightGBM **+0.013**, not established | paired | [−0.012, +0.046] | current (null) | same | same |
| B2-5 | Design effect **21 to 30**; effective n **≈ 111** | — | — | current | same | same |
| B2-6 | ECE raw **0.1227** → isotonic **0.0719** (10 equal-mass bins) | 2,308 | [0.075, 0.194] → [0.034, 0.136] | current | same | same |
| B2-7 | 0.8–0.9 confidence bin: **82** predictions, mean confidence **0.849**, accuracy **50.0%** | 82 | Wilson [39.4%, 60.6%] (computed here) | current | `reports/01` §5 | same |
| B2-dup | 276 examples are a duplicated book in folds 3 and 4; LightGBM arms **99.6–100%** on them. Excluding them: LightGBM+TF-IDF **0.827**, LightGBM **0.812** (point); deduplicated 5-fold re-run of LightGBM (metadata): **0.819** | 2,032; 2,170 | not computed | current | `runs/b2/predictions.json`; `models/build_records/outcome.json` | `python scripts/build_demo_models.py outcome` |
| B2-s | n = 2,209 results (0.852 etc.) | — | — | **superseded** (corpus state not on disk) | `reports/01` §5 | — |
| B2-w | 0.917 (bug 1), ECE 0.0000 (bug 2), majority 0.812 (bug 3); "TF-IDF beats metadata" | — | — | **withdrawn** | | |

## B4, verification ladder

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| B4-1 | **Gate detection (the B4 result).** The deterministic gate flags **38 / 53** wrong Claude drafts (**71.7%**) and **42 / 48** wrong Gemini drafts (**87.5%**) | 100 claims per generator | [58.4, 82.0]; [75.3, 94.1] Wilson | current | `results/b4_gate_detection.json` (from `runs/b4_scaled/results.json`) | `python scripts/b4_gate_detection.py` (no API) |
| B4-2 | **Gate false flags:** **0 / 47** right Claude drafts, **0 / 52** right Gemini drafts (0 / 99 together) | 47; 52 | [0, 7.6]; [0, 6.9] Wilson | current | same | same |
| B4-2b | Other checkers, detection / false flags (Claude drafts; Gemini drafts): chain-of-verification 86.8% / 25.5%; 81.3% / 36.5%. Self-consistency 41.5% / 27.7%; 60.4% / 51.9%. Line-item gate 79.2% / 97.9%; 100% / 100% (flags almost everything) | 100 per generator | in the source file | current | same | same |
| B4-u | **Oracle-repair upper bound:** Δ exact **+38.0** (Claude), **+42.0** (Gemini) when every flagged draft is replaced by the engine's answer, **which is the answer key**. Not a repair available without the engine; quote only as an upper bound | 100, paired | [+28, +48]; [+32, +52] (seed 0; `reports/05` used seed 11) | current, **upper bound only** | `runs/b4_scaled/results.json`; `reports/05` §4 | `python scripts/run_b4_scaled.py --claims 100 --providers anthropic,google --workers 8 --budget 4.5` (seed 11, $3.38) |
| B4-3 | Claude-Haiku judge: Δ **0.0**; flagged **0 / 100** own-family, **1 / 100** other; miss rate **100%** [93, 100] and **98%** [89, 100] | 100 | as stated | current | same | same |
| B4-4 | Gemini judge: Δ **−27.0** (Anthropic drafts), **−29.0** (Google) | 100 | [−36, −18]; [−38, −20] | current ("adjusted p < 0.0001" in `reports/05` has no artefact) | same | same |
| B4-c | Calls: **1,600 made, 1,500 counted** (100 Claude-judge calls on Google drafts never merged into the counter); their cost is not recorded | — | — | current | `docs/PAPER_FACTS.md` item 7 | — |
| B4-5 | Line-item reconciliation succeeds: Anthropic **43 / 100**, Google **0 / 98** | 100; 98 | — | current | same | same |
| B4-6 | Line-item answers mis-copy the bill on **96** recorded claims (Claude 21, Gemini 75), by ₹10 to ₹4,89,840 (median ₹1,000), a lower bound (runner kept 3 violations per claim); largest recorded total-vs-working contradiction: stated ₹5,96,300.91, heads sum ₹1,09,090.91 | 100 per generator | — | current; `reports/05`'s "₹20–870" and "₹16,970" are **not reproducible** from stored files | `results/failure_examples.md`; `results/figures/b4_ladder_per_claim.csv` | `python scripts/make_paper_figures.py` |
| B4-7a | No LLM settles any repudiated claim correctly: **0 of 19** PED-repudiated claims, every method (Gemini, n = 150, prompt v0) | 19 | — | current | `results/figures/a1_by_complexity.csv` | same |
| B4-7b | Accuracy falls with complexity: CoT **66/76** on 2-step claims vs **21/51** on 4-step; with proportionate deduction CoT 0.69 → 0.42, PAL 0.43 → 0.35; structured and direct **0 of 52** proportionate claims | 150 | — | current (Gemini only; Claude per-claim records lost, bug 15) | same | same |
| B4-7 | Self-consistency (+6, +10) and CoVe (+8, −9): not established | 100 | all span zero | current (null) | same | same |
| B4-8 | Minimum detectable effect **10.7 pts** (was 23.0 at n = 26) | — | — | current | `B4_scaled.mde_at_n` | — |
| B4-x | "Line-item gate +48 pts" | — | — | **must not be claimed** (98–100% false alarms) | `reports/05` §4 | — |
| B4-s | n = 26: gate +11.5 [+0.0, +26.9], adj p 0.625 | 26 | | **superseded** | `reports/02` §5 | — |

## Contamination (Phase 4)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| C1 | Usable date-split cutoffs: **0 of 6** (2019–2024); corpus ends 2023 | — | — | current | `results/contamination.json` → `date_split` | `python scripts/run_contamination.py` (date split is free) |
| C2 | Guided-completion gap, Gemini 2.5 Flash-Lite: **+0.0073** ROUGE-L (control baseline 0.197) | 200 awards | [+0.0002, +0.0143] | current | `contamination.json` → `guided_completion_runs` | `python scripts/run_contamination.py --guided 200 --providers google --budget 0.6` ($0.10) |
| C3 | Guided-completion gap, Claude Haiku 4.5: **−0.0030** | 115 | [−0.0074, +0.0013] | **superseded** by C3b | same | `--guided 120 --providers anthropic,google --budget 1.5` |
| C3b | **R5:** guided-completion gap, Claude Haiku 4.5, n = 200: **−0.0051** (guided 0.2202, control 0.2252); no sign of memorisation | 200 awards | [−0.0084, −0.0018] | current (console provenance: the write crashed, rows lost) | `results/logs/r5_guided.log`; `reports/R5_prompt_sensitivity.md` | `python scripts/run_r5.py guided` |
| C4 | Recency, Gemini old − recent: **−0.0030** (old +0.0087, recent +0.0117) | 160 per cohort | cohort CIs [+0.0013, +0.0163], [+0.0039, +0.0197] | current | `contamination.json` → `recency_contrast` | `--recency 160 --providers google --budget 0.8` |
| C5 | Recency, Claude Haiku: old − recent **+0.0003**; both cohorts negative (−0.0086, −0.0089) | 80 per cohort | [−0.0130, −0.0041]; [−0.0162, −0.0022] | current | same | `--recency 80 --providers anthropic --budget 1.4` |
| C6 | Exchangeability excess over control (Qwen2.5-0.5B): **t = +1.26, p = 0.21** | 60 sequences × 100 shuffles | — | current (null) | `results/exchangeability.json` | `python scripts/run_exchangeability.py --sequences 60 --shuffles 100 --run-length 12` (GPU, no API) |
| C6b | **R3:** exchangeability excess over control, **Qwen2.5-3B: t = +2.65, p = 0.0105** (mean excess +0.58); pre-registered primary; reverses C6's null on the larger model | 56 sequences (non-identical controls) × 100 shuffles | — | current, **one model family**: the pre-registered replication on SmolLM3-3B-Base is null (N-B8-5, p = 0.102) | `results/exchangeability__Qwen-Qwen2-5-3B.json`; `reports/R3_exchangeability_3B.md` | `python scripts/run_exchangeability.py --model Qwen/Qwen2.5-3B --sequences 60 --shuffles 100 --run-length 12` (GPU ~40 min) |
| C6c | R3 without the 5 sequences holding a duplicated award: t = +2.31, **p = 0.025** (post-hoc) | 51 | — | current (post-hoc) | `results/r3_duplicate_sensitivity.json` | `python scripts/r3_duplicate_sensitivity.py` |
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
| K0 | **Awards after deduplication (owner's decision, 14 Oct): 15,305 distinct** (6,767 + 8,538): health **3,254** (3,141 + 113), life **11,441** (3,261 + 8,180), other 610. Dropped 3,139 rows: 2,629 repeated rows and 510 copies of an award under another id (every such group shares one case number) | — | — | current | `results/award_dedup.json`; map `data/processed/award_duplicates.jsonl` | `python scripts/dedupe_awards.py` (originals kept as `*.with_duplicates.jsonl`) |
| K1 | Awards, distinct ids: **15,814** (7,203 + 8,612 − 1 shared); rows 18,444; distinct texts **15,307** | — | — | **superseded** by K0 (counted before deduplication) | `results/corpus_counts.json` | `python scripts/corpus_counts.py` |
| K1b | Life distinct **11,556** (not 11,557); health **3,638** | — | — | **superseded** by K0 (counted before deduplication) | same | same |
| K2 | Life award rows that are exact duplicates: **2,622 of 5,930 (44%)**; health **0 of 3,525** | — | — | **superseded** by K0 (counted before deduplication) | same | same |
| K3 | Recent corpus: **8,612** awards, **3,527** dated 2018+; 8,249 life, 113 health | — | — | **superseded** by K0 (before deduplication: 8,538 distinct, 8,180 life after) | `reports/04` §4; `reports/08` §6 | `python scripts/<award re-parse>` (see PAPER_FACTS item 1) |
| K4 | Outcome determined on **67.8%** of awards.jsonl | 9,832 rows | — | superseded by N-C-2 (69.7%, after the 14 Oct deduplication; 67.8% is the pre-dedup figure) | `docs/STATUS_REPORT.md` §2 | `python scripts/reclassify_outcomes.py` (dry run by default) |
| K5 | e-Jagriti consumer judgments: **1,242** across 54 commissions | — | — | current | same | — |

## Track B research add-ons (14 October, no API)

| # | Number | n | Interval | Status | Source | Reproduce |
|---|---|---|---|---|---|---|
| R4-1 | "Uncertain" CIS documents re-read: **0 of 56 are health**; 4 PA, 3 travel, 1 motor, 1 fixed benefit, 4 duplicates, 43 other general lines. Health CIS stays 77 | 56 | — | current | `results/r4_uncertain_cis.json`; `reports/R4_uncertain_cis.md` | `python scripts/recheck_uncertain_cis.py` |
| R8-1 | Awards linked to a wording by product name: **13 of 3,257 (0.4%)**; insurers with ≥ 20 links **0** (rule needs 5) | 3,257 | — | current | `results/r8_links.json`; `reports/R8_product_linking.md` | `python scripts/link_awards_to_wordings.py` |
| R8-2 | Link precision, all 13 checked: **5 / 13 = 0.38** (Claude-reviewed, not human). Phase 6 stays descriptive | 13 | [0.18, 0.64] Wilson | current | same | same |
| W5r-1 | Life awards with a complaint-type field: **7,450** (4,248 mis-selling, 3,202 other); filter precision **50 / 50** (Claude-reviewed) | 7,450 | [0.93, 1.00] | current | `results/w5_misselling_flags.json`; `reports/W5_misselling_research.md` | `python scripts/w5_misselling_flags.py` |
| W5r-2 | "Deposit / one-time payment" mentioned in **43.0%** of mis-selling vs **15.4%** of other life awards (**2.8×**); "guaranteed returns" 5.7% vs 2.3% (2.5×); ULIP 11.1% vs 12.0% (0.92×, not a red flag). Mentions, not findings | 4,248 / 3,202 | [41.5, 44.5] / [14.2, 16.7] | current | same | same |
| R7-1 | **Synthetic bills only.** Fully read (every line, reconciled), pre-registered reader: clean **56/60**, scan **36/60**, poor **17/60** | 60 bills | [0.84, 0.97] / [0.47, 0.71] / [0.19, 0.41] | current | `results/r7_synthetic_bills.json`; `reports/R7_synthetic_bill_reading.md` | `PYTHONPATH="vendor/r7;src" python scripts/r7_synthetic_bill_reading.py` (CPU, 8 min) |
| R7-2 | **Synthetic bills only; post-hoc deskew reader** (designed on bill 1): fully read clean **56/60**, scan **55/60**, poor **49/60**; line recall 99.7%, 99.7%, 99.1% of 1,494 | 60 bills | [0.84, 0.97] / [0.82, 0.96] / [0.70, 0.89] | current (post-hoc) | same | same |
| W1-1 | Insurer returns read: **3,411 values**, 850 printed-total checks (694 pass, 25 fail, 129 not checkable); independent page check **2,605 / 2,606** raw strings found | 8 insurers × NL-37/39/45 × 2 years + Ombudsman H3 | — | superseded 27 Nov 2026 by W1-1b (L7 added 10 insurers; these 3,411 values are unchanged inside it) | `results/w1_disclosures.json`; `reports/W1_scorecard.md` | `python scripts/extract_disclosures.py` |
| W1-2 | FY2024-25 health claims repudiated, share of settled + repudiated (insurers' own NL-37, counts): **1.6%** (New India) to **7.4%** (Niva Bupa) across 6 insurers; not comparable across books, not ranked | 6 insurers | — | superseded 27 Nov 2026 by W1-2b (more insurers; Niva Bupa's 75,892 / 10,18,435 = 7.45% is displayed 7.5% by the result file, so "7.4%" was a rounding slip in the text) | `results/w1_scorecard.json` | `python scripts/build_scorecard.py` |
| W1-1b | **After L7 (27 Nov):** returns read for 18 insurers: **4,846 values**, 1,277 printed-total checks (988 pass, 83 fail, 200 not checkable); independent page check for the 10 new insurers **1,171 / 1,171** raw strings found on their stated page. NL figures on **13 of 61** census cards (Care and Star still held back; Go Digit, Tata AIG and Raheja QBE NL-37 held back for failed totals); the rest blocked (9), not found (3), life insurers (27, no NL forms) or defunct (5) | 18 insurers | — | current | `results/w1_disclosures.json`, `results/w1_scorecard.json`; `reports/W1_scorecard.md` § L7 | `python scripts/l7_collect_disclosures.py discover` / `fetch`; `python scripts/extract_disclosures.py`; `python scripts/build_scorecard.py` |
| W1-2b | Health claims repudiated, share of settled + repudiated (NL-37 counts), FY2024-25 year to date: **1.6%** (New India) to **16.4%** (Cholamandalam MS) across **10** insurers (HDFC ERGO 1.8% is for H1 FY2026-27, its only listed period). Not comparable across books, not ranked | 10 + 1 insurers | Wilson per insurer in the result file | current | `results/w1_scorecard.json` | `python scripts/build_scorecard.py` |
| W1-3 | Ombudsman health awards for the complainant, FY2023-24: **54.1%** (New India) to **67.4%** (Oriental) across 9 insurers | 239–3,195 awards per insurer | — | current | same | same |
| P-1 | **Redaction, held out (v2, `373929a`)**: span recall **0.835**; names 0.858, IDs 0.814, addresses 0.754, phones 10/10; char precision 0.790. Labels by five blind Claude agents, not a human | 50 awards, 466 occurrences | [0.798, 0.866] | current | `results/redaction_eval_test_373929a.json`; `reports/redaction_eval.md` | `python scripts/eval_redaction.py --set test --commit 373929a` |
| P-2 | Redaction v1 (`cc6f355`), frozen, first sample: span recall 0.697, char precision 0.781 | 50 awards, 436 occurrences | [0.653, 0.739] | superseded by P-1 | `results/redaction_eval_dev_cc6f355.json` | `... --set dev --commit cc6f355` |
| A3v2-0 | **A3 health re-split by source book** (owner's decision): test 351 examples / 107 awards / 2 books (Book 17: 282, Book 3: 69); no award or premise shared across splits | — | — | current (split) | `results/a3_v2_split.json`; `reports/A3_resplit_design.md` | `python scripts/build_a3_health_v2.py` |
| A3v2-1 | **A3 health, main result (v2):** fine-tuned encoders **0.814–0.837** macro-F1 (InLegalBERT+CNLI 0.837 [0.784, 0.884]); zero-shot Claude **0.702** [0.637, 0.760]; every encoder − zero-shot Claude **+0.112 to +0.135**, all intervals clear of zero (pre-registered) | 351, 107 awards; 3 seeds | award-clustered bootstrap | superseded 13 Nov by v3 (N-A3-1..10): v2's test had 2 books; v3 has 5 and a near-duplicate check, and the ranking reversed ("fine-tuning beats prompting" not supported); kept | `results/a3_v2.json`; `reports/A3_resplit_results.md` | `python scripts/analyse_a3_v2.py` |
| A3v2-2 | **3-shot Claude 0.828** [0.767, 0.878], level with the encoders (no encoder ahead by more than 0.009; not pre-registered); zero-shot Gemini 0.763, 3-shot Gemini 0.693 | 351 | as stated | superseded 13 Nov by v3 (N-A3-1..10): v2's test had 2 books; v3 has 5 and a near-duplicate check, and the ranking reversed ("fine-tuning beats prompting" not supported); kept | same | same |
| A3v2-3 | By book, the ranking reverses: encoders 0.864–0.891 vs 3-shot Claude 0.772 on Book 17; encoders 0.649–0.691 vs 3-shot Claude 0.952 on Book 3. "Fine-tuning beats prompting" is not supported in general | 282; 69 | — | superseded 13 Nov by v3 (N-A3-1..10): v2's test had 2 books; v3 has 5 and a near-duplicate check, and the ranking reversed ("fine-tuning beats prompting" not supported); kept | same | same |
| W4-1 | Health wordings with the standard portability clause: **69 / 133**; window stated in 68: **45** say 30–60 days before renewal, **23** say 45–60 days (20 before renewal, 3 before premium due date) | 133 | — | superseded 27 Nov 2026 by W4-1b (owner decision L6, 27 Nov: V1 figures restated on the 110 standalone hospitalisation products (`results/spec_product_lines.json`, agent-judged); 130 stay "parsed") | `data/policy_specs/portability_terms.json`; `reports/W4_porting.md` | `python scripts/build_portability_terms.py` |
| W4-1b | On the **110**: standard portability clause **68 / 110**; window stated in 67: **44** say 30–60 days before renewal, **23** say 45–60 days (20 before renewal, 3 before premium due date). (On 130: 69, 68, 45, 23) | 110 | — | current | `data/policy_specs/portability_terms.json` counted on the 110; `reports/L6_library_restated.md` §3 | same |
| W4-2 | Transferable credits listed 34; increase-in-SI restart rule stated 66; credit extraction **10 / 10** on a seed-7 sample (Claude-reviewed) | 34 | — | current | same | same |

## Spend and compute

| # | Number | Status | Source |
|---|---|---|---|
| S1 | API spend recorded through 25 Sep: **$18.00** (last OpenRouter ledger reading $17.79 + $0.21); attributable to result files $7.34; with A1 console log and B4 drafts $13.32 | current | `docs/PAPER_FACTS.md` item 9 |
| S2 | Spend since the $25 top-up: **$0.00** | **superseded 28 Nov by S4** (written 13 Oct, before the shared ledger's first call) | `results/spend.jsonl` (empty); `python -m bima.llm.budget` |
| S4 | **All API spend recorded, all time: $298.39** (ledger snapshot 27 Nov 18:30 UTC) = $18.00 before the shared ledger (S1) + $250.39 billed calls in it + $30.00 estimated for Track A's 22 Oct ladder (outside it, from tokens). Supersedes the $226.66 and $243.92 of 16 Nov, which are the same ledger at 21:26 and 22:46 UTC on 15 Nov (the $17.26 between them: A5 letters $15.18, B3 $1.28, B8 $0.80) and leave out the $18.00. Provider: Anthropic direct $227.80, OpenRouter $17.80 + $18.00, Sarvam $4.79. One provider-side check: OpenRouter counter $30.06 vs $30.15 recorded (14 Oct); no Anthropic console figure | superseded 28 Nov by S5 (the A1 step-5 runs added $16.87 after this snapshot) | `reports/SPEND_RECONCILIATION.md`; `python scripts/spend_reconciliation.py` |
| S5 | **All API spend recorded, all time: $315.27** (ledger's last event 27 Nov 20:28 UTC, after every stream's paid runs) = $18.00 before the shared ledger (S1) + **$267.27** billed calls in it + $30.00 estimated for Track A's 22 Oct ladder. Since S4 (+$16.88): `A1_advisor` $16.87 (A1 step 5, N-A1-14). Provider: Anthropic direct $244.67, OpenRouter $17.80 + $18.00, Sarvam $4.79 (voice adaptation $4.77 of it was already in S4). No cap exceeded; no Anthropic console figure to check against | current | `reports/SPEND_RECONCILIATION.md`; `python scripts/spend_reconciliation.py --extra-ledger C:/Users/dc163/Desktop/bima-sahayak/results/spend.jsonl` |
| S3 | GPU hours: **4.78** (3.56 excluding discarded runs), RTX A4000 | superseded by N-GPU (4.78 omitted A3 v2 and R2 and predates November) | `docs/PAPER_FACTS.md` item 9 |

## Pending from the build plan (filled as each lands)

V2 fact-lock detection is N-A5-FL (A5 letters) and N-A1-12, N-A1-13 (A1); V3 answer accuracy and the other A1 step-5 evaluations are N-A1-1 to N-A1-15 (28 Nov); voice adaptation is N-V-1 to N-V-6. A3 v2 is A3v2-0 to A3v2-3 (superseded by v3, N-A3-*). V1 steps 2–4 are rows V1-6 to V1-9; R2 is L-R2a to L-R2c; R3 is C6b and
C6c; R5 is A1-11 to A1-13 and C3b; R4, R8, W1, W4, W5 research and R7 are in the
Track B add-ons section.

---

## November 2026 (Track B, B1–B9)

Every row: number, n, interval, file, command. "Post hoc" marks analyses
decided after seeing results.

### A3 health v3 (B2): `results/a3_v3.json`, `python scripts/analyse_a3_v3.py`

| ID | Number | n / interval | Notes |
|---|---|---|---|
| N-A3-1 | ModernBERT-large macro-F1 **0.727** | [0.690, 0.761]; 794 ex., 229 awards, 5 books; 5 seeds, sd 0.016 | best encoder; lr 1e-5 chosen on dev |
| N-A3-2 | bert-base 0.699, InLegalBERT 0.696, legal-bert 0.695, InLegalBERT+CNLI 0.685 | intervals in file | award-clustered bootstrap, 10,000 |
| N-A3-3 | ContractNLI effect (InLegalBERT+CNLI − InLegalBERT) **−0.011** | [−0.029, +0.007], p_BH 0.24 | no longer helps (was +, "4 of 4 encoders", Phase 2) |
| N-A3-4 | v2 → v3 encoder drop: 0.81–0.84 → 0.69–0.73 | — | v2 had 2 test books; v3 has 5 books and a near-duplicate check |
| N-A3-5 | **Superseded 27 Nov by N-A3-8 for "best prompted"** (Sonnet 5.5 and Opus 5.5 arms added, L10; the Haiku 5.5 and Gemini numbers are unchanged). **Prompted on v3 (13 Nov):** 3-shot Claude Haiku 5.5 **0.745** [0.707, 0.781], zero-shot 0.739 [0.702, 0.775]; Gemini 2.5 Flash-Lite zero-shot 0.680, 3-shot 0.579 | 794 ex., 3 runs each; run sd ≤ 0.008 | best prompted arm is above every encoder |
| N-A3-6 | **Superseded 27 Nov by N-A3-9** (the best prompted arm is now 3-shot Opus 5.5; these comparisons against 3-shot Haiku 5.5 are kept unchanged as the continuity family in `results/a3_v3.json`). Every fine-tuned − best-prompted difference **negative**: −0.018 (ModernBERT, [−0.066, +0.028]) to −0.060 (InLegalBERT+CNLI, [−0.107, −0.012]); 4 of 5 exclude zero unadjusted, **none after BH** (p_BH 0.075, family of 6) | paired, award-clustered | pre-registered weakening condition met: "fine-tuning beats prompting" not supported. Haiku 4.5 arm not run (budget cap) — **superseded by N-A3-7 for the Haiku 4.5 arm; the comparisons are unchanged** |
| N-A3-7 | **Haiku 4.5 on v3 (16 Nov, after the owner moved $0.60):** 3-shot **0.708** [0.665, 0.748], zero-shot 0.668 [0.625, 0.711]. Its v2 3-shot score was 0.828, so it fell 0.12 from v2 to v3, as the encoders did (0.81–0.84 → 0.69–0.73): part of the v2 → v3 drop is that the five v3 test books are harder, not only that leakage was removed. Best prompted is still Haiku 5.5 3-shot; N-A3-6 unchanged | 794 ex., **1 run** (not 3: the cap covered one; temperature 0); $1.28 | `results/a3_v3.json`; batch `msgbatch_01R828MAvs35FN6CrY2iURDj` |
| N-A3-8 | **Sonnet 5.5 and Opus 5.5 on v3 (27 Nov, L10; pre-registered in `reports/B2_design.md` amendment 2):** 3-shot Opus 5.5 **0.793** [0.754, 0.830], 3-shot Sonnet 5.5 0.790 [0.752, 0.825], zero-shot Opus 5.5 0.789 [0.750, 0.826], zero-shot Sonnet 5.5 0.778 [0.738, 0.816]. **Best prompted arm is now 3-shot Opus 5.5** (was Haiku 5.5 3-shot 0.745) | 794 ex., 229 awards; **2 runs** each (pre-registered rule from a dev pilot; run sd ≤ 0.006); pass^2 0.82–0.83; $27.27 of `B2_frontier_arms` | `results/a3_v3.json`; `reports/B2_A3_v3_results.md` |
| N-A3-9 | **Primary family re-run against the new best prompted arm:** every fine-tuned − 3-shot Opus 5.5 difference negative and **significant after BH**: ModernBERT −0.067 [−0.115, −0.019] (p_BH 0.0065), bert-base −0.094, InLegalBERT −0.097, legal-bert −0.098, InLegalBERT+CNLI −0.108 [−0.156, −0.060] (p_BH < 0.0002); ContractNLI contrast unchanged (−0.011, p_BH 0.24). ModernBERT's gap is below the design's detectable size (0.076), so its size is unresolved. Prompted beats fine-tuned on four of five books; Book 15 (15 awards) reverses | paired, award-clustered, 10,000 resamples; family of 6 | `results/a3_v3.json` `comparisons` |
| N-A3-10 | **Secondary (new) family:** Opus 5.5 3-shot − Haiku 5.5 3-shot +0.049 [+0.017, +0.081], Sonnet 5.5 3-shot +0.045 [+0.016, +0.076], Opus 5.5 zero-shot +0.045 [+0.014, +0.076] (all p_BH ≤ 0.0072); Sonnet 5.5 zero-shot +0.033 [−0.000, +0.067] (p_BH 0.050). All below the detectable size, so the size of the gain is unresolved | family of 4 | `results/a3_v3.json` `comparisons_frontier_vs_haiku55` |

### B3 fresh claims: `results/b3_analysis.json`, `python scripts/analyse_b3.py` (synthetic)

| ID | Number | n / interval | Notes |
|---|---|---|---|
| N-B3-1 | Fable 5.2 PAL **0.990**, direct 0.987 | 300 claims; [0.971, 0.997] | 1.000 excluding 11 flagged claims (post hoc); Excluding the 36 ambulance-ambiguous claims (n 264): PAL 0.996 [0.979, 0.999], direct 0.996; excluding both lists (n 259): 1.000 / 1.000 (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-2 | Opus 5.5 PAL **0.983**; pass^3 on hard **0.99** | 300 / 100 claims | pass^3 1.000 (98/98) excluding flagged; Excluding ambulance-ambiguous: PAL 0.996 [0.979, 0.999] (n 264); pass^3 0.989 (n 91); excluding both: 1.000 / 1.000 (n 259 / 90) (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-3 | Sonnet 5.5 structured **0.980**, direct 0.973, CoT 0.967, PAL 0.923 | 300 claims | Excluding ambulance-ambiguous (n 264): structured 0.981, direct 0.977, CoT 0.977, PAL 0.928 (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-4 | Haiku 4.5: direct **0.08**, structured 0.17, CoT 0.70, PAL 0.72 | 300 claims | method still decisive for older models; Excluding ambulance-ambiguous (n 264): direct 0.09, structured 0.15, CoT 0.70, PAL 0.73 (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-5 | Haiku 5.5: 0.58 (CoT) to 0.77 (structured) | 300 claims | below Haiku 4.5 PAL; Excluding ambulance-ambiguous (n 264): 0.61 (CoT) to 0.77 (structured) (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-6 | Sonnet 4.6 (temp 0): 0.73 (PAL) to 0.85 (structured) | 300 claims | Excluding ambulance-ambiguous (n 264): 0.77 (PAL) to 0.87 (structured) (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-7 | Stress set (≥ 4 rules), best: Sonnet 5.5 CoT / structured 0.99 | 100 claims | no model 100%; Excluding the 12 ambulance-ambiguous (n 88): best Opus 5.5 structured and Sonnet 5.5 CoT / structured 0.989; still no model 100% (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-8 | Sonnet 5.5 direct by effort: high 0.973, medium **0.733**, low **0.783**; 0 thinking tokens at low/medium | 300 claims | effort switched thinking off; Excluding ambulance-ambiguous (n 264): high (default) 0.977, medium 0.761, low 0.818 (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-9 | Opus 5.5 direct by effort: low 0.970, medium 0.953, high 0.967 | 300 claims | flat; Excluding ambulance-ambiguous (n 264): low 0.989, medium (default) 0.974, high 0.985 (owner decision 27 Nov; `results/b3_analysis.json` `*_excl_ambulance`) |
| N-B3-10 | Answer-key audit: 11/300 test, 4/100 stress claims flagged | — | post hoc; `results/b3_answer_key_audit.json` |

### B6 dicey terms

| ID | Number | n / interval | File |
|---|---|---|---|
| N-B6-1 | 14,730 clauses from 133 documents (11,447 distinct texts) | — | `results/b6_clauses.json` |
| N-B6-2 | Pre-label agreement (Claude Haiku 5.5 v. Gemini Flash-Lite), kappa: discretionary 0.50, undefined 0.38, ambiguous 0.21, hidden limitation 0.07, not-a-clause 0.68 | 10,951 texts | `results/b6_prelabels_full.json` |
| N-B6-4 | **Superseded 27 Nov** as a quality claim by N-B6-8 (human test set; silver-dev is two models' agreement) and, for the retrained model on silver-dev, by N-B6-13. Clause classifiers on **silver-dev** (agreement with the two families' consensus, not people): ModernBERT-large macro-F1 **0.821** (seed sd 0.006; discretionary 0.93, undefined 0.90, hidden limitation 0.75, ambiguous 0.70), InLegalBERT 0.751 (sd 0.010) | 1,311 dev texts; 5 seeds each | `results/b6_models_silver_dev.json`; `python scripts/summarise_b6_models.py` |
| N-B6-3 | Health awards decided for the policyholder 48.9%; "not medically necessary" **73%** [60, 83]; non-payable items 74% [54, 87] | 2,344 decided | `results/b6_dispute_evidence.json` |

### B1 answers, B4, B7, B8, B9

| ID | Number | File |
|---|---|---|
| N-C-1 | Corpus: 15,305 awards (6,767 + 8,538); health with known outcome 2,436 | B1 answers Q10 |
| N-C-2 | Outcome-known, main file: **69.7%** (supersedes K4's 67.8%) | `scripts/b1_facts/counts.py` |
| N-C-3 | 208 records over 50,000 chars (book-split failures) | `scripts/b1_facts/big.py` |
| N-C-4 | 384 health duplicates removed by the 14 Oct dedup (supersedes "none" and "167") | `data/processed/award_duplicates.jsonl` |
| N-B4-1 | Held: 3,434 documents (health 307, life 2,523, general 604); Arogya Sanjeevani found for 6/20 insurer-line groups, Saral Jeevan Bima 14/21 | `results/b4_held.json` |
| N-B4-C1 | *Superseded 28 Nov by N-B4-C1b (the 27 Nov crawl).* **Census coverage, health (a floor):** retail individual health products in IRDAI's list (FY2013-14 to FY2022-23) with a held document, by UIN or exact name: **71 / 691 = 10.3%** [8.2, 12.8] Wilson. A floor: the list stops at FY2022-23 and marks nothing withdrawn, and most held health documents are later filings (101 held UINs not in the list). Whole-list count, not a sample; the interval treats products as exchangeable (indicative) | `results/b4_census.json`; `reports/B4_coverage.md`; `python scripts/build_census.py && python scripts/report_b4_coverage.py` (16 Nov) |
| N-B4-C2 | *Superseded 28 Nov by N-B4-C2b (the 27 Nov crawl).* **Census coverage, life:** active individual life products with a held document, by UIN: **265 / 971 = 27.3%** [24.6, 30.2] Wilson (IRDAI life list, approvals to 2025) | same |
| N-B4-C1b | **Census coverage, health (a floor), after the 27 Nov crawl of 22 insurers' own sites:** retail individual health products with a held document, by UIN or exact name: **87 / 691 = 12.6%** [10.3, 15.3] Wilson; held health UINs outside IRDAI's list (post-FY2022-23) 197 (was 101) | `results/b4_census.json`; `reports/B4_coverage.md`, `reports/B4_collection_nov.md` §5 |
| N-B4-C2b | **Census coverage, life, after the crawl:** active individual life **294 / 971 = 30.3%** [27.5, 33.2] Wilson; LIC answered this time (active individual 0 → 29 held) | same |
| N-B4-S | **New specs (V1 parser unchanged):** 342 parsed from 1,408 collected files, all executable, 245 informative; 174 distinct UINs, none in the V1 library. Standalone hospitalisation by the 18 Nov method: **265 specs, 137 distinct UINs** (15 specs / 8 UINs not judged). Agent-judged. Kept in `data/policy_specs/wordings_b4/`, not yet in the demo library | `results/b4_parse.json`, `results/b4_spec_product_lines.json` |
| N-B4-P | **Field precision on the new specs, fresh pre-registered sample (seed 20261127, n 50), agent-checked against full page text, not by hand:** strict **39/50 = 0.78 [0.65, 0.87]**; 45/50 = 0.90 [0.79, 0.96] if a left-out printed cap is allowed (rule added after 24 items). Out-of-sample for the parser (insurers it was not developed on); compare V1-3 0.92 and V1-3b 0.90 on the development library | `results/b4_field_sample.json`; `reports/B4_collection_nov.md` §4 |
| N-B5-1 | *Superseded 28 Nov by N-B5-2.* Premium tables (16 Nov): 208 tables, 17,304 printed premiums, 11 products, all HDFC ERGO; 0 against the grain | `reports/B5_premiums.md` |
| N-B5-2 | **Premium tables from insurers' own prospectuses (28 Nov):** 238 tables, **19,105 printed premiums, 20 products** (HDFC ERGO 10; Bajaj, Cholamandalam 3, Generali Central, IFFCO-Tokio, National, Shriram, Tata AIG 2: 10 new), 6 in IRDAI's census; 0 priced against the grain; every one of the 1,917 new cells found as a printed number on its page. 6 tables dropped by two new rules (age bands repeat: two grids side by side; one sum insured heading several columns), which removes HDFC ERGO Equicover p.40 (its rows were interleaved) | `results/b5_premiums.json`; `data/premiums/` |
| N-B7-1 | Claim-understander benchmark: 200 synthetic cases, 600 images, 87 letters with injected wrongful deductions | `results/b7_benchmark.json` |
| N-B7-2 | Bill readers, payable exact of 600 (clean/scan/poor): OCR+rules 204 (71/52/81); OCR+Haiku 5.5 350; OCR+Flash-Lite 345; Haiku 5.5 vision 462; **Flash-Lite vision 471** (163/162/146); Sonnet 5.5 vision, poor only, 161/200. Primary (poor, all lines found, McNemar, BH): every LLM arm beats OCR+rules (p_BH 1.3e-13 to 0.045). $2.90 Excluding the 27 ambulance-ambiguous cases (owner decision 27 Nov; 519 readings an arm): OCR+rules 190 (67/50/73); OCR+Haiku 5.5 311; OCR+Flash-Lite 306; Haiku 5.5 vision 402; **Flash-Lite vision 408** (140/139/129); Sonnet 5.5 vision 139/173; primary still significant for every arm (p_BH 1.3e-11 to 0.037) | `results/b7_readers_v2.json`; `results/b7_readers_v2_excl_ambulance.json`; `reports/B7_readers.md` |
| N-B7-3 | OCR joins words on scans ("CBCwithESR"), so the head classifier files 454 found lines as "other": OCR arms' head accuracy 0.98 clean v. 0.87-0.90 scan; vision arms 0.99. **Superseded in part (27 Nov):** the head failure is real, but it was not what cost the payouts; fixing heads alone moved payable exact by 2 of 600 (see N-B7-4) | `reports/B7_readers.md` |
| N-B7-4 | B7 stored readings re-scored after three OCR word-join fixes (heads, IRDAI matcher in the audit, glued "GROSSTOTAL"), **post hoc, written from B7 failures**: payable exact of 600, OCR+rules **444** (157/157/130; was 204), OCR+Haiku 5.5 476 (was 350), OCR+Flash-Lite 472 (was 345), Flash-Lite vision 471 (unchanged); OCR head accuracy on scans 0.871 to 0.984; OCR+rules wrongful-deduction precision 0.74 to 0.66. No re-reading, $0 | `results/b7_rescore_after_wordjoin_all.json`; `reports/B7_readers.md` addendum |
| N-A4-IMG | A4 image path with the new default reader (Flash-Lite on the image), first 20 test cases C061-C080 per quality, no confirmation step: payout exact clean **16/20** [0.58, 0.92], scan **16/20** [0.58, 0.92], poor **14/20** [0.48, 0.85] (OCR+rules on 11 Nov: 5 / 3 / 4; OCR+rules with the word-join fixes 16 / 16 / 11, `results/a4_claims_eval_ocr_wordjoin.json`); the same 4 bills fail on clean and scan for both readers with every line found; 13 of the 14 Flash-Lite misses reconciled. 60 calls, $0.0164 (cap `B7_readers`); runtime about $0.00029 a bill | `results/a4_claims_eval_vision.json`; `reports/A4_claim_understander.md` 5.5 |
| N-B7-5 | **B7 line-item extraction F1 per reader** (F1 everywhere, 28 Nov; from the stored readings, `runs/b7/SHA256SUMS` checked, $0; a line matches when the head is the same and the amount within Rs 1, one to one; micro over lines; 95% bootstrap over bills, 1,000). Strict rule, current heads (beside N-B7-4 payable exact): OCR+rules **0.940** [0.935, 0.945] (TP 14,515, FP 912, FN 941; payable 444/600), OCR+Haiku 5.5 0.946 [0.941, 0.951] (476), OCR+Flash-Lite 0.946 [0.941, 0.951] (472), Haiku 5.5 vision 0.936 [0.928, 0.943] (462), **Flash-Lite vision 0.942** [0.935, 0.949] (TP 14,554, FP 877, FN 902; 471), Sonnet 5.5 vision (poor only) 0.951 [0.945, 0.957] (161/200). Stored heads (beside N-B7-2): OCR+rules 0.887, OCR+LLM 0.918-0.919, vision unchanged. The strict rule caps even the true lines at 0.956 (the generator files most non-payable items as "other"); with heads compared on payable lines only, current: OCR+rules 0.979, OCR+LLM 0.985-0.986, Haiku vision 0.978, Flash-Lite vision 0.984, Sonnet 0.992. Synthetic bills | `results/b7_line_f1.json`; `reports/B7_readers.md` addendum 28 Nov; `python scripts/score_f1.py b7` |
| N-B7-6 | **B7 wrongful-deduction F1 per reader**, end to end, letters v2 (beside the precision in N-B7-2 / N-B7-4; bill bootstrap, 1,000). Stored: OCR+rules 0.598 [0.496, 0.694] (TP 104, FP 37, FN 103), OCR+Haiku 0.644, OCR+Flash-Lite 0.640, Haiku vision 0.700, **Flash-Lite vision 0.723** [0.635, 0.801] (128 / 21 / 77), Sonnet (poor) 0.759 [0.681, 0.826]. Current word-join heads: OCR+rules 0.600 [0.510, 0.693] (114 / 59 / 93), OCR+Haiku 0.659, OCR+Flash-Lite 0.655, vision unchanged. Counts equal both published files, reproduced on the `8a87c21` tree; **today's engine raises more false flags on letters v2** (Flash-Lite vision FP 78, not 21; 20 on the true lines), because the letters were priced by the 16 Nov engine: re-price letters v2 before any new end-to-end B7 score | `results/b7_wrongful_f1.json` (record), `results/b7_wrongful_f1_today.json` (today's code, not a result); `python scripts/score_f1.py b7wrongful` |
| N-B4-L | LifeSpec field precision, 50 fixed-seed fields: **43/50 = 0.86 [0.74, 0.93]** as measured (4 Section 45 clauses read as revival periods, 1 bracketed free-look figure, 1 "Not Applicable" loan, 1 monthly-only grace); fixed after, not re-measured independently. Agent-judged. **Superseded 28 Nov for the current parser by N-B4-L2** (all fields of the same 49 documents, on the specs after the fixes); kept as the measurement of the pre-fix specs | `results/life_field_sample.json` |
| N-B4-L2 | **LifeSpec precision, recall and F1**, every field of the 49 documents of the N-B4-L sample judged against the PDF (page and quote; 511 cells, current specs, parser of `117f2fd`): **P 315/343 = 0.918** [0.885, 0.947], **R 315/442 = 0.713** [0.676, 0.754], **F1 0.803** [0.771, 0.834] (micro over 14 fields; document bootstrap, 1,000); macro 0.781 [0.748, 0.816] (14 fields). Weakest: surrender after F1 0.18 (27 of 30 stated values missed), grace 0.54, revival 0.54, fund management charge 0.40. One regression from `117f2fd`: sample item 12's grace period, right at 30 before, now 15. **Agent-judged** (Claude subagent), not a person | `results/lifespec_recall_sample.json`, `results/lifespec_f1.json`; `reports/B4_lifespec.md`; `python scripts/lifespec_recall_sample.py`, `python scripts/score_f1.py lifespec` |
| N-B8-4 | Counterfactual contamination (pre-registered): published − rewritten accuracy, Haiku 5.5 +0.007 [−0.007, +0.022], Haiku 4.5 +0.015 [−0.010, +0.043], Gemini 2.5 Flash-Lite +0.015 [−0.027, +0.058]; none significant after BH. Fewer discordant pairs than planned (2–10%), so power was low | 196 pairs, 124 awards; $0.81 | `results/b8_counterfactual.json`; `reports/B8_counterfactual.md` |
| N-B8-5 | Exchangeability replication, SmolLM3-3B-Base: canonical − control excess +0.303, t = +1.66, **p = 0.102** (n = 56; pre-registered secondary without duplicates p = 0.103, n = 51). Null; R3's Qwen2.5-3B result (p = 0.0105) is reported as one family's | `results/exchangeability__HuggingFaceTB-SmolLM3-3B-Base.json`, `results/b8_replication_secondary.json` |
| N-B9-1 | **Superseded 28 Nov by N-B9-2 (now public, ID numbers masked).** **Award corpus uploaded to Hugging Face, private** (27 Nov; L4, L5): `dakshchpra12/bima-sahayak-ombudsman-awards`, revision `a30e564`, 15,305 rows, 8 package files, every hash equal to `results/b9_package.json`. Not public: no licence statement yet | — | `results/b9_upload.json`; `docs/AWARD_CORPUS_DATASHEET.md` |
| N-B9-2 | **Award corpus public on Hugging Face** (28 Nov; L4, L5; licence "No licence granted; research use only"): <https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards>, revision `8f55e58` (history squashed to one commit; the unmasked private revisions and their LFS files deleted). 15,305 rows; Aadhaar-shaped groups masked 37 (24 records), PAN-shaped 8 (7 records); phones, addresses and emails kept (owner). Every hash equals `results/b9_package.json`; a logged-out request got 200 for the page, the API and all 9 files | — | `results/b9_upload.json`; `docs/AWARD_CORPUS_DATASHEET.md` |
| N-B8-1 | B2 time split: allowed rate 63% (fit) → 15% (test years); raw models at or below majority | `results/b8_b2_time_split.json` |
| N-GPU | GPU hours measured: 15.49 (9.30 before November + 6.19 B2 v3) + B6 classifiers **3.00** (10 runs, 180 min) + R3 ≈ 0.65 = **≈ 19.1 h**, plus the B8 replication. Not in this total: the B6 retrain (5 seeds, 151 GPU minutes, N-B6-14) and the voice LoRA (41 + 20 min training, about 2 min test decode, `reports/A1_voice_adapt.md`, Cost and compute) | `results/b6_models_silver_dev.json`; `docs/REPRODUCIBILITY.md` |

### R6 silver PolicySpecs and the spec product-line check (18 Nov)

`results/r6_compare.json`, `BIMA_DATA_ROOT=<data checkout> python scripts/run_r6_compare.py` (no API; rule
`docs/R6_SCORING.md`). Intervals: policy-cluster bootstrap, 10,000 resamples. **Provisional until the owner's
review (C1)**; the final rows come from `python scripts/import_r6_review.py tools/r6/r6_review_<name>.csv`.

| ID | Number | n / interval | File |
|---|---|---|---|
| N-R6-1 | Annotators: A Claude (owner's Cowork session) filled 240/375, anchored 203; B Gemini 2.5 Flash ($0.38) filled 276/375, anchored 195 | 25 policies | `tools/r6/annotator_{a,b}.json` |
| N-R6-2 | Agreement before review, **hosp21** (without the 4 non-hospitalisation policies): cell agreement **0.648 [0.568, 0.714]** strict (U) / **0.708 [0.638, 0.768]** with unquoted "none" accepted (N); value agreement 0.573 [0.480, 0.652] / 0.646 [0.563, 0.718] | 315 cells, 21 policies | `results/r6_compare.json` → `agreement` |
| N-R6-3 | Same, all 25: cell 0.624 [0.555, 0.683] / 0.685 [0.624, 0.741]; hosp19: 0.646 [0.561, 0.719] / 0.712 [0.635, 0.779] | 375 / 285 cells | same |
| N-R6-4 | **Superseded** by N-R6-8b and N-R6-10 (scored against the silver after the owner's C1 review). Parser v. pre-review silver, hosp21: precision **0.788 [0.726, 0.845]** (U, n 99) / **0.822 [0.769, 0.874]** (N, n 118); recall **0.524 [0.430, 0.614]** (n 149) / **0.577 [0.491, 0.665]** (n 168). Per family (N): v. Claude P 0.744, R 0.552; v. Gemini P 0.782, R 0.562 | hosp21 | same → `parser` |
| N-R6-5 | C1 review page: 161 items (141 undecided cells, 30 of them optional; 20 agreed cells for the audit) | — | `tools/r6/review.html` |
| N-SPEC-1 | Of 130 parsed specs, **110** are standalone hospitalisation products; 8 not hospitalisation (4 PA, 3 out-patient, 1 drone), 8 add-ons, 3 narrow in-patient (2 surrogacy, PM-JAY), 1 home-and-health package. Agent-judged. Owner decision L6 (27 Nov): V1 restated on the 110 (V1-1b, V1-5b, V1-7c to V1-9b, W4-1b); the 8 not hospitalisation leave the demo library; add-ons shown as riders | 130 specs | `results/spec_product_lines.json`; `python scripts/check_spec_product_lines.py` |

### A1 advisor, explainer and voice (step 5, 28 Nov; synthetic; `results/a1_eval.json`, `python scripts/eval_a1_step5.py score`)

Pre-registered in `reports/A1_eval_prereg.md` (`3f300f9`) after the sets were committed (`1315fbc`, `17a81f6`). Report: `reports/A1_advisor.md` section 3. Post hoc rows say so.

| ID | Number | n / interval | Notes |
|---|---|---|---|
| N-A1-1 | **Orchestrator decision: neither Haiku 5.5 nor Sonnet 5.5 passes P1-P10; the template path stays the default.** Haiku fails P5 (final reply describes the report 7/50), P7 (scenario 104/150), P8 (abstention F1 0.703); Sonnet fails P4 (task success 44/50), P5 (27/50), P7 (113/150), P8 (0.739), P9 (consistency 312/350) | 50 dialogues; 350 × 3 | P7/P8 fail mostly on declines that quote a policy figure (see N-A1-7) |
| N-A1-2 | **Shortlist v. independent script (100 profiles):** basket out-of-pocket within ₹1 **100/100**; not-eligible set 78/100; ordered list 0/100 as pre-registered, **100/100** on the common set with a case-folded name tie-break | Wilson [0.963, 1.0] / [0.689, 0.850] / [0, 0.037] | all 74 differing pairs explained: 44 independent wrong (adult ages applied to children), 22 product wrong (age 0 v. a 91-day minimum excluded), 8 spec ambiguity (maternity wait, no planned date) |
| N-A1-3 | **Eligibility filter as a "not eligible" detector:** P 0.983, R 0.967, **F1 0.975** (TP 1,273, FP 22, FN 44) v. the independent script; **F1 0.991** [0.975, 1.0] (FN 0) v. the adjudicated truth | 11,000 pairs, bootstrap over 100 profiles; F1 [0.952, 0.987] | three-state agreement 10,926/11,000 |
| N-A1-4 | **Dialogue slot accuracy:** template **0.659** (110/167), Haiku 5.5 **0.970** (162/167), Sonnet 5.5 **0.964** (161/167); task success 16/50, 45/50, 44/50 | Wilson [0.584, 0.726], [0.932, 0.987], [0.924, 0.983] | 25 English, 25 Hindi/Hinglish; post hoc, members on ages only: task success 19/50, 48/50, 49/50 |
| N-A1-5 | **Intent routing** in dialogues: micro **F1 1.0** (explain 11/11, profile 151/151); explainer questions routed to the advisor **44/350 (12.6%)** ("buy", "pregnancy") | 162 turns / 350 | same on every arm (decided before the model) |
| N-A1-6 | **Explainer answer accuracy, field + Hindi:** template **0.740** (185/250), Haiku 5.5 **0.975** (731/750), Sonnet 5.5 **0.979** (734/750) | [0.682, 0.790], [0.961, 0.984], [0.966, 0.987] | gold = the parse's figure (measures the explainer given the parse) |
| N-A1-7 | **Abstention F1** (positive = abstain; 50 unanswerable × samples v. 300 others): template 0.712, Haiku 0.703 (TP 136, FP 101, FN 14), Sonnet 0.739 (TP 133, FP 77, FN 17). **Post hoc**, scenario questions out of the negatives: Haiku **0.925** [0.869, 0.967], Sonnet **0.917** [0.863, 0.960] | bootstrap over questions | 93 of Haiku's 101 false alarms are scenario declines |
| N-A1-8 | **Scenario questions** (expected: ask for inputs, no payout figure): template 19/50, Haiku 104/150, Sonnet 113/150; post hoc (a policy figure quoted while declining is not a payout) 142/150 and 145/150 | Wilson in file | |
| N-A1-9 | **Consistency over 3 samples** (correctness): Haiku **0.906** (317/350), Sonnet 0.891 (312/350); same figures stated 0.626 / 0.749 | [0.871, 0.932] / [0.855, 0.920] | |
| N-A1-10 | **Citation accuracy** (template answer, shown on every arm): **0.281** (64/228) | [0.226, 0.342] | a cited page is one of the field's evidence pages |
| N-A1-11 | **Violation rate before the lock** (independent checker, no LLM): any type Haiku **4.4%** (53/1,212), Sonnet **3.6%** (43/1,198); largest: Haiku clause 2.1%, language 1.3%; Sonnet period 1.5%, amount 0.9%, clause 0.9%; UIN and advice 0 | [3.4, 5.7]% / [2.7, 4.8]% | first attempts, dialogues + explainer |
| N-A1-12 | **The lock as a detector, natural first attempts:** micro P 0.174, R 0.714, **F1 0.280** [0.227, 0.328] (TP 70, FP 332, FN 28); macro 0.373 (amount, clause, language, period). 332 false alarms are figures in clause quotes the model was shown; 10 misses are Hindi section words (धारा, खंड) the lock does not read | 2,410 replies | regeneration on 17% of explainer turns; returned replies 2,424/2,424 pass |
| N-A1-13 | **The lock on planted faults:** **960/960** caught, 0 false alarms (F1 1.0 for each of 8 types) | 120 clean replies × 8 | clear faults only: an upper bound on recall |
| N-A1-14 | **Cost per turn:** Haiku 5.5 **$0.0007**, Sonnet 5.5 **$0.012-0.015**; step 5 spent **$16.87** (5,049 calls) of `A1_advisor` | ledger | projection $18.20 |
| N-A1-15 | **Voice, official re-score (28 Nov, current code, offline):** transcript leads to the script's answer on all 130 policies: Sarvam saaras:v4 **28/30** (English 14/15, Hindi 14/15), Whisper large-v3 24/30 | Wilson [0.79, 0.98] / [0.63, 0.90] | `reports/A1_voice.md`; `python scripts/eval_a1_voice.py`; supersedes 24/30 and 20/30 (26 Nov, before number words were read as digits) |

### Hand checks C1, C2, C3, C4, C7 (record page; re-imported 27 Nov)

Provenance for every row (owner's statement, 26 Nov 2026, lead prompt L2): "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." Source: the record page "Bima Sahayak Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`), exports in `tools/` (`0b2dc0f`, `tools/AMEY_EXPORT_NOTE.md`). C3 and C4: two people (Daksh, Amey); C1, C2, C7: one (Daksh). **Minutes were not recorded** (no row reports a time). The hub-based import of `387f786` is superseded (rows in the table below; its files are in git at `387f786`).

| ID | Number | n / interval | File |
|---|---|---|---|
| N-R6-6b | C1 audit: agreed annotator values not confirmed by the review **2 / 20 = 0.10** (`p01:co_pay_condition`, `p17:proportionate_deduction`) | Wilson [0.028, 0.301] | `results/r6_review.json` → `audit`; `reports/R6_review.md` |
| N-R6-7b | Silver after review: **265 values, 110 "not stated", 0 undecided**; every cell in `results/r6_silver_reviewed.csv` | 375 cells | same |
| N-R6-8b | **Parser v. silver after review, hosp21: precision 0.741 [0.656, 0.818] (n 170), recall 0.514 [0.441, 0.585] (n 245)**; all25 P 0.728 [0.646, 0.800], R 0.506 [0.435, 0.572]; hosp19 P 0.764 [0.689, 0.831], R 0.539 [0.477, 0.606]. Weakest (hosp21): ICU recall 1/13, exempt heads 0/14, proportionate deduction recall 4/19, room limit P 3/13 | policy-cluster bootstrap; per field Wilson | same → `sets`; `python scripts/import_r6_review.py tools/r6/r6_review_Daksh.csv` |
| N-R6-9b | Annotators (models) v. silver after review, hosp21: A (Claude) P 0.937, R 0.845; B (Gemini) P 0.900, R 0.771 | same | same |
| N-R6-10 | **F1 v. silver after review** (F1 everywhere, 28 Nov; from counts; micro over the 15 fields, macro over the 15, all with >= 5 silver values), hosp21: **parser 0.607** [0.542, 0.670] (TP 126, FP 44, FN 119; macro 0.563), **A (Claude) 0.888** [0.860, 0.915] (207 / 14 / 38; macro 0.874), **B (Gemini) 0.831** [0.761, 0.886] (189 / 21 / 56; macro 0.825). all25: parser 0.597, A 0.873, B 0.798; hosp19: parser 0.632, A 0.887, B 0.848. Weakest parser fields (hosp21): exempt heads 0.000 (0/0/14), ICU 0.133, room limit 0.240, proportionate deduction 0.333. The lead prompt's "about 0.91 / 0.83 / 0.62" came from the superseded hub P/R (N-R6-8, N-R6-9) | policy bootstrap, 1,000; per field in `reports/R6_review.md` | `results/r6_review.json` → `sets.*.*.f1`; `python scripts/import_r6_review.py tools/r6/r6_review_Daksh.csv` |
| N-C3-1b | **Engine v. hand calculation, two people: Daksh 40 / 40, Amey 40 / 40 within Rs 1**; the two agree with each other on 40 / 40 (repudiated or not: 40 / 40). No disagreement to settle; 5 claims carry a judgement note (gallstones as "calculus", ICU limit as the eligible rate), listed for the two to confirm. Four claims (00093, 00199, 00214, 00626) are flagged as an **ambulance-rule ambiguity** (owner, 27 Nov: flagged, not re-keyed): under L8b (`lead/engine`) their engine payable would change; both people kept the ambulance line as payable, as the frozen key does. **Without them: each 36 / 36** (Wilson [0.904, 1.0]) | each Wilson [0.912, 1.0] (all 40, frozen key) | `results/b3_handcalc.json`; `reports/B3_handcalc.md`; `python scripts/import_handcalc.py tools/handcalc/results_daksh.csv tools/handcalc/results_amey.csv` |
| N-C2-1 | **A2 "My policy" v. hand check: 30 / 30 within Rs 1** (10 users x 3 room rates), 30 / 30 with the independent calculator; four differences of 4-5 paise (U12, U24) | Wilson [0.886, 1.0] | `results/a2_handcheck.json`; `reports/A2_handcheck.md`; `python scripts/import_c2_handcheck.py tools/handcheck_a2/results_daksh.csv` |
| N-C7-1 | **A5: 30 delivered model letters read: 16 fine, 8 wrong argument, 6 wrong fact** (all passed the fact lock). Haiku 3/2/5, Sonnet 7/2/1, Opus 6/4/0 | fine 16/30 [0.361, 0.698] | `results/c7_letter_review.json`; `reports/A5_letter_review.md` |
| N-C7-2 | Recurring faults (owner's notes): 10% co-pay share called "unexplained" **8 / 30**; product's engine figure called the insurer's **6 / 30** | 30 | same |
| N-C7-3 | **Lock rejections in the 450 first drafts: 1 real error, 14 the lock's mistakes** (session's own reading had been 2 v. 13; the owner differs on R03, "clause 13(1)(b) of the Insurance Ombudsman Rules", now read as a rule). Real first-draft errors: Haiku 1/150, Sonnet 0/150, Opus 0/150 | 15 | same → `part2` |
| N-C7-4 | After the fixes, the 27 C7 letters that still have an appeal regenerated: **both faults 0 in delivered letters and 0 in first drafts** (before, same 27: co-pay 8, engine to insurer 5 by the notes); 0 lock violations; 27/27 model-delivered. Deterministic checks only; not read by a person | 27 | `results/a5_live_letters.json`; `reports/A5_live_letters.md` |
| N-A5L-1 | **Live letter model (L8(a)): Haiku 5.5 passes the pre-registered P1-P6** on 46 letters: 46/46 model-delivered, 0 fabricated first drafts [0, 0.077], 0 C7 faults, 0/22 Ombudsman letters missing a rule 14(2) item, **$0.0016 a letter** | 46 | same; `reports/A5_live_prereg.md` |
| N-A5-FL | **Fact lock as a detector, F1 from counts (new 27 Nov, F1 everywhere):** micro **F1 0.997** [0.994, 0.999] (TP 895, FP 0, FN 6; P 1.000, R 0.993), macro 0.997 [0.994, 0.999] over 9 fault types (all >= 5 positives); transposed amount and shifted date 0.986, the rest 1.000. Unit letter; FP = clean templates with any violation (0/214); bootstrap 1,000. Recall and FP unchanged from the stored run | 107 letters x 9 types + 214 clean | `results/factlock_eval.json` `f1`; `python scripts/eval_factlock.py --letters 120` |
| N-A5-CN | **Claim number read from the settlement letter (synthetic):** TP 174, FP 0, FN 0; **F1 1.000** (micro, one class), bootstrap [1.000, 1.000], Wilson P and R [0.978, 1.000]; 0/173 false reads [0, 0.022]. One generator's format plus 3 hand-written letters | 347 letters | `results/a5_claim_number_eval.json`; `python scripts/eval_claim_number.py` |
| N-A5-WIN | Win chance on the worked example (a demo value, not a measurement): **0.318**; same model with one non-merits input changed: 0.263 (year 2026), 0.318 (no sum insured), 0.476 (text 8x longer) | 1 | `/api/claim/appeal` `model_estimates.win_chance`; `reports/A5_appeal.md` 6.3 |
| N-A5-ENT | Entailment readings precomputed for the offerable precedents: 458 of 460 offerable awards read (2 skipped), 5,954 pairs, endpoint agreement 24/24; **338 of the 458 in the model's A3 training split** (59 dev, 23 test); room-rent proportionate read as in issue (CONTRADICTED) in **1 of 458**, non-payable items in 2; the worked example's 3 offered awards all NOT_MENTIONED | 460 awards x 13 grounds | `data/precedents/entailment.json`; `python scripts/build_precedent_entailment.py` |
| N-B6-5 | **Superseded 27 Nov (one-reader hub set; see N-C4-3).** Human labels (300 clauses; 102 dev, 198 test): prevalence undefined term 16%, ambiguous 6%, not a clause 4.7%, discretionary 4%, hidden limitation 2.7%, conflicting 0 | 300 | `results/b6_gold.json`; `data/benchmarks/b6/gold.json` |
| N-B6-6 | **Superseded 27 Nov (one-reader hub set; see N-B6-8).** B6 classifier on the human test set (mean of 5 seeds, 0.50): macro-F1 0.368 over the 4 flags with test positives; Claude pre-labels 0.399, Gemini 0.280. Per flag F1: discretionary 0.71, undefined term 0.47, hidden limitation 0.18, ambiguous 0.11 | 198 test clauses | `results/b6_gold_scores.json`; `python scripts/score_b6_on_gold.py` |
| N-B6-7 | **Superseded 27 Nov (see N-B6-12).** No flag reaches 0.80 precision on the human dev set (with >= 10 predictions): no display threshold; per docs/TERM_FLAGS.md flags show only as "possible" | 102 dev | same |

### C4 and B6 on two annotators (27 Nov, `reports/B6_dicey_terms.md`)

Labels by Daksh and Amey, each by hand (owner's statement, L2), from the record page (L3). Gold is the
**interim** rule pre-registered before computing: per flag, the clauses both agree on; a disagreement
excludes the clause for that flag; either person's "not a clause" excludes it. Replace with the
adjudicated labels when they exist (`python scripts/run_b6_human_eval.py`). Intervals: document-cluster
bootstrap (87 documents, 10,000 resamples) unless Wilson is named.

| ID | Number | n / interval | File |
|---|---|---|---|
| N-C4-1 | **Kappa, Daksh v. Amey (all 300): ambiguous 0.888, discretionary 0.774, undefined term 0.748, hidden limitation 0.488, not a clause 0.893; conflicting 0.0 (one positive)** | [0.763, 0.977], [0.500, 0.944], [0.593, 0.872], [0.148, 0.743], [0.764, 0.976]; dev and test in the report | `results/b6_gold.json` |
| N-C4-2 | 30 of 300 clauses differ on at least one flag (undefined term 13, hidden limitation 8, discretionary 5, not a clause 5, ambiguous 4, conflicting 1): the adjudication list | 300 | `tools/term_review/adjudication_queue.csv` |
| N-C4-3 | Interim gold, test set (183 clauses after 15 not-a-clause): positives undefined term 13, ambiguous 6, discretionary 5, hidden limitation 3, conflicting 0; all 300: 22, 17, 9, 4, 0 | 198 / 300 | `data/benchmarks/b6/gold.json` |
| N-C4-4 | All 11 human clauses with "directly or indirectly" are `ambiguous` for both people (11 of the 17 ambiguous positives); pre-labels mark 6 (Claude) and 4 (Gemini): systematic by the pre-registered rule, so the guideline was fixed and the silver relabelled | 11 clauses | report R3 |
| N-C4-5 | **Positive agreement (F1 of Amey against Daksh), all 300:** ambiguous 0.895 (17/0/4), discretionary 0.783 (9/3/2), undefined term 0.772 (22/5/8), hidden limitation 0.500 (4/1/7), not a clause 0.902 (23/4/1) | clause bootstrap (1,000): [0.769, 0.978], [0.546, 0.938], [0.625, 0.879], [0.154, 0.750], [0.800, 0.971] | `results/b6_gold.json` → `positive_agreement` |
| N-B6-8 | **B6 classifier, retrained (shipped), human test set, 0.50: owner macro-F1 0.359, weighted 0.324, micro 0.292** (flags with >= 5 positives: ambiguous, discretionary, undefined term; hidden limitation (3) and conflicting (0) listed separately); pre-registered macro 0.302 [0.167, 0.425] (doc-cluster), micro 0.276, over the 4 flags with positives. **Old macro 0.368 (superseded labels) beside it, not comparable** | 183 clauses; [0.211, 0.475], [0.227, 0.440], [0.190, 0.385] (clause bootstrap, 1,000) | `results/b6_gold_scores.json` → `item1.primary/test`; `python scripts/score_b6_on_gold.py` |
| N-B6-9 | Same, per flag (TP/FP/FN, P, R, F1): ambiguous 4/24/2, 0.14, 0.67, **0.24** [0.06, 0.43]; discretionary 4/5/1, 0.44, 0.80, **0.57** [0.18, 0.83]; undefined term 12/64/1, 0.16, 0.92, **0.27** [0.15, 0.39]; hidden limitation 1/11/2, 0.08, 0.33, **0.13** [0.00, 0.40] | 183 clauses | same |
| N-B6-10 | First training (silver v1) on the same test set: owner macro 0.362, weighted 0.327, micro 0.294; pre-registered macro 0.307. Retraining on the relabelled silver (item 3) moved ambiguous F1 0.14 → 0.24 (test), 0.15 → 0.37 (all 300) and discretionary 0.67 → 0.57; averages unchanged within noise | 183 / 272 clauses | same |
| N-B6-11 | **Baselines, human test set, owner macro / micro:** Sonnet 5.5 zero-shot **0.397** / 0.326 ($0.264, 198 calls); Claude Haiku 5.5 pre-labels 0.354 / 0.286; Gemini Flash-Lite pre-labels 0.318 / 0.233. Rule detectors (own flag only): D1 undefined term F1 0.18 (9/79/4); D2 discretionary 0.33 (1/0/4, P 1.00, R 0.20); D3 conflicting 0/21/0 (no positives); D4 hidden limitation 0.00 (0/6/3). No arm is distinguishable from another | 183 clauses; intervals in the report | same; `results/b6_zeroshot_sonnet55.jsonl`, `results/b6_rule_baselines.json` |
| N-B6-12 | **Thresholds by 5-fold CV grouped by document over all labelled clauses: no flag reaches 0.80 precision with >= 10 clauses above any threshold in any fold, nor on all 300. No flag supported; every flag is "possible" and provisional in A3.** Best precision with >= 10 above (descriptive): ambiguous 0.52, discretionary 0.64, undefined term 0.20, hidden limitation 0.20 | 259-268 clauses per flag | same → `item2`; `configs/term_flags.json` |
| N-B6-13 | Classifier on silver-dev (two models' agreement, not people), mean of seeds, 0.50: first training owner macro 0.830, micro 0.854; retrained 0.840 / 0.859 (per-seed mean 0.827, sd 0.006). **A3 until 27 Nov used silver-dev thresholds** (ambiguous 0.63, others 0.50): on silver-dev macro 0.830 / micro 0.855 (in-sample), **on the human test set 0.341 / 0.284** | 1,311 silver-dev clauses; 183 human | same → `silver_dev`; `results/b6_models_v2.json` |
| N-B6-14 | Guideline check: 11 / 11 phrase clauses ambiguous for both people; retrained once (5 seeds, 151 GPU minutes) | — | report R3, R3b |

### Track A product evaluations, November (A0, A2, A4, A5, A1, A3, A7)

Added 28 Nov (B10 records refresh) from the Track A reports, which had these numbers but no
HEADLINE rows. Synthetic users, bills, letters and illustrations throughout; "checked by code"
means a second calculator or Excel, not a person. Wilson 95% intervals unless stated; where the
report gives none, "computed here" (28 Nov, from the counts in the row). Rows that later re-runs
replace say so and are kept.

| ID | Number | n / interval | File |
|---|---|---|---|
| N-A0-1 | **Engine reads each policy's own exclusions** (A0, 11 Nov): no headline number moved when it was switched on (every experiment spec has an empty exclusion list; fixtures unchanged; coverage 133/133 identical); measured, not applied then: 24 of 35 coverage scores would fall 4.00–8.33 points via the basket's maternity claim (Excl18). **Applied 16 Nov by the owner's decision: see V1-7b** | 133 specs; 35 scored | `reports/A0_engine_fixes.md` §4–5; `python -m pytest tests/test_engine_exclusions.py` |
| N-A0-2 | Metamorphic relations 9 → 13; 10 with a mutant test: see **G6b** (engine table) | — | `reports/A0_engine_fixes.md` §2 |
| N-A2-1 | **A2 "My policy" personal estimate, 30 synthetic users** (seed 20261111; second calculator, not a hand check): users exact **30 / 30** [0.887, 1.00], room options 90 / 90 [0.959, 1.00], schedule fields read **157 / 157** [0.976, 1.00], hospital estimates reconciled with every line read 30 / 30; four planted faults each caught (1 to 4 users mismatch). Same values on the 15 Nov run and the post-Excl02 re-run (E6, which carries the moved repudiation count). One author wrote the schedule layouts and the reader; no real schedule measured | 30 users, 90 rooms | `results/a2_personal_eval_postexcl02.json` → `summary`; `reports/A2_personal_estimate.md` §4; `python scripts/eval_a2_personal.py` |
| N-A2-2 | Hand check of A2 (C2): see **N-C2-1** (30 / 30 within Rs 1) | — | `reports/A2_handcheck.md` |
| N-A4-0 | **A4 claim understander, first untuned run (11 Nov, text reading), test set:** policy-should-pay exact **26 / 140 = 0.19** [0.13, 0.26]; bills reconciled 0 / 140; lines found 3,381 / 3,508 = 0.964 [0.957, 0.970]; wrongful deductions found 97 / 124 = 0.78 [0.70, 0.85], of those flagged truly wrongful 97 / 98. Current as the first-contact figure (the honest picture on an unseen vocabulary) | 140 cases | `reports/A4_claim_understander.md` §5.1 |
| N-A4-1 | A4 after the dev-set fixes (11 Nov, text): pays exact 140 / 140 [0.97, 1.00], wrongful found 122 / 123 = 0.992, precision 122 / 122, correct cuts flagged 0 / 451, owed exact 128 / 128. **Superseded 27 Nov by E5** (re-run after Excl02, cases redrawn) and E5-F1. The test set was scored twice (before and after fixes made on dev) | 140 | `reports/A4_claim_understander.md` §5.3 |
| N-A4-OCR | A4 from the image with OCR + rules (11 Nov; 60 images C061–C080, no confirmation step): pays exact clean **5 / 20** [0.11, 0.47], scan **3 / 20** [0.05, 0.36], poor **4 / 20** [0.08, 0.42]; 10 of 60 reconciled and still paid wrong. **Superseded as the default path 27 Nov** by N-A4-IMG (Flash-Lite on the image 16 / 16 / 14) and, for OCR + rules with the word-join fixes, 16 / 16 / 11 (N-A4-IMG, N-B7-4); OCR + rules stays the offline fallback | 20 bills per quality | `reports/A4_claim_understander.md` §5.4 |
| N-A5-1 | **A5 appeal letters, 450 model letters** (50 scenarios × Haiku 5.5, Sonnet 5.5, Opus 5.5 × 3 samples; pre-registered `reports/A5_design.md`): first drafts rejected by the lock as run 5 / 150 each; re-scored under the fixed lock Haiku 2 / 150, Sonnet 0 / 150 [0, 0.025], Opus 0 / 150. **Delivered letters with a violation, re-checked independently: 0 / 450** [0, 0.008] (computed here); figures traced to the fact sheet 12,163 / 12,163; Ombudsman letters missing a rule 14(2) item 0 / 225; wrong-rule rate 0 / 450 re-scored. $14.92 of `A4A5_claims` (pilot included). **Haiku's 2 / 150 superseded by the owner's reading N-C7-3 (1 / 150 real errors)** | 450 letters | `results/a5_letters_eval.json`; `reports/A5_appeal.md` §4; `python scripts/run_a5_letters.py --analyse` |
| N-A5-2 | A5 lock on the claim path's templates: false positives **0 / 214**, recall per injected fault 97–100% (V2 characterisation after the fixes); F1 from counts in **N-A5-FL** | 214 templates | `reports/A5_appeal.md` §4.2; `results/factlock_eval.json` |
| N-A5-3 | Product default: the **template** (offline); live model **Haiku 5.5** (L8(a)): see N-A5L-1 and N-C7-4 | — | `reports/A5_live_letters.md` |
| N-A1V-1 | **A1 voice, 30 real clips** (15 English, 15 Hindi, several speakers; a clip is right when the offline explainer gives the transcript the same answer as the script on all 130 parsed policies): Sarvam `saaras:v4` **24 / 30** [0.627, 0.905] (computed here; 3,690 / 3,900 clip × policy pairs, English 13/15, Hindi 11/15); local Whisper large-v3 20 / 30 [0.488, 0.808]. With the script's number words as digits: 28 / 30 and 23 / 30. $0.0147 (138 s). No word error rate (the script is the intended question, not a verbatim transcript). **Superseded 28 Nov by N-A1-15** (official re-score after the number-word fix; N-A1V-2 was the scratch measurement of the same) | 30 clips | `reports/A1_voice.md`; `reports/A1_voice_results.csv`; `python scripts/eval_a1_voice.py` |
| N-A1V-2 | **Superseded 28 Nov by N-A1-15** (the official, committed re-score: the same 28 / 30 and 24 / 30). **A1 voice after the number-word fix** (explainer normalises "sixty four" → 64 before clause search): Sarvam `saaras:v4` **28 / 30** [0.787, 0.982] (English 14/15, Hindi 14/15; still wrong `en_08`, `hi_10`, two acoustic misses); Whisper large-v3 24 / 30. Offline re-score of the stored transcripts, no paid call; measured by a scratch script (`reports/A1_voice.md` not rewritten), so a committed reproduction is pending | 30 clips × 130 policies | `reports/A1_advisor.md` §2 |
| N-A1V-3 | *Pointer.* **Voice adaptation** (LoRA Whisper on synthetic speech of common insurance questions, tested once on the same 30 clips; base v. adapted, Sarvam with and without number-word normalisation, WER and right-answer, by language and noise): **see N-V-1 to N-V-6** (merged 28 Nov): whisper-medium + LoRA script WER 0.191 → 0.058, 24 → 27 / 30 right, the gain all on Hindi; Sarvam + the product normaliser 28 / 30, WER 0.029, stays the product path; $4.77 of `A1_voice_adapt` | 30 clips | `reports/A1_voice_adapt.md`; `docs/VOICE_ADAPT.md` (pre-registration); `docs/MODEL_CARD_voice_adapt.md` |
| N-A1-P1 | **A1 advisor eligibility on the merged facts** (28 Nov, measured): of the 110 candidates, entry ages stated for 11, child entry age 10, sum-insured options 11, maternity cover 90, maternity wait 7; on the 100 committed synthetic profiles (seed 20261127, sha256 `d3934635…`), **94 / 100** [0.875, 0.972] (computed here) have exactly one policy meeting every condition, the rest of each list "listed, unconfirmed" (median 104 listed, 36–109); 0 before the facts were merged. Premiums: 0 of 110 candidates has a printed table | 100 profiles | `reports/A1_advisor.md` §2; `data/benchmarks/a1_profiles.json` |
| N-A1-P2 | A1 conversation pilot (development, not the step-5 evaluation; synthetic, 9 turns × 2 models): run 2 after two lock fixes **18 / 18** model replies passed the lock first time, no fallback; run 1 found both models answering a Hindi turn in English (language check added). About $0.0007 a turn (Haiku 5.5), $0.016 (Sonnet 5.5); $0.2437 over 52 calls | 18 replies | `results/a1_turn_pilot.json`, `results/a1_turn_pilot_v2.json`; `reports/A1_advisor.md` §2 |
| N-A1-S5 | *Pointer (was a placeholder).* **A1 step-5 evaluations: see N-A1-1 to N-A1-15** (`lead/a1-evals`, merged 28 Nov; pre-registered `reports/A1_eval_prereg.md`). In short: neither orchestrator passes P1-P10, so the template path stays the default (N-A1-1); shortlist out-of-pocket 100/100 v. the independent script (N-A1-2); eligibility "not eligible" F1 0.975 (N-A1-3); slot accuracy template 0.659, Haiku 0.970, Sonnet 0.964 (N-A1-4); routing F1 1.0 (N-A1-5); explainer accuracy 0.740 / 0.975 / 0.979 (N-A1-6); lock as a detector on natural first attempts F1 0.280, on planted faults 960/960 (N-A1-12, N-A1-13); $16.87 (N-A1-14) | — | `results/a1_eval.json`; `reports/A1_advisor.md` §3 |
| N-A3T-1 | **A3 Terms to watch, market comparison** (deterministic; flag when worse than >= 75% of the policies that state the term; `docs/TERM_FLAGS.md` §1, fixed 16 Nov before any flag was computed): **18 of 123** in-patient indemnity policies carry at least one market flag [0.095, 0.219] (computed here), 27 flags in all. Re-computed 28 Nov on `7afcaec` (`bima.terms.market`): same 18 as 16 Nov. The comparison population is still the 123 of `docs/TERM_FLAGS.md`, **not restated on the 110** of L6 (open) | 123 policies | `src/bima/terms/market.py` (`default_market()`); `tests/test_terms_market.py` |
| N-A3T-2 | A3 dicey-wording flags (B6 retrained model, mean of 5 seeds, human-CV thresholds, N-B6-12): **0 clauses shown as a flag**; shown as "possible" (probability >= 0.50): ambiguous 3,236, discretionary 1,035, undefined term 6,320, hidden limitation 960 clause occurrences across the library; every kind provisional. Until 27 Nov the screen used silver-dev thresholds (N-B6-13) | library clauses | `data/term_flags/library.json` → `counts`; `python scripts/build_term_flags.py` |
| N-A7-1 | **A7 ULIP true cost: IRR v. Excel `IRR()`** **14 / 14** within 1e-7 (max difference 5.7e-13); demo IRRs 5.70% (8% scenario; Excel 5.6967%) and 1.77% (4%; Excel 1.7663%), the term-plus-index-fund alternative ₹18,04,596 (Excel 18,04,595.75). Checked by code (Excel over COM), not by hand | 14 cash-flow sets | `tests/data/ulip_irr_excel.json`; `tests/test_demo_ulip.py`; `reports/A7_ulip.md` |
| N-A7-2 | A7 illustration parser round trip, **synthetic** (Annexure 1 Part A and Annexure 6 layouts): **126 / 126** illustrations exact [0.97, 1.00], 4,050 / 4,050 rows; IRR unchanged by parsing 126 / 126; printed net yield >= computed IRR on 108 / 108 synthetic ULIPs (gap 0.01–4.53 points, median 0.19). Real benefit illustrations obtained: **0**, so nothing is measured on a real insurer's PDF | 126 | `results/a7_ulip_eval.json`; `python scripts/eval_a7_ulip.py` |
| N-A7-3 | A7 LifeSpec extract for the laptop: 821 documents, 550 UINs (528 on IRDAI's list), 506 linked; fund management charge stated in 185; free look under 30 days in 389 of 721 (shown "not checked", not raised) | 821 documents | `results/a7_ulip_eval.json` → `lifespec` |

### A6 My policies (Track A, 28 Nov): `reports/A6_my_policies.md`

Synthetic households, schedules and bills; real parsed wordings for library policies. New rows; no earlier number moves.

| ID | Number | n / interval | File |
|---|---|---|---|
| N-A6-1 | **100 / 100 synthetic households exact** against an independent calculator (every claim's bill and you-pay range, expected cost a year, floater drawdown, gaps, overlaps, renewals, premium total, life cover); **411 / 411 basket claims**. Checked by code, not by hand; six planted mutants each caught (2 to 64 households flagged) | households Wilson [0.963, 1.0]; claims [0.991, 1.0] | `results/a6_portfolio_eval.json`; `python scripts/eval_a6_portfolio.py` |
| N-A6-2 | Upload reader on its own three layouts (synthetic): health F1 **1.00** (TP 116, FP 0, FN 0), life F1 **1.00** (231, 0, 0), micro; on a wording the patterns were not written for: health **0.36** [0.26, 0.43] (8, 0, 29), life **0.46** [0.40, 0.50] (22, 0, 52), precision 1.00 | 30 + 30 + 10 + 10 schedules; bootstrap over schedules, 1,000 | `results/a6_reader_eval.json`; `python scripts/eval_a6_reader.py` |

### A1 voice: speech to text and adaptation on synthetic speech (28 Nov)

`reports/A1_voice_adapt.md`; `python scripts/eval_voice_adapt.py` (scoring; the one test decode was `--decode`).
Same 30 real clips (15 en, 15 hi), never trained or tuned on. M1 = transcript gives the script's answer on all
130 parsed policies. "Norm." = the product's number-word normaliser (`bima.assistant.numwords`) on script and
transcript. Script WER: the reference is the read script, not a verbatim transcript (~5% paraphrased).

| ID | Number | n / interval | File |
|---|---|---|---|
| N-V-1 | **Sarvam saaras:v4 + norm.: 28/30** right on every policy; script WER **0.029** (raw: 24/30, 0.064) | Wilson [0.79, 0.98]; WER [0.009, 0.053] | `reports/A1_voice_adapt_summary.json` |
| N-V-2 | **Domain adaptation on synthetic speech of common insurance questions** (whisper-medium + LoRA enc+dec, 2,109 template questions, 3.53 h of Sarvam bulbul speech, $4.77): script WER **0.191 → 0.058**, paired difference **−0.133 [−0.207, −0.067]**; M1 24/30 → 27/30 (McNemar 3 v. 0, p = 0.25, n.s.). Pre-registered verdict: helps | 30 clips | same |
| N-V-3 | The gain is Hindi: Hindi script WER 0.348 → 0.071, Hindi M1 11/15 → 14/15; English 13/15 both, WER 0.032 → 0.045 | 15 + 15 | same |
| N-V-4 | Adapted model v. Sarvam + norm.: M1 27 v. 28 (0 v. 1 discordant), script WER **+0.029 [+0.003, +0.055]** worse. Product path stays Sarvam + normaliser | 30 | same |
| N-V-5 | Decoder-only LoRA is as good as encoder+decoder: 27/30, WER 0.052; difference v. enc+dec −0.006 [−0.022, +0.009] (vocabulary and spelling convention, not acoustics) | 30 | same |
| N-V-6 | Number-word normalisation alone: Sarvam 24 → 28/30, Whisper large-v3 20 → 24/30 (4 v. 0 discordant each, p = 0.125) | 30 | same |

### Superseded or withdrawn (November)

| Old | New | Reason |
|---|---|---|
| N-R6-6 C1 audit 1/20 (hub, `387f786`) | N-R6-6b 2/20 | superseded: the owner chose the record page (L3); the hub answer set is not the record |
| N-R6-7 silver 254 / 119 / 2 (hub) | N-R6-7b 265 / 110 / 0 | same |
| N-R6-8 parser hosp21 P 0.752, R 0.529 (hub) | N-R6-8b P 0.741, R 0.514 | same |
| N-R6-9 annotators A 0.950/0.871, B 0.885/0.771 (hub) | N-R6-9b A 0.937/0.845, B 0.900/0.771 | same |
| N-C3-1 engine 40/40, one reader, "minutes are the kit's estimates" (hub) | N-C3-1b two people, each 40/40, 40/40 with each other; minutes not recorded | same; and the hub converter had filled blank minutes with the kit's printed estimates (withdrawn, `abf55a9`) |
| A5 lock rejections "2 model errors, 13 lock errors" (session's reading, `reports/A5_appeal.md` 4.1) | N-C7-3 1 v. 14 | the owner's reading (C7 Part 2) |
| A5 re-scored first drafts Haiku 2/150 = 1.3% | 1/150 real errors (owner); the fixed lock now passes R03 | R03 was the lock's mistake |
| N-R6-4 parser v. pre-review silver (P 0.79/0.82, R 0.52/0.58) | N-R6-8 (P 0.752, R 0.529, hosp21) | provisional until the C1 review; now scored against the reviewed silver |
| N-B4-L LifeSpec precision 43/50 = 0.86 (50 filled fields, pre-fix specs) | N-B4-L2 P 0.918, R 0.713, F1 0.803 (all 511 cells of the same 49 documents, current specs) | the specs changed after the sample (`117f2fd`) and precision alone has no recall; N-B4-L stays as the pre-fix measurement |
| N-B6-4 classifier macro-F1 0.821 on silver-dev | N-B6-6 0.368 on the human test set | silver-dev is two models' agreement; on human labels the classifier does not beat the Claude pre-labels |
| N-B6-5, N-B6-6 (macro-F1 0.368), N-B6-7 | N-C4-3, N-B6-8 (owner macro 0.359; pre-registered 0.302), N-B6-12 | the hub export of one reader is replaced by the record-page exports of two annotators (L3); interim gold until adjudication; retrained model (item 3); thresholds by CV over all 300, not the dev split |
| V1 detector precision D3 50/50, D4 50/50 | **withdrawn as precision estimates** | judged by the same rule that generated them (circular); the human re-check (C6) was dropped by the owner on 18 Nov, so they stay withdrawn; D1 and D2 are builder-checked only |
| GPU hours 4.78 | 15.49 + | omitted A3 v2 and R2; now includes B2 v3 |
| A1 voice, Sarvam 24/30 as written (28/30 with digits), Whisper 20/30 (26 Nov, `reports/A1_voice.md`, TASKS A1 step 4) | N-A1-15: 28/30 and 24/30 | the explainer now reads number words as digits (`numwords.py`); same clips and transcripts, official re-run 28 Nov |
| K4 67.8% outcome-known | 69.7% | pre-dedup figure |
| "health has no duplicates" / "167 health duplicates" | 384 | by text, not id |
| A3 health v2 encoders 0.81–0.84, "fine-tuning beats prompting" | v3 0.69–0.73 | 2-book test; see N-A3-* |
| ContractNLI "helps 4 of 4 encoders" (health) | −0.011 [−0.029, +0.007] | v3 split |
| N-B4-C1 health coverage 71/691 = 10.3% | N-B4-C1b 87/691 = 12.6% | the 27 Nov crawl of insurers' own sites added held documents |
| N-B4-C2 life coverage 265/971 = 27.3% | N-B4-C2b 294/971 = 30.3% | same (LIC answered this time) |
| W1 "NL figures for 9 insurers (7 shown, Care and Star held back)" | W1-1b: 13 shown, 2 held back | L7 collection; 3 more insurers' NL-37 held back for failed totals |
| W1-2 repudiated share "1.6% to 7.4% across 6" | W1-2b "1.6% to 16.4% across 10" | more insurers; Niva Bupa is 7.45%, displayed 7.5% |
| B5 premiums 208 tables / 17,304 cells / 11 products | N-B5-2 238 / 19,105 / 20 | more prospectuses; one HDFC ERGO table now dropped as interleaved |
| "$12.96 over 3,105 calls" (R5) | $12.96 over **3,097** calls | 3,105 is the reserved count |
| G6 metamorphic "9 of 9 relations" | G6b 13 relations, all passing; 10 with a mutant test | A0 added MR4, MR5, MR9, MR13 (11 Nov); "each kills a planted mutant" corrected to ten of thirteen (`0972a97`) |
| G8 "20 / 20 bugs" revert-verified | G8b 23 / 23 | bugs 21, 28 and 30 added to the revert table since October |
| A3 Phase 2 clean subset (A3-1c..A3-5c, A3-6, A3-8) and A3 v2 (A3v2-1..3) | N-A3-1..10 (v3) | split replaced twice; v3 has 5 test books and a near-duplicate check |
| V1-3 field precision 46/50 (14 Oct extractor) | V1-3b 45/50 (after the 16 Nov parser fixes) | the extractor changed; V1-3 kept as that version's measurement |
| N-A4-1 A4 text 140/140, 122/123 (11 Nov) | E5, E5-F1 (116/117, F1 0.996) | re-run after Excl02 on the 130-spec library; cases redrawn, not a product change |
| N-A4-OCR A4 image OCR + rules 5/3/4 of 20 (11 Nov) | N-A4-IMG Flash-Lite 16/16/14; OCR + rules with word-join fixes 16/16/11 | default reader changed (2.3); OCR word-join fixes |
| N-A1V-1 voice 24/30 (Sarvam), 20/30 (Whisper); N-A1V-2 (scratch re-score) | N-A1-15 28/30, 24/30 (official re-score) | explainer number-word normalisation (`daabc41`); same row as the a1-evals entry above |
| A5 Haiku first drafts 2/150 real errors (N-A5-1, re-scored) | N-C7-3 1/150 | owner's reading of R03 (C7 part 2) |
