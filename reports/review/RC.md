# RC: examiner review, findings C1 to C4, O1b, X14, H4, H7, H8, H9

*Superseded in part, 28 Nov 2026, by `OWNER_NOTE_HANDCHECKS.md`:* the 00003 status quoted below ("listed for the owner and Amey to confirm") is closed: 00003 is confirmed at 45,000.00 (N-C3-1e) and the disease-words rule is settled.

Agent RC, branch `lead/rc` (from `e6e86f6`). Commits: `eefd3db` (script and tests), `eb3902f` (result file), and this report.
No API call was made. Cost USD 0. One public HTTP GET for the exchange rate (api.frankfurter.dev, ECB reference rates).
All claims are synthetic.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| C1 | CHANGE | Added a paragraph at the start of 7.2 that says why LLMs are evaluated on settlement although the design keeps them out of it. Reason 1: to test the design choice. Reason 2: to give the gate payouts proposed by someone else, with known errors. | Paper edit C1 | done |
| C2 | RUN (look-up) + CHANGE | Verified who drafted the 7.5 settlements. They came from the September 2026 B4 study: `anthropic/claude-haiku-4.5` and `google/gemini-2.5-flash-lite` through OpenRouter, chain-of-thought prompt (`COT_FOR_SAMPLING`), temperature 0, max 4,000 tokens, 100 claims from the earlier generator (`generate_corpus(seed=11, version=1)`). The run is stamped 2026-09-24 13:12 UTC. These are neither the 7.2 models nor the 7.2 claims. No design file says the models were chosen for their error rate; they were the two models of the September study. Rewrote the opening of 7.5, and Table 7.2 now leads with the miss and false-alarm rates. | `runs/b4_scaled/results.json` (`providers`, `_provenance.utc`, seed 11; sha256 `b83a953699823f1a...`); `scripts/run_b4_scaled.py` l. 189-217; `docs/PAPER_FACTS.md` §7 row "B4 scaled (n = 100)"; `results/b4_gate_detection.json` | done |
| C3 | RUN + CHANGE | Timed the engine locally on the 300 test claims: 30 passes after a warm-up, `time.perf_counter`. Copied the stored B3 rows read-only. LLM cost per claim is the summed row cost / 300, the same as the run cost in `B3_results.md` / 300. LLM seconds per claim: **not recorded**, because every B3 request went through the asynchronous Message Batches API and the rows carry no timing. Tokens per claim are given instead. Converted to Rs at 94.04 per US$ (ECB reference rate for 12 Nov 2026, the day the B3 batches settled). | `results/cost_latency_per_claim.json`; `scripts/cost_latency_per_claim.py`; `tests/test_cost_latency_per_claim.py` (4 pass) | done |
| C4 | DEFEND + CHANGE (the RUN is by RP) | The results hold more of the grid than Table 7.1 shows (inventory below). The examiner's "Sonnet 5.5 and Haiku 4.5 have only direct" describes the table, not the runs: both have all four methods. The only empty cells on the test set are Fable 5.2 CoT and structured. **RP is running those now (cap `R_review`); I did not duplicate them.** Opus 4.5 direct and PAL, and Fable 5.2 at low effort, were refused by the ledger in November. The O1b table below lists all 22 test cells plus the 5 effort cells. The full Table 7.1 with intervals is O1a. | `reports/B3_results.md` "What was run"; `results/b3_rescore_medical.json` `headline.*.test` (22 keys) | done; Fable CoT and structured pending RP |
| O1b | RUN + CHANGE | Built the cost-and-benefit table for every configuration: agreement on v1 and v2_wait, gap to the engine, catastrophic errors, MAE, US$ and Rs per claim, seconds per claim. Computed the PAL effect per model with its cost multiple and discordant pairs. Added the two measures that do not use the engine's own reference: engine v. adjudicated manual answers, and the gate on LLM drafts. **`results/b3_handcalc.json` on this branch is not yet 40/40 on both readings**: v2_wait is 40/40, but v2_both is still 39/40, because 00003 is recorded as "listed for the owner and Amey to confirm". Once the lead records the owner's confirmation (RUN_NEXT item 1), v2_both becomes 40/40. | `results/cost_latency_per_claim.json` → `llm.arms`, `llm.pal_effect_per_model`, `engine`; `results/b3_handcalc.json` → `v2`; `results/b4_gate_detection.json` | done (00003 record: lead) |
| X14 | RUN (look-up) + CHANGE | Same as C2. The addendum's statement is correct and matches the result file and `PAPER_FACTS` §7. §7 does not name the drafting *method*, which is chain-of-thought; a line is proposed under Records. | as C2 | done |
| H4 | CHANGE | The abstract now leads with the engine (manual reference values, cost, latency) and the gate (perturbations and LLM drafts). The LLM baseline comes last and the word "best" is gone. "Judges either missed every error or rejected correct answers" is replaced with the measured rates, including chain-of-verification's 81% to 87% detection. Matching change in the Conclusion. | Paper edits H4a, H4b | done |
| H7 | CHANGE | Rewrote "We first expected... broke that expectation... capability gate fired" as a neutral finding plus the stopping criterion. | Paper edit H7 | done |
| H8 | CHANGE | Named the "older models" in Figure 7.3 (Haiku 4.5 = "Anthropic", Gemini 2.5 Flash-Lite = "Google"; A1 scaled, 24 Sep 2026, 150 claims), with new bar labels. Kept the figure in the body because it carries the PAL effect for older models. | `reports/HEADLINE_NUMBERS.md` A1-1 to A1-5; `docs/PAPER_FACTS.md` §7 row "A1 scaled main (n = 150)" | done |
| H9 | CHANGE | Moved the Opus 5.5 / Haiku 5.5 low-effort sentence to a footnote with the thinking-token counts. | `reports/B3_results.md` M2/M3 table (Opus 5.5 low 65,777; Haiku 5.5 low 285,505; Sonnet 5.5 low and medium 0) | done |

