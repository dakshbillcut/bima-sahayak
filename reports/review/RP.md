# RP: Table 7.1 grid, Fable 5.2 arms, models appendix (O1a, G2)

Agent RP (paid runs), branch `lead/rpaid`. Synthetic claims only. Generated tables:
`reports/review/RP_tables.md` (from `scripts/b3_review_grid.py`; do not copy numbers by hand).
Design: `reports/review/RP_design_amendment.md` and the 28 Nov amendment in `reports/B3_design.md`,
committed (`62e63b1`) before the first paid call.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| O1a | RUN + CHANGE | (1) Full test-set grid from stored predictions: 22 published cells plus the new Fable 5.2 CoT cell, on v1 and v2_wait (and v2_both), with Wilson intervals, catastrophic errors, MAE and cost per claim; with and without the 36 ambulance-rule-ambiguous claims. Reproduces `results/b3_analysis.json` (every v1 cell) and `results/b3_rescore_medical.json` (v2_wait counts) exactly. (2) McNemar + BH: published 50-pair family reproduced (significant 43 v1 / 45 v2_wait / 45 v2_both); 55-pair family with the new arm 46 / 48 / 48. (3) Fable 5.2 PAL v. direct, paired McNemar on stored predictions: v1 +0.3 points (1 / 0 discordant), v2_wait -0.3 (0 / 1), p = 1.0 both. (4) Paid: Fable 5.2 CoT on the 300-claim test, 295 / 300 (v1), 298 / 300 (v2_wait), $10.38. Fable 5.2 structured JSON passed the pre-registered stop rule but the API refused the batch (account credit balance too low); nothing billed. (5) Appendix table of every model ever run on settlement | `results/b3_review_grid.json`, `results/b3_review_fable52_llm_cot.json`, `reports/review/RP_tables.md`, commits `62e63b1` (design, before the call), `7542115`, `f5f1cd9` | CoT done; structured BLOCKED (API credit) |
| G2 | CHANGE | Every row of Table 7.1 gets a Wilson interval; "best" removed from abstract, 7.2 and conclusion; the top configurations are stated with the paired tests that fail to separate them. The old table's row "Both, PAL, 11 flagged keys excluded: 100.0%" is wrong for Opus 5.5 (its PAL arm is 286 / 289 = 99.0% without the flagged keys; 100% holds for Fable 5.2 direct and PAL, and for Opus 5.5 PAL only on the hard stratum and pass^3); corrected in the new text | `results/b3_analysis.json` → `test_excl`, `pass3_hard` | Done |

## Paper edits

**G2, O1a · report page 7, Abstract**

OLD: On 300 synthetic claims, the best language-model configuration reached 99.0% exact-match agreement with the engine-defined reference.

NEW: On 300 synthetic claims, Fable 5.2 agreed with the engine-defined reference within Rs 1 on 99.3% to 99.7% of claims with direct answers, chain-of-thought and program-aided (PAL) prompting, and Opus 5.5 with PAL on 98.0%; paired tests separate neither Fable 5.2's three methods from one another nor Fable 5.2 from Opus 5.5 with PAL.

**G2, O1a · report page 17, Section 7.2 (paragraph after Figure 7.3's discussion)**

OLD: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). The best configuration reached 99.0% exact match. A post-hoc audit marked 11 of the 300 answer keys as generator wording defects; without them Fable 5.2 and Opus 5.5 both score 100.0%, but because the audit came after the check the unadjusted score stays primary.

NEW: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). Table 7.1 gives every model and method run on it, scored against two sets of reference answers: the original keyword reading of the policy terms, and the current reading, in which the waiting-period disease list is matched by cited ICD-10 disease group. On the current reading, Fable 5.2 agreed within Rs 1 on 99.7% of claims with direct answers [98.1, 99.9], 99.3% with chain-of-thought and 99.3% with PAL, and Opus 5.5 with PAL on 98.0% [95.7, 99.1]. Paired McNemar tests with Benjamini-Hochberg correction across all 55 model pairs do not separate Fable 5.2 from Opus 5.5 with PAL (+1.3 points, p = 0.13) or with chain-of-thought (+2.0 points, p = 0.08), and Fable 5.2's three methods do not differ from one another (p = 1.0 for each pair); Fable 5.2 is ahead of Opus 5.5 with direct answers (+4.0 points, p < 0.001). With PAL, Opus 5.5 answered all 100 hard claims correctly in all three independent runs (pass^3, the fraction of claims answered correctly in all three independent runs: 1.00 [0.96, 1.00]; 0.99 on the keyword reading). A post-hoc audit marked 11 of the 300 keyword-reading answer keys as generator wording defects; without them Fable 5.2 scores 100.0% with direct answers and with PAL and Opus 5.5 with PAL scores 99.0%, but because the audit came after the check the unadjusted score stays primary. Fable 5.2 was not run with structured JSON (Appendix Table A.1 lists every model run on settlement).

