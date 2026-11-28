# Addendum to the examiner-review prompt (owner, 28 Nov)

Read this together with `REPORT_REVIEW_PROMPT.md` (the examiner findings). The submitted report is `docs/paper/end_sem/Bima_Sahayak_Report_Pages_7-23.pdf`. It adds owner questions and report errors that the examiner list does not cover. Every number below was read from `reports/HEADLINE_NUMBERS.md` and `reports/B3_results.md` on `main` (28 Nov); check each against the result file before using it. B3 now has two key sets: the original keyword keys (v1, what the report used) and the medical keys (v2_wait, the owner's 28 Nov decision; `results/b3_rescore_medical.json`). Report both, with v2_wait as the current reading.

**Budget for this work:** $25 for new API calls (replace `[SET BUDGET]` with this). GPU runs on the RTX A4000 need no approval.

## 1. Owner questions to answer in the paper

### 1a. Fable 5.2: PAL and direct must both be shown (extends C4, G2)

Both were run. v1 keys (in the report): Fable 5.2 PAL 0.990 [0.971, 0.997], direct 0.987 [0.966, 0.995]. Medical keys (v2_wait): direct 0.997 [0.981, 0.999], PAL 0.993 [0.976, 0.998]. Table 7.1 shows only PAL.

- Replace Table 7.1 with the full test-set grid (22 model × method cells: Fable 5.2, Opus 5.5, Sonnet 5.5, Sonnet 4.6, Haiku 5.5, Haiku 4.5) on both key sets, with Wilson intervals, catastrophic errors, MAE and cost per claim.
- Report the McNemar + BH tables (v1: `reports/B3_results.md`; v2_wait: 45 of 50 pairs significant). On v1, Fable 5.2 PAL v. Opus 5.5 PAL is +0.007, p_BH 0.651. Drop "best" everywhere; the top configurations are statistically indistinguishable.
- Add Fable 5.2 PAL v. Fable 5.2 direct as a paired McNemar test (stored predictions, no new calls).
- Fable 5.2 has no CoT or structured arm. Run both on the 300-claim test (estimate from the PAL and direct costs, about $10 to $20 together; write the estimate down first), so every frontier model has all four methods. Commit the design amendment before the first call. Score on both key sets.
- Name every model ever run on settlement in one appendix table (from `docs/PAPER_FACTS.md` §7 and `docs/MODEL_LADDER.md`): Sep pilot Haiku 4.5, Gemini 2.5 Flash-Lite, GPT-5-nano (empty output on 89% to 100% of calls, excluded); 150-claim study Haiku 4.5 and Flash-Lite (these are Figure 7.3's "older models", H8); 22 Oct ladder, seven Claude models incl. Fable 5.1 and Opus 4.5; holdout; B3.

### 1b. How much the deterministic approach adds over LLMs

The owner wants the gain stated plainly. Put one table in Section 7 with, per configuration: agreement with the reference, the gap to the engine in points, catastrophic errors, MAE, cost per claim and seconds per claim (C3). Cost per claim = run cost / 300 from `B3_results.md`. Medical keys (v2_wait):

| Configuration | Agreement | Gap to engine | Catastrophic | Cost per claim |
|---|---|---|---|---|
| Fable 5.2 direct | 0.997 | 0.3 pt | 1 | $0.0136 |
| Fable 5.2 PAL | 0.993 | 0.7 pt | 2 | $0.0395 |
| Opus 5.5 PAL | 0.980 | 2.0 pt | 3 | $0.0153 |
| Sonnet 5.5 direct | 0.977 | 2.3 pt | 5 | $0.0044 |
| Haiku 5.5 structured (best Haiku 5.5) | 0.750 | 25.0 pt | 42 | $0.0006 |
| Haiku 4.5 direct | 0.080 | 92.0 pt | 196 | $0.0006 |

Also state the PAL effect per model with its cost: it adds 62 points for Haiku 4.5 and 2.3 for Opus 5.5, and lowers Fable 5.2, Sonnet 5.5, Sonnet 4.6 and Haiku 5.5, while costing 1.5 to 6 times more per claim. The deterministic engine is the cheaper way to remove the arithmetic from the model.

Rules for writing it:

- The engine's 100% is agreement with its own reference, so the "gap" is a gap to the applied rule set, not to the truth (A1). Say so in the table caption.
- The evidence that is not circular: engine v. the two authors' adjudicated manual answers, 40 / 40 within Rs 1 on the medical waiting-period reading (N-C3-1d), 39 / 40 when sub-limits are also matched medically (claim 00003 pending the authors' confirmation), 39 / 40 on the original keyword reading (N-C3-1c).
- Add the gate's effect on LLM drafts as the second measure of what the deterministic layer adds: wrong drafts caught 38 / 53 and 42 / 48, 0 / 99 false flags (B4-1, B4-2), with B4-u stated as an upper bound only.
- Measure engine latency per claim locally (free) and LLM latency from stored timings if recorded; otherwise say not recorded.

### 1c. Legal encoders, GBM and small language models

What was used (state it in Sections 5.6 and 7.6; today the report names Legal-BERT and InLegalBERT only in related work):

- Entailment (A3 v3): ModernBERT-large 0.727, bert-base 0.699, InLegalBERT 0.696, legal-bert 0.695, InLegalBERT+ContractNLI 0.685 (N-A3-1, N-A3-2). R2 transfer study: bert-base, InLegalBERT, legal-bert, ModernBERT (L-R2a to c).
- Outcome model: LightGBM, LightGBM + TF-IDF, logistic regression, majority (B2-1, B2-2).
- Small models: Qwen2.5-0.5B, Qwen2.5-3B and SmolLM3-3B, only for the contamination tests (C6, C6b, N-B8-5).

What is missing, and should be run (GPU, no API cost):

1. **Local open small language models on the settlement task.** At least two instruction-tuned models that fit the A4000 (for example Qwen2.5-7B-Instruct and Llama-3.1-8B-Instruct, or a Phi or Gemma model of similar size), PAL and direct, on the same 300 test claims, same prompts, temperature 0. This answers "could a model that runs offline on a laptop do this?" and gives the cost-free end of the comparison. Pre-specify the design first.
2. **Legal encoders on B6 clause flags.** Fine-tune InLegalBERT and legal-bert with the B6 recipe and report them next to ModernBERT-large on the adjudicated human test set.
3. GBM for settlement is not a sensible baseline (settlement is rule arithmetic, not a learned mapping); say this in one sentence if asked, and do not run it.

## 2. Report errors the examiner did not list (check, then CHANGE)

1. **Overpayment detection is overstated.** Text says the gate caught "all at +50% and above" and Figure 7.5 shows 176/176 at ≥ +50%. HEADLINE G2: +50% is 161 / 176 and +100% is 171 / 176. Fix the text and figure.
2. **Entailment is out of date.** Table 7.3 says 3-shot Haiku 5.5 0.745 and "no difference survives correction". Since 27 Nov the best prompted arm is 3-shot Opus 5.5 0.793, and every fine-tuned encoder is below it after BH (N-A3-8, N-A3-9). F8 needs the new numbers.
3. **Hand checks were done by two people.** The report says "a single reader" (7.2, Limitation 5, Discussion). C3: both authors worked the 40 claims independently and adjudicated; engine v. adjudicated 40 / 40 on the medical keys (N-C3-1d). C4: two annotators, kappa 0.49 to 0.89, 34 of 36 disputes adjudicated (N-C4-1, N-C4-6). Rewrite A3's answer from this.
4. **Clause flags.** Replace 0.368 with the adjudicated result: macro-F1 0.347, and the zero-shot Sonnet 5.5 baseline 0.393 scores higher; no flag has a supported threshold (N-B6-8b, N-B6-11b, N-B6-12b). This settles F2: clarity flags are shown only as "possible", or removed from the feature list.
5. **The corpus is now public.** The report says "nothing has been released" and "any release requires written permission". It is on Hugging Face since 28 Nov, research use only, ID-shaped numbers masked (N-B9-2). Rewrite Section 4.1 and Ethics: permission (professor's, L4), masking, takedown contact, licence statement, and what redaction does and does not cover (I3).
6. **Ambulance.** Table 5.2 and 4.3 say ambulance is missing. The engine now has the ambulance rule (L8b), and 36 of the 300 test claims are ambulance-rule-ambiguous; report results with and without them as `B3_results.md` does.
7. **Stale counts:** 1,952 tests (now 3,043 on the last green run); "23 of 23" bug reverts is current.
8. **E1 is answerable now:** 15,305 = 3,254 health + 11,441 life + 610 other lines (K0).
9. **E7 is answerable now:** the Gemini judge lowered accuracy by 27 points on Anthropic drafts and 29 on Google drafts (B4-4). Add the second row.
10. **E4 is answerable now:** stress set best 0.99 (Sonnet 5.5 CoT and structured), no model 100% (N-B3-7).
11. **Missing results that answer I1 (no Hindi evaluation, agentic claims):** the A1 advisor and explainer evaluations, including 50 Hindi/Hinglish explainer questions and Hindi dialogues (N-A1-4, N-A1-6, N-A1-17, N-A1-18); voice on 30 real clips (15 Hindi) with the adaptation study (N-A1-15, N-V-1 to N-V-6); the fact lock as a detector, F1 0.806 on unseen replies (N-A1-19); the manual letter review C7 (16 / 30 fine). Add a short subsection, or an appendix, and use them in the I1 answer. State that the orchestrator models did not pass the pre-specified bar and the shipped path is the template.
12. **A4 wrongful-deduction detection:** 122 / 123 found, none flagged wrongly, F1 0.996, on synthetic bills. Add with counts.
13. **Typed bill and medical matching (owner decisions, 28 Nov, both built):** report B3, B7, A4 and C3 on both key sets with the moved claims listed (N-B3-11 to N-B3-13, N-B7-7, E5b, N-C3-1d), and add the medical-match table (34 groups, ICD-10) to Methods.
14. **C2 answer:** the 7.5 drafts came from the September B4 runs with Haiku 4.5 and Gemini 2.5 Flash-Lite (`docs/PAPER_FACTS.md` §7), not from the 7.2 frontier models. Say so and lead 7.5 with miss and false-alarm rates.

## 3. Output

Follow `REPORT_REVIEW_PROMPT.md`'s "What to give me back". Put this addendum's items in the same response log with IDs O1a to O1c and X1 to X14. Also put the cost-and-benefit table of 1b in `reports/HEADLINE_NUMBERS.md` and the paper.