**C4 cell inventory (what exists in the results).**

| Set | Cells that exist | Cells that do not |
|---|---|---|
| Test, 300 claims, run 0, default effort | Fable 5.2 direct, PAL; Opus 5.5, Sonnet 5.5, Sonnet 4.6, Haiku 5.5, Haiku 4.5 × {direct, CoT, structured, PAL} = **22** | Fable 5.2 CoT and structured (**RP running**, `R_review`); Opus 4.5 direct and PAL (ledger refused, reservation $8.10) |
| Effort, direct only, test | Haiku 5.5 low; Sonnet 5.5 low, medium; Opus 5.5 low, high | Fable 5.2 low (ledger refused, $4.92); no effort cells for other methods |
| pass^3, hard stratum, runs 0-2 | Haiku 4.5, Sonnet 5.5, Opus 5.5 × 4 methods | Fable 5.2, Sonnet 4.6, Haiku 5.5 |
| Stress, 100 claims | Haiku 4.5, Sonnet 5.5, Opus 5.5 × 4 methods | Fable 5.2, Sonnet 4.6, Haiku 5.5 |
| 60-claim comparison, 22 Oct, effort low | 7 Claude models × 4 methods (`docs/MODEL_LADDER.md` §9) | none |

## Paper edits

**C1 · report page 16, section 7.2, first paragraph**

OLD: Direct answers, chain-of-thought, fixed JSON output and PAL (the model writes Python that is then executed) were compared.

NEW: The system does not let a language model compute the payable amount. We still measured how well language models compute it, for two reasons. The first is to test the design choice: if a model computed settlements reliably and cheaply, the engine would need a different justification. The second is that the gate is meant to check payouts proposed by someone else, such as a language model or an insurer's settlement letter, and LLM-drafted payouts supply such proposals with known errors (Section 7.5). Four prompting methods were compared: direct answers, chain-of-thought, fixed JSON output and program-aided language modelling (PAL), in which the model writes Python that is then executed.

**H8 · report page 16, section 7.2, first paragraph (continues)**

OLD: The earliest comparison used 150 claims and older models, and showed that the method decides almost everything (Figure 7.3): PAL reached 82.3% with one provider's model, chain-of-thought 59.0% to 62.0%, and direct answers 2% to 3%. These runs predate the final models and are context only.

NEW: An earlier comparison (September 2026) used 150 synthetic claims and two models, Claude Haiku 4.5 and Gemini 2.5 Flash-Lite (Figure 7.3). The prompting method had a large effect. PAL reached 82.3% with Haiku 4.5. Chain-of-thought reached 59.0% with Haiku 4.5 and 62.0% with Gemini 2.5 Flash-Lite. Direct answers reached 2.0% and 2.7%.

**H8 · report page 17, Figure 7.3 caption and bar labels**

OLD: Figure 7.3: Exact-match accuracy of prompting methods on 150 synthetic claims (older models). PAL bars are dark.

NEW: Figure 7.3: Agreement within Rs 1 with the reference answers, by prompting method, on 150 synthetic claims (September 2026). Anthropic is Claude Haiku 4.5 and Google is Gemini 2.5 Flash-Lite. PAL bars are dark. The engine's 100% is agreement with its own reference.