**G2, O1a · report page 17, Table 7.1 (replace the whole table and its caption)**

OLD: Configuration or finding Reported result / Fable 5.2, PAL 99.0% [97.1, 99.7] / Opus 5.5, PAL 98.3% / Opus 5.5, PAL, pass3 on hard claims 99.0% / Both, PAL, 11 flagged keys excluded (post hoc) 100.0% / Sonnet 5.5, direct, low / medium effort 78.3% / 73.3% / Haiku 4.5, direct 8.0% [5.4, 11.6] / Table 7.1: Model-ladder results on the 300-claim stratified test set.

NEW: the table in `reports/review/RP_tables.md` → "Proposed Table 7.1" (24 rows: 23 run, Fable 5.2 structured JSON "not run"; columns: model, method, keyword reading [95% CI], disease-group reading [95% CI], catastrophic errors, mean absolute error in Rs, cost per claim in US$). Caption: "Table 7.1: Agreement within Rs 1 with the engine-defined reference on the 300-claim stratified test set, by model and method (one run, default effort). Keyword reading: the original reference answers. Disease-group reading: the waiting-period disease list matched by cited ICD-10 disease group (current). Catastrophic: more than 10% off the reference, or no parseable answer. Cost per claim: run cost / 300 at the Message Batches price. Fable 5.2 chain-of-thought was run on 28 Nov 2026 with the same prompts and settings as the other arms."

**G2 · report page 18, Figure 7.4**

OLD: Figure 7.4: Exact-match agreement with the engine reference on the 300-claim test set.

NEW: Figure 7.4: Agreement within Rs 1 with the engine-defined reference on the 300-claim test set, with Wilson 95% intervals, for each model with its highest-scoring method and for Sonnet 5.5 direct at low and medium effort (keyword reading; disease-group reading in Table 7.1). [Redraw the bars from `results/b3_review_grid.json` with interval whiskers: Fable 5.2 PAL 99.0 [97.1, 99.7], Fable 5.2 direct 98.7 [96.6, 99.5], Fable 5.2 CoT 98.3 [96.2, 99.3], Opus 5.5 PAL 98.3 [96.2, 99.3], Sonnet 5.5 structured 98.0 [95.7, 99.1], Sonnet 5.5 direct low 78.3 [73.3, 82.6], medium 73.3 [68.1, 78.0], Haiku 4.5 direct 8.0 [5.4, 11.6]; drop the bar "Both PAL, 11 keys excluded 100.0%".]

**G2 · report page 22, Section 11 Conclusion**

OLD: On synthetic data the best configuration agreed with the reference on 99.0% of claims,

NEW: On synthetic data the most accurate configurations agreed with the reference on 98.0% to 99.7% of claims, and paired tests did not separate them,

**O1a · new appendix (after the last appendix), and one sentence in Section 7.2**

NEW: Appendix Table A.1: Every language model run on settlement computation. All claims synthetic.