Bar labels, OLD → NEW: "PAL, Anthropic" → "PAL, Haiku 4.5"; "Chain-of-thought, Google" → "Chain-of-thought, Gemini 2.5 Flash-Lite"; "Chain-of-thought, Anthropic" → "Chain-of-thought, Haiku 4.5"; "PAL, Google" → "PAL, Gemini 2.5 Flash-Lite"; "Structured JSON, Google" → "Structured JSON, Gemini 2.5 Flash-Lite"; "Direct answer, Google" → "Direct answer, Gemini 2.5 Flash-Lite"; "Direct answer, Anthropic" → "Direct answer, Haiku 4.5"; "Structured JSON, Anthropic" → "Structured JSON, Haiku 4.5". Axis label: "Exact-match accuracy on 150 synthetic claims (%)" → "Agreement within Rs 1 on 150 synthetic claims (%)".

**H7 · report page 17, section 7.2, paragraph after Figure 7.3**

OLD: We first expected the strongest LLM to remain well below the engine. A 60-claim ladder across seven Claude models broke that expectation: Opus 5.5 scored 60/60 [94.0, 100.0] with direct answers and with PAL, and our pre-registered capability gate fired. We therefore make no claim that language models cannot match the engine; the case for the engine rests on determinism, cost, latency and the audit trail.

NEW: In a 60-claim comparison across seven Claude models (October 2026), Opus 5.5 agreed with the reference on 60 of 60 claims [94.0, 100.0] with direct answers and with PAL. This met the stopping criterion in the pre-specified analysis plan, which required us to withdraw any claim that language models cannot match the engine. We make no such claim. The case for the engine rests on determinism, cost, latency and the audit trail; Table 7.X gives the cost and latency.

(The next sentence, "A fresh 300-claim holdout (9,000 calls) agreed: ...", is left to the E8 owner.)

**H9 · report page 18, section 7.2, paragraph after Figure 7.4**

OLD: Reasoning effort mattered for Sonnet 5.5: direct answers fell to 73.3% at medium and 78.3% at low effort, where it used no thinking tokens. Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.

NEW: Reasoning effort mattered for Sonnet 5.5. Its direct answers fell from 97.3% at the default (high) effort to 78.3% at low and 73.3% at medium effort, where it used no thinking tokens (current reference answers: 97.7%, 77.3% and 72.7%).¹

Footnote ¹: At low effort Opus 5.5 and Haiku 5.5 still produced thinking tokens (65,777 and 285,505 over 300 claims). The effort setting of every run is listed in Appendix [model settings table, E10].

**C3 / O1b · report page 18, new paragraph and table at the end of section 7.2 (before 7.3)**

NEW (paragraph): Table 7.X compares each configuration with the engine on the 300 test claims. Cost per claim is the run's API cost divided by 300, at Message Batches prices, which are half the standard per-token price. The engine runs locally and makes no API call. It took 0.1 ms per claim on a desktop CPU (median of 30 passes over the 300 claims), or 0.6 ms including parsing the policy specification and running the gate. Per-claim latency was not recorded for the language-model runs, because they were submitted through the asynchronous batch interface. On the current reference answers, the three highest-scoring configurations (Fable 5.2 direct and PAL, Opus 5.5 PAL) were 0.3 to 2.0 points below the engine. They cost Rs 1.28 to Rs 3.72 per claim and made one to three catastrophic errors each. PAL changed agreement by +62.0 points for Haiku 4.5 and +2.3 points for Opus 5.5. It lowered agreement for Fable 5.2 (−0.3), Sonnet 5.5 (−5.0), Sonnet 4.6 (−5.7) and Haiku 5.5 (−3.3), and it cost 1.5 to 6.1 times as much per claim as direct answers. The engine removes the arithmetic from the model at no API cost.

Two further measures do not depend on the engine's own reference. Both authors computed 40 test claims manually and independently, then adjudicated their answers. The engine agreed with the adjudicated answers within Rs 1 on 40 of 40 claims when waiting-period disease lists are matched by disease group. It agreed on 39 of 40 under the original keyword reading, where the authors read gallstones as falling under a "calculus" waiting period. When the gate screened LLM-drafted settlements (Section 7.5), it flagged 80 of 101 incorrect drafts and none of 99 correct ones.

NEW (table):

| Configuration | Agreement v1 / v2 (%) | Gap to engine, v2 (points) | Catastrophic v1 / v2 | MAE v1 / v2 (Rs) | Cost per claim (US$ / Rs) | Seconds per claim |
|---|---|---|---|---|---|---|
| Engine | 100.0 / 100.0 | 0.0 | 0 / 0 | 0 / 0 | 0 / 0 | 0.0001 (0.0006 with parsing and gate) |
| Fable 5.2 direct | 98.7 / 99.7 | 0.3 | 4 / 1 | 2,280 / 506 | 0.0136 / 1.28 | not recorded |
| Fable 5.2 PAL | 99.0 / 99.3 | 0.7 | 3 / 2 | 1,881 / 905 | 0.0395 / 3.72 | not recorded |
| Opus 5.5 PAL | 98.3 / 98.0 | 2.0 | 2 / 3 | 925 / 1,889 | 0.0153 / 1.44 | not recorded |
| Sonnet 5.5 CoT | 96.7 / 97.7 | 2.3 | 8 / 5 | 3,232 / 1,457 | 0.0091 / 0.86 | not recorded |
| Sonnet 5.5 direct | 97.3 / 97.7 | 2.3 | 6 / 5 | 2,235 / 1,385 | 0.0044 / 0.41 | not recorded |
| Sonnet 5.5 structured | 98.0 / 97.7 | 2.3 | 6 / 7 | 3,094 / 3,043 | 0.0082 / 0.77 | not recorded |
| Opus 5.5 CoT | 97.0 / 97.3 | 2.7 | 4 / 3 | 1,603 / 1,769 | 0.0173 / 1.63 | not recorded |
| Opus 5.5 structured | 96.3 / 96.0 | 4.0 | 4 / 5 | 1,384 / 2,447 | 0.0149 / 1.40 | not recorded |
| Opus 5.5 direct | 95.3 / 95.7 | 4.3 | 9 / 8 | 4,673 / 3,697 | 0.0063 / 0.59 | not recorded |
| Sonnet 5.5 PAL | 92.3 / 92.7 | 7.3 | 13 / 12 | 3,490 / 2,514 | 0.0067 / 0.63 | not recorded |
| Sonnet 4.6 structured | 84.7 / 85.7 | 14.3 | 19 / 16 | 9,736 / 7,749 | 0.0078 / 0.74 | not recorded |
| Sonnet 4.6 direct | 78.7 / 79.7 | 20.3 | 30 / 27 | 6,827 / 5,052 | 0.0057 / 0.54 | not recorded |
| Sonnet 4.6 CoT | 76.3 / 77.0 | 23.0 | 32 / 30 | 8,895 / 7,334 | 0.0116 / 1.09 | not recorded |
| Haiku 5.5 structured | 76.7 / 75.0 | 25.0 | 37 / 42 | 9,029 / 11,815 | 0.0006 / 0.06 | not recorded |
| Sonnet 4.6 PAL | 73.0 / 74.0 | 26.0 | 50 / 47 | 8,098 / 6,148 | 0.0117 / 1.10 | not recorded |
| Haiku 4.5 PAL | 71.7 / 70.0 | 30.0 | 46 / 51 | 14,486 / 17,281 | 0.0036 / 0.34 | not recorded |
| Haiku 4.5 CoT | 70.0 / 68.7 | 31.3 | 49 / 54 | 10,938 / 13,724 | 0.0025 / 0.24 | not recorded |
| Haiku 5.5 direct | 65.3 / 64.3 | 35.7 | 40 / 43 | 6,789 / 8,678 | 0.0004 / 0.03 | not recorded |
| Haiku 5.5 PAL | 61.3 / 61.0 | 39.0 | 52 / 54 | 9,298 / 10,901 | 0.0008 / 0.07 | not recorded |
| Haiku 5.5 CoT | 57.7 / 58.0 | 42.0 | 51 / 50 | 9,276 / 9,852 | 0.0007 / 0.07 | not recorded |
| Haiku 4.5 structured | 17.0 / 16.7 | 83.3 | 180 / 183 | 42,858 / 45,529 | 0.0027 / 0.26 | not recorded |
| Haiku 4.5 direct | 8.0 / 8.0 | 92.0 | 195 / 196 | 58,852 / 61,617 | 0.0006 / 0.06 | not recorded |

NEW (caption): Table 7.X: Agreement, errors and cost per configuration on the 300-claim synthetic test set (run 0, default effort). Agreement is within Rs 1 of the reference answers, on the original keyword keys (v1) and on the current keys, in which waiting-period disease lists are matched by disease group (v2). The engine's 100% is agreement with its own reference, so the gap is a gap to the applied rule set, not to a correct settlement. A catastrophic error is an answer more than 10% from the reference, an unparsed answer, or a payment on a repudiated claim. MAE is the mean absolute error over parsed answers. Cost is the API cost per claim at Message Batches prices (half the standard price), converted at Rs 94.04 per US$ (ECB reference rate, 12 November 2026). Engine time is the median over 30 passes on one desktop CPU. Language-model latency was not recorded (batch interface).