| Study (date) | Models | Claims | Methods and runs | Route | Where reported |
|---|---|---|---|---|---|
| First A1 run (17 Sep 2026) | Haiku 4.5, Gemini 2.5 Flash-Lite, GPT-5-nano | 12 (seed 11) | direct, CoT, structured JSON, PAL; 3 repeats; 432 calls | OpenRouter | Not in the report. GPT-5-nano excluded: no parseable answer on 89% (PAL) to 100% (direct, structured JSON) of its calls (97% CoT), its output budget spent on hidden reasoning |
| Gate drafts (17 and 24 Sep) | Haiku 4.5, Gemini 2.5 Flash-Lite | 26, then 100 | one settlement draft per claim, checked by the gate | OpenRouter | Section 7.5 |
| A1 scaled (24 Sep) | Haiku 4.5, Gemini 2.5 Flash-Lite | 150 (seed 11) | four methods; 2 repeats; 2,400 calls; Flash-Lite also 5 paraphrases | OpenRouter | Figure 7.3 ("older models") |
| Prompt paraphrases R5 (13-14 Oct) | Haiku 4.5 | 150 (seed 11) | paraphrases v1-v4 of the four methods | OpenRouter | Not in the report |
| Pilots (22 Oct) | Haiku 4.5, Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable 5.1; ladder pilot adds Sonnet 4.6, Opus 4.5 | 3 each | harness and token checks | Anthropic API | Not reported (no finding) |
| Comparison across model sizes (22 Oct) | Haiku 4.5, Haiku 5.5, Sonnet 4.6, Sonnet 5.5, Opus 4.5, Opus 5.5, Fable 5.1 | 60 (seed 20261022) | four methods, effort low, 1 run; 1,708 calls | Anthropic API | Section 7.2 (Opus 5.5 60/60) |
| Fresh-claims holdout (22 Oct) | Haiku 4.5, Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable 5.1; Gemini 2.5 Flash-Lite | 300 (seed 20261231) | four methods plus one gate-checked draft, 1 run; 9,000 calls | Anthropic batches; OpenRouter for Flash-Lite | Section 7.2 |
| B3 development pilot (11 Nov) | Haiku 4.5, Sonnet 5.5, Opus 5.5 | 21 development claims | four methods | Anthropic batches | Not reported (parser and cost check) |
| B3 test and stress sets (11-12 Nov) | Haiku 4.5, Sonnet 5.5, Opus 5.5 (four methods; hard stratum 3 runs; 100-claim stress set); Haiku 5.5, Sonnet 4.6 (four methods); Fable 5.2 (direct, PAL); effort settings for Haiku 5.5, Sonnet 5.5, Opus 5.5 (direct) | 300 stratified test; 100 stress | 1 run unless stated | Anthropic batches | Table 7.1, Figure 7.4 |
| B3 review run (28 Nov) | Fable 5.2 (chain-of-thought) | 300 stratified test | 1 run, same prompts and settings; 300 calls | Anthropic batches | Table 7.1 |

Not run: Opus 4.5 and Fable 5.2 at low effort on B3 (refused by the pre-set spending cap, 12 Nov); Fable 5.2 structured JSON on B3 (API credit exhausted, 28 Nov).

Sentence to add at the end of the first paragraph of Section 7.2: "Appendix Table A.1 lists every language model run on the settlement task, the claims it ran on and where its results appear."

## New evidence