The five effort cells (Opus 5.5 direct at low and high effort; Sonnet 5.5 direct at low and medium; Haiku 5.5 direct at low) are in the result file and in N-B3-15. I left them out of the paper table.

**C2 / X14 · report page 19, section 7.5, first paragraph**

OLD: Settlements drafted by LLMs for 100 claims were checked by the gate and by LLM-based checkers (Table 7.2, Figure 7.6). The gate flagged 38 of 53 wrong Anthropic drafts (71.7%) and 42 of 48 wrong Google drafts (87.5%), with no false flags among the 99 correct drafts tested. The gains of 38 and 42 points describe a detect-and-replace pipeline, not the gate's standalone precision, and are an upper bound because the replacement is the engine's own answer.

NEW: Section 7.2 measures whether a language model can compute the payout. This section measures whether a checker detects a payout that is incorrect. The drafts come from the September 2026 study, not from the models of Section 7.2. Claude Haiku 4.5 and Gemini 2.5 Flash-Lite each drafted a settlement with chain-of-thought at temperature 0 for 100 synthetic claims from the earlier claim generator. The drafts agreed with the reference on 47% and 52% of claims, which leaves 53 and 48 incorrect drafts on which to measure detection. The gate flagged 38 of 53 incorrect Haiku 4.5 drafts (71.7%, 95% interval [58.4, 82.0]) and 42 of 48 incorrect Gemini 2.5 Flash-Lite drafts (87.5% [75.3, 94.1]). It flagged none of the 99 correct drafts (0 of 47 and 0 of 52; upper bounds 7.6% and 6.9%). Replacing each flagged draft with the engine's answer raised agreement by 38 and 42 points. This is an upper bound, because the replacement is the reference answer itself.

**C2 · report page 19, Table 7.2 (column order and caption)**

OLD header: Checker | Before | After | Missed | FA

NEW header: Checker | Missed | FA | Before | After. The rows stay the same, with values moved to their new columns. If E9 agrees, rename the rows: "Gate, Anthropic drafts" → "Gate, Haiku 4.5 drafts"; "Gate, Google drafts" → "Gate, Gemini 2.5 Flash-Lite drafts"; "Judge: Claude Haiku" → "Judge: Haiku 4.5"; "Judge: Gemini, Anthropic drafts" → "Judge: Gemini 2.5 Flash-Lite, Haiku 4.5 drafts".

OLD caption: Table 7.2: Checker comparison on 100 drafted claims. "After" is the flag-and-replace pipeline; "Missed" is the share of incorrect drafts passed and "FA" the share of correct drafts flagged.

NEW caption: Table 7.2: Checkers on 100 synthetic claims drafted with chain-of-thought by Haiku 4.5 and Gemini 2.5 Flash-Lite (September 2026). "Missed" is the share of incorrect drafts passed and "FA" the share of correct drafts flagged. "Before" and "After" give agreement with the reference before and after each flagged draft is replaced by the engine's answer, which is an upper bound.

**H4a · report page 7, Abstract, third paragraph**

OLD: On 300 synthetic claims, the best language-model configuration reached 99.0% exact-match agreement with the engine-defined reference. The gate flagged all 704 injected underpayment perturbations and raised no false alarm on 4,000 correct-claim controls, whereas language-model judges either missed every error or rejected correct answers.

NEW: The engine and the gate were evaluated on synthetic claims. Both authors computed 40 test claims manually and then adjudicated their answers; the engine agreed within Rs 1 on all 40 when waiting-period disease lists are matched by disease group, and on 39 under the original keyword reading. The engine makes no API call and takes under 1 ms per claim. The gate flagged all 704 injected underpayment perturbations and raised no false alarm on 4,000 correct-claim controls. On settlements drafted by two language models, it flagged 80 of 101 incorrect drafts and none of 99 correct ones. Chain-of-verification flagged 81% to 87% of incorrect drafts but also 26% to 37% of correct ones, and a Haiku 4.5 judge flagged almost none. As a baseline, language models were also asked to compute the payable amount. On 300 test claims the three highest-scoring configurations agreed with the engine's reference on 98.0% to 99.7% of claims, at Rs 1.28 to Rs 3.72 per claim.

(The sentences that follow, "These results measure agreement with a synthetic reference...", stay.)

**H4b · report page 22, section 11, first paragraph**

OLD: On synthetic data the best configuration agreed with the reference on 99.0% of claims, and the gate detected every named underpayment perturbation while LLM judges failed as checkers.

NEW: On synthetic claims the engine agreed with both authors' adjudicated manual calculations on 40 of 40 test claims and computed each claim in under 1 ms without an API call. The gate detected every injected underpayment perturbation and 80 of 101 incorrect LLM-drafted payouts without a false flag. The LLM judges missed almost every incorrect draft (Haiku 4.5) or flagged most correct ones (Gemini 2.5 Flash-Lite). The strongest language models agreed with the engine's reference on 98.0% to 99.7% of claims.

Number sources for H4: 40/40 and 39/40 from `results/b3_handcalc.json` (`v2.v2_wait.engine_v_adjudicated` and `adjudication`, N-C3-1d / N-C3-1c). The 80/101 and 0/99 are from `results/b4_gate_detection.json`: Anthropic 38/53 and Google 42/48 detected, false flags 0/47 and 0/52. Chain-of-verification detection 86.8% and 81.3% (rounded to 81% to 87%) and false flags 25.5% and 36.5% (rounded to 26% to 37%) are from the same file. The Haiku 4.5 judge flagged 0/53 and 1/48 (B4-3). The Gemini judge flagged 59.6% and 57.7% of correct drafts. The 98.0% to 99.7% range and Rs 1.28 to Rs 3.72 are from `results/cost_latency_per_claim.json` (v2_wait). If the lead keeps v1 as the headline reading, the range is 98.3% to 99.0% (Fable 5.2 PAL 99.0, Fable 5.2 direct 98.7, Opus 5.5 PAL 98.3).

## New evidence

| Path | What | Provenance (as stamped) | Cost |
|---|---|---|---|
| `results/cost_latency_per_claim.json` | Engine agreement with its own reference (v1 300/300, v2_wait 300/300, frozen ambulance semantics). Engine timing: `engine_only` median 0.099 ms per claim (pass means range 0.084 to 0.269 ms, per-claim p95 0.131 ms); `parse_engine_and_gate` median 0.628 ms (range 0.582 to 0.776, p95 0.735). 30 passes plus a warm-up on the 300 test claims, i9-12900K, shared machine. Per arm (27 = 22 default + 5 effort) on v1 and v2_wait: agreement, Wilson CI, gap to engine, catastrophic, unparsed, MAE, cost and cost per claim, tokens per claim. PAL effect per model. INR rate and source. | script `scripts/cost_latency_per_claim.py --repeats 30`; git `eefd3db340a4` (dirty flag set; the only uncommitted file was this output), branch `lead/rc`; seed none (deterministic); inputs sha256: `data/benchmarks/b3/test.json` 9208db34f26c..., `keys_v2.json` 27cde50b2621..., `runs/b3/main/rows.jsonl` 74485d066241..., `others` d3d2b0da4691..., `others_sonnet46` d5a501be46d7..., `reserve_fable52` aa7d0d58df2b..., `m2_low` c86ead5c5271..., `m3_high` c7e48f4d9879..., `m3_medium` 239b69d2c78d... (the same row hashes as `results/b3_rescore_medical.json`) | $0 |

Checks: the v1 catastrophic counts and MAE reproduce `reports/B3_results.md` for all 22 test cells. The v2_wait rates and catastrophic counts reproduce `results/b3_rescore_medical.json` `headline.v2_wait.test`. Cost per claim × 300 equals the B3 run cost.

**PAL effect per model** (PAL minus direct, test, run 0; `llm.pal_effect_per_model`):

| Model | v1 points | v2_wait points | Discordant v2_wait (PAL right only / direct right only) | Cost multiple PAL / direct |
|---|---|---|---|---|
| Haiku 4.5 | +63.7 | +62.0 | 190 / 4 | 6.06 |
| Opus 5.5 | +3.0 | +2.3 | 9 / 2 (unadjusted exact p 0.065; v1 0.012) | 2.42 |
| Fable 5.2 | +0.3 | −0.3 | 0 / 1 | 2.91 |
| Sonnet 5.5 | −5.0 | −5.0 | 2 / 17 | 1.51 |
| Sonnet 4.6 | −5.7 | −5.7 | 24 / 41 | 2.05 |
| Haiku 5.5 | −4.0 | −3.3 | 20 / 30 | 2.14 |

The addendum's "lowers Fable 5.2" holds on v2_wait only. On v1 PAL is +0.3 for Fable 5.2, one claim, p 1.0. The p-values are unadjusted and descriptive; the paired test family is O1a's.

**LLM timing on record elsewhere (not per claim; not used in the table):** `runs/b4_scaled/results.json` records `wall_clock_minutes` 37.31 for the September B4 run (1,600 calls made, 8 parallel workers, OpenRouter). That is throughput for older models, not latency for the B3 models.

## Viva answers