| Result | Path | Provenance | Cost |
|---|---|---|---|
| Fable 5.2 CoT, 300 test claims: v1 295 / 300 = 0.983 [0.962, 0.993], easy 0.97, medium 0.99, hard 0.99, catastrophic 5, MAE Rs 2,334; v2_wait 298 / 300 = 0.993 [0.976, 0.998], catastrophic 2, MAE Rs 560, hard 1.00; v2_both 0.983 [0.962, 0.993]; without the 36 ambulance-rule claims v1 263 / 264, v2_wait 264 / 264. Misses v2_wait: 00039 (90,525 v 106,725) and 00365 (paid 151,720, key 0.00); both are ambulance-rule-ambiguous. 300 calls, 0 API errors, 463,508 in / 426,305 out tokens (160,879 thinking), $10.3801, $0.0346 per claim; batch turnaround 130 s (not per-call latency) | `results/b3_review_fable52_llm_cot.json`; rows `runs/b3_review/review_fable52_llm_cot/rows.jsonl` (gitignored; copy to the main checkout's `runs/b3_review/`) | commit `62e63b1` (dirty: untracked outputs), 2026-11-28T01:46Z, `msgbatch_019qbrvMrXk2woCNFQ1Lj3uv`, input `test.json` sha256 9208db34f26c436e; no seed (models unpinned) | $10.38 (R_review) |
| Full grid, 23 cells x 3 readings, excl. ambulance and excl. both; McNemar families; PAL v. direct within model; Fable 5.2 method pairs | `results/b3_review_grid.json`, `reports/review/RP_tables.md` | `scripts/b3_review_grid.py`, commit `87c7864`; inputs: keys_v2 27cde50b2621498c, stored rows main 74485d06, others d3d2b0da, others_sonnet46 d5a501be, reserve_fable52 aa7d0d58, review CoT 64bd89de | 0 |
| PAL v. direct within each model, v2_wait (v1), BH over 6: Fable 5.2 -0.3 (+0.3), p 1.0; Opus 5.5 +2.3, p_BH 0.098 (+3.0, 0.023); Sonnet 5.5 -5.0, p_BH 0.002 (same); Sonnet 4.6 -5.7, 0.094 (0.071); Haiku 5.5 -3.3, 0.24 (-4.0, 0.15); Haiku 4.5 +62.0, p < 1e-6 (+63.7). PAL / direct cost per claim: 2.91, 2.42, 1.51, 2.05, 2.13, 6.06 | same | same | 0 |
| Fable 5.2 method pairs (BH over 3): CoT v direct, CoT v PAL, direct v PAL, all p_BH 1.0 on v1 and v2_wait (at most 2 discordant claims) | same | same | 0 |
| C3 cost and seconds per claim re-run with the CoT arm (RC's script cherry-picked, label added; engine 0.082 ms per claim, with parse and gate 0.247 ms) | `results/cost_latency_per_claim.json`, `scripts/cost_latency_per_claim.py` | commit `c87c701` | 0 |
| Prompt identity: keyword sheet reproduces all 1,200 B3 test prompts of git 3b15a9f (sha256 ba93a492...948412); free token-count check 30 / 30 equal to stored input tokens | `tests/test_describe_b3.py`; `src/bima/models/deduction_a1.py` (`sheet="keyword_b3"`, commit `9ad011b`) | | 0 |

## Viva answers

1. **Which configuration is best?** None is reported as best. On the current reading, Fable 5.2 agrees within Rs 1 on 99.3% to 99.7% of 300 claims with three methods and Opus 5.5 with PAL on 98.0%; McNemar with Benjamini-Hochberg across 55 pairs does not separate Fable 5.2 from Opus 5.5 on PAL (p = 0.13) or chain-of-thought (p = 0.08), and Fable 5.2's methods differ by at most 2 claims (p = 1.0). The differences are 1 to 4 claims in 300 (`results/b3_review_grid.json`).
2. **What does Fable 5.2 do without PAL?** Direct answers: 99.7% on the current reading (98.7% keyword), against PAL's 99.3% (99.0%); the paired test has 1 discordant claim, p = 1.0. Chain-of-thought, run for the review on 28 Nov with the same prompts, gives 99.3% (98.3%). PAL costs 2.9 times direct per claim for Fable 5.2 ($0.0395 against $0.0136). Structured JSON was not run: the API refused the batch for lack of credit.
3. **Does PAL help?** It depends on the model. PAL adds 62.0 points for Haiku 4.5 (190 claims gained, 4 lost, p < 0.001) and 2.3 points for Opus 5.5 (not significant on the current reading, p_BH 0.10). It lowers Sonnet 5.5 by 5.0 points (p_BH 0.002) and does not change Fable 5.2, Sonnet 4.6 or Haiku 5.5 significantly. It costs 1.5 to 6.1 times more per claim than direct answers.
4. **What does an LLM cost per claim?** From $0.0004 (Haiku 5.5 direct) to $0.0395 (Fable 5.2 PAL) at the batch price, twice that at the standard price; the engine costs nothing per claim and takes 0.08 ms on a local CPU (`results/cost_latency_per_claim.json`). LLM seconds per claim were not recorded: every B3 call went through Message Batches, which report no per-request time; the timed sub-run the lead proposed ($2.25) is ready to run once the API account has credit.
5. **Which models did you try?** Appendix Table A.1: ten studies from 17 Sep to 28 Nov 2026 and ten models (Haiku 4.5, Haiku 5.5, Sonnet 4.6, Sonnet 5.5, Opus 4.5, Opus 5.5, Fable 5.1, Fable 5.2, Gemini 2.5 Flash-Lite, GPT-5-nano), all on synthetic claims. GPT-5-nano was dropped after the first 12-claim run because it returned no parseable answer on 89% to 100% of calls.

## Terminology

| Old | New | Reason |
|---|---|---|
| "the best configuration" | "the most accurate configurations ... paired tests do not separate them" | No test supports a single best (G2) |
| "exact match" / "exact-match agreement" | "agreement within Rs 1" | Section J standard term; the tolerance is Rs 1 |
| "Model-ladder results" (Table 7.1 caption) | "by model and method" / "comparison across model sizes" | Coined term (J) |
| "pass3" | "pass^3, the fraction of claims answered correctly in all three independent runs" | Defined on first use (J) |

## Records

HEADLINE_NUMBERS (B3 section, after N-B3-13):

* `| N-B3-14 | Fable 5.2 chain-of-thought on the 300-claim test (review run, 28 Nov; same prompts and settings): v1 295 / 300 = 0.983 [0.962, 0.993], v2_wait 298 / 300 = 0.993 [0.976, 0.998], v2_both 0.983; catastrophic 5 / 2; MAE Rs 2,334 / 560; $10.38, $0.0346 per claim | 300 | results/b3_review_fable52_llm_cot.json; results/b3_review_grid.json |`
* `| N-B3-15 | McNemar + BH, every model pair per method: published 22-arm family 50 pairs, 43 (v1) / 45 (v2_wait) / 45 (v2_both) significant, reproduced; with Fable 5.2 CoT 55 pairs, 46 / 48 / 48. Fable 5.2 v Opus 5.5 (v2_wait, 55-pair family): PAL +0.013 p_BH 0.135, CoT +0.020 p_BH 0.079, direct +0.040 p_BH 0.0006 | 300 | results/b3_review_grid.json |`
* `| N-B3-16 | Fable 5.2 PAL v direct, paired McNemar (stored predictions): v1 +0.003 (1/0), v2_wait -0.003 (0/1), p = 1.0; all three Fable 5.2 method pairs p_BH 1.0 | 300 | results/b3_review_grid.json → pal_v_direct_within_model, fable_method_pairs |`
* `| N-B3-17 | PAL minus direct within each model, v2_wait, BH over 6: Haiku 4.5 +0.620 (p < 1e-6), Opus 5.5 +0.023 (0.098), Fable 5.2 -0.003 (1.0), Haiku 5.5 -0.033 (0.24), Sonnet 5.5 -0.050 (0.002), Sonnet 4.6 -0.057 (0.094); PAL / direct cost per claim 1.51 to 6.06 | 300 | results/b3_review_grid.json |`

Superseded in the report (not in HEADLINE): "Both, PAL, 11 flagged keys excluded 100.0%" (Table 7.1): Opus 5.5 PAL without the flagged keys is 286 / 289 = 0.990 (`results/b3_analysis.json` → `test_excl`).

PAPER_FACTS §7, after the November paragraph: "Every model run on settlement, with what it ran on: `reports/review/RP.md` → Appendix Table A.1. GPT-5-nano (A1 n = 12, 17 Sep) returned no parseable answer on 89% (PAL), 97% (CoT) and 100% (direct, structured) of its 36 calls per method (`runs/a1/results.json` in the data checkout) and is excluded."

LIMITATIONS: "Fable 5.2 structured JSON was not run on B3 (API credit exhausted on 28 Nov; estimate $8.92 to $11.49). LLM seconds per claim are not recorded for B3 (Message Batches)."

PROGRESS: "28 Nov, RP: Fable 5.2 CoT on the B3 test (R_review $10.38, 300 calls): 0.983 v1, 0.993 v2_wait; full 23-cell grid with McNemar/BH on both key sets; structured arm refused by the API (credit), timed latency sub-run not run for the same reason. describe_policy gained sheet='keyword_b3' (prompts of the B3 runs, hash-pinned)."

## Blocked

1. **API credit** (owner, about 5 minutes): the Anthropic account reports "credit balance is too low". With credit, run `python scripts/run_b3_review.py --method llm_structured --measured-from review_fable52_llm_cot` (estimate $8.92; it fits under the $20 stop: $10.38 + $8.92 = $19.30), then `python scripts/b3_review_grid.py`. This completes the 24-cell grid.
2. Same credit: the lead's timed standard-API sub-run (30 claims x 5 configurations, estimate $2.25) to give LLM seconds per claim; runner not written yet (about 30 minutes of agent work). After both, $20 - $19.30 leaves $0.70, so the sub-run would need the margin up to the $25 cap or a smaller sample; the owner decides.