**(5) What does this cost per claim?**
The engine makes no API call. It takes about 0.1 ms per claim on a desktop CPU, or 0.6 ms including parsing the policy specification and running the gate (median of 30 passes over the 300 test claims; `results/cost_latency_per_claim.json`). The language-model configurations cost US$0.0003 to US$0.0395 per claim at batch prices, which is Rs 0.03 to Rs 3.72 at Rs 94.04 per US$ (12 Nov 2026). Standard interactive pricing would double this. The most accurate configuration, Fable 5.2 direct, costs Rs 1.28 per claim and still makes one catastrophic error in 300 on the current keys. PAL roughly doubles to sextuples the cost (1.5 to 6.1 times) and helps only Haiku 4.5 (+62 points) and Opus 5.5 (+2.3). We did not record LLM latency, because the runs went through the asynchronous batch interface.

**(6) Are 7.2 and 7.5 measuring the same thing?**
No. 7.2 asks whether a model can compute the payout. 7.5 asks whether a checker detects a payout that is incorrect. They also use different models, prompts and claims. 7.2 uses the November models (Fable 5.2, Opus 5.5, Sonnet 5.5, Sonnet 4.6, Haiku 5.5, Haiku 4.5) with four methods on the 300 B3 test claims. 7.5 uses chain-of-thought drafts from the September study by Haiku 4.5 and Gemini 2.5 Flash-Lite on 100 claims from the earlier generator, 47% and 52% correct (`runs/b4_scaled/results.json`, `providers`; `docs/PAPER_FACTS.md` §7). Those models were the ones used throughout the September studies, and their error rate gives 53 and 48 incorrect drafts on which to measure detection. For that reason 7.5 now leads with the miss and false-alarm rates (71.7% and 87.5% detected, 0 of 99 false flags), and the 38- and 42-point gains are reported only as an upper bound.

## Terminology

| Old | New | Reason |
|---|---|---|
| "exact-match accuracy" / "exact match" (Fig 7.3, abstract) | "agreement within Rs 1 with the reference answers" | "exact" with a Rs 1 tolerance is a contradiction (J) |
| "older models", "one provider's model" | "Claude Haiku 4.5", "Gemini 2.5 Flash-Lite" | H8: name the models |
| "capability gate fired", "pre-registered" | "met the stopping criterion in the pre-specified analysis plan" | J standard terms |
| "the best language-model configuration", "best configuration" | "the three highest-scoring configurations" | G2 / H4: the top cells are not statistically separable (v1 Fable 5.2 PAL v. Opus 5.5 PAL p_BH 0.651) |
| "wrong Anthropic / Google drafts" | "incorrect Haiku 4.5 / Gemini 2.5 Flash-Lite drafts" | names; neutral wording |
| "the method decides almost everything" | "The prompting method had a large effect" | J: informal phrase |

## Records

**HEADLINE_NUMBERS**: add to `### B3 fresh claims` after N-B3-13 (same columns: ID | Number | n / interval | Notes):

```
| N-B3-14 | **Engine cost and latency (review C3, 28 Nov):** no API call; **0.099 ms per claim** (median of 30 passes over the 300 test claims; pass means 0.084 to 0.269 ms), **0.628 ms** with parsing the policy specification and claim and running the gate (0.582 to 0.776). Engine v. its own reference 300 / 300 on v1 and v2_wait (true by construction) | 300 claims × 30 passes; i9-12900K, shared machine | `results/cost_latency_per_claim.json` → `engine`; `python scripts/cost_latency_per_claim.py --repeats 30`; synthetic |
| N-B3-15 | **Cost per claim, LLM arms (test, run 0):** run cost / 300 at Message Batches prices (50% of standard): from **US$0.0003** (Haiku 5.5 direct, low effort) to **US$0.0395** (Fable 5.2 PAL); Fable 5.2 direct 0.0136, Opus 5.5 PAL 0.0153, Sonnet 5.5 direct 0.0044, Haiku 5.5 structured 0.0006, Haiku 4.5 direct 0.0006. Rs at 94.04 per US$ (ECB reference rate 12 Nov 2026, api.frankfurter.dev): Rs 0.03 to Rs 3.72. Effort cells (direct), v2_wait / US$ per claim: Opus 5.5 low 0.973 / 0.0054, high 0.970 / 0.0066; Sonnet 5.5 low 0.773 / 0.0041, medium 0.727 / 0.0042; Haiku 5.5 low 0.590 / 0.0003. **LLM seconds per claim: not recorded** (batch API; rows store no timing) | 27 arms × 300 | `results/cost_latency_per_claim.json` → `llm.arms`; same command |
| N-B3-16 | **Cost and benefit, v2_wait (current) [v1]:** agreement / gap to engine (pts) / catastrophic / MAE Rs / US$ per claim. Fable 5.2 direct 0.997 [0.987] / 0.3 / 1 [4] / 506 [2,280] / 0.0136; Fable 5.2 PAL 0.993 [0.990] / 0.7 / 2 [3] / 905 [1,881] / 0.0395; Opus 5.5 PAL 0.980 [0.983] / 2.0 / 3 [2] / 1,889 [925] / 0.0153; Sonnet 5.5 direct 0.977 [0.973] / 2.3 / 5 [6] / 1,385 [2,235] / 0.0044; Haiku 5.5 structured 0.750 [0.767] / 25.0 / 42 [37] / 11,815 [9,029] / 0.0006; Haiku 4.5 direct 0.080 [0.080] / 92.0 / 196 [195] / 61,617 [58,852] / 0.0006. All 27 arms in the file. The gap is to the engine's own reference (applied rule set), not to a true settlement | 300 claims | same file; reproduces `B3_results.md` (v1) and `b3_rescore_medical.json` (v2_wait) |
| N-B3-17 | **PAL effect (PAL − direct), v2_wait [v1], cost multiple:** Haiku 4.5 +62.0 [+63.7] pts, 6.06×; Opus 5.5 +2.3 [+3.0], 2.42×; Fable 5.2 −0.3 [+0.3], 2.91×; Sonnet 5.5 −5.0 [−5.0], 1.51×; Sonnet 4.6 −5.7 [−5.7], 2.05×; Haiku 5.5 −3.3 [−4.0], 2.14×. Discordant pairs in the file | 300, paired | `llm.pal_effect_per_model`; p-values unadjusted, descriptive (paired family: O1a) |
```

When the lead records 00003 as confirmed (RUN_NEXT item 1), N-C3-1d's v2_both "39 / 40" becomes 40 / 40. **On this branch `results/b3_handcalc.json` still has v2_both 39/40** (`v2.v2_both.engine_v_adjudicated.differ` = 00003, status "listed for the owner and Amey to confirm").

**PAPER_FACTS §7**: append to the B4 scaled row, or add a sentence under the table:

```
B4 scaled drafts (the drafts Section 7.5 checks): `anthropic/claude-haiku-4.5` and `google/gemini-2.5-flash-lite`, chain-of-thought prompt `COT_FOR_SAMPLING` with `COVE_SYSTEM`, temperature 0.0, max_tokens 4,000, 100 claims from `generate_corpus(seed=11, version=1)` (not the B3 sets); drafts 47 / 100 and 52 / 100 within Rs 1 (`runs/b4_scaled/results.json`, 2026-09-24 13:12 UTC; `scripts/run_b4_scaled.py` l. 189-217).
```

**PAPER_FACTS §9 or §12**: one line: "Engine latency: 0.099 ms per claim, 0.628 ms with parsing and the gate (N-B3-14). LLM latency: not recorded for B3 (batch API)."

**LIMITATIONS**: add under the evaluation threats: "Language-model latency was not measured. The B3 runs used the asynchronous Message Batches API, which records no per-request timing, so the latency comparison in Table 7.X is the engine's measured time against 'not recorded'. Costs are batch prices (half the standard price) computed from token counts and the price table in `bima.llm.anthropic_direct`, not from an invoice."

**PROGRESS** (one line): "28 Nov, RC: review C1-C4, O1b, X14, H4, H7-H9. Cost and latency per claim (`results/cost_latency_per_claim.json`; engine 0.1 ms, LLM US$0.0003 to US$0.0395 per claim, latency not recorded); paper edits in `reports/review/RC.md`; no API spend."

TASKS / FEATURES / REPORT_FOR_REVIEW: none.

## Blocked

1. **00003 confirmation in the record** (lead, 2 minutes). Record the owner's RUN_NEXT item 1 decision in `results/b3_handcalc.json` (re-run `scripts/import_handcalc.py` with the confirmation). v2_both then reads 40/40, and the paper can say "40 of 40 on both medical readings". Until then the paper text above says only the waiting-period reading (40/40) and the keyword reading (39/40).
2. **Fable 5.2 CoT and structured** (RP, running). When RP lands, add its two rows to Table 7.X and N-B3-16. Run `python scripts/cost_latency_per_claim.py` after adding RP's label to `LABELS`; the script asserts 300 rows per cell.
3. **LLM latency**, if the owner wants a measured number (owner decision, paid). It would need a small interactive (non-batch) timing run, for example 20 claims × the three top configurations, under `R_review`. The batch runs cannot provide it. Not done here: no paid calls in my scope.
