# Response to the examiner review (28 November 2026)

Assembled by the lead's assembler on branch `lead/assemble` from the review agents' files in `reports/review/`:
S1, RA, RAW, RB, RC, RD, RF, RJ, RP (with `RP_tables.md`, `model_ids_table.md` and the design files
`A2_design.md`, `RB_gate_error_types_design.md`, `RB_gate_v2_design.md`, `RP_design_amendment.md`). Two agents are
still running: **RSLM** (local small language models on settlement, addendum §1c item 1) and **RENC** (legal encoders
on B6 clause flags, §1c item 2). Their results go where this file says **Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 0.3% (direct) and 1.9% PAL on a partial 268 claims (results/b3_local_slm.json; reports/review/RSLM.md)** or **[RENC result]**.

The order follows `REPORT_REVIEW_PROMPT.md` "What to give me back": (1) response log, (2) paper changes, (3) new
evidence, (4) viva answer sheet, (5) terminology table, (6) blocked items. Addendum items are O1a to O1c and X1 to X14.

Decisions the lead fixed before assembly, applied throughout:
- Gate v1 stays the reported gate (RB Option A); gate v2 is described as a recomputation check.
- C3 claim 00003 is confirmed at Rs 45,000 under the medical sub-limit: engine v. adjudicated 40/40 on both medical
  readings, 39/40 on the keyword reading (`results/b3_handcalc.json`). Amey is still to check the one rule: the
  sheet's disease keywords mean the disease, not the literal word; it decides 00093 and 00003.
- Fable 5.2 structured JSON and the timed latency sub-run are blocked by API credit (RP).
- The bug-revert claim is written "30 numbered silent failures, each re-introduced and caught" with
  "[lead: confirm after the final harness run]"; the test count is "3,653 tests pass (3,647 in the full sharded run at 93cd8a3 plus the 6 RSLM tests run on the merge), 2 skipped; ruff clean; 31 of 31 bug reverts caught", restated by the lead after the final
  suite.
- Key sets: v1 (keyword match, what the report used) and v2_wait (medical match, current) are both reported, v2_wait
  as current; v2_both is mentioned with the caveat that the models' sheets stated a keyword test for sub-limits.

No paid call was made in assembly. Paid spend in the review round: $10.38 (RP, Fable 5.2 chain-of-thought).

## 1. Response log

One row per finding. "File" is the agent file under `reports/review/` with the full answer, evidence and commits.
"See X" marks a finding answered under another ID. Paper edits are the P-numbers of section 2.

| ID | Action | What was done | Evidence | Status | File |
|---|---|---|---|---|---|
| A1 | DEFEND + CHANGE | No standard outside the project adjudicated the engine; the reference answers are its output, so its 100% holds by construction, and the paper now says so (Fig 7.3, 7.2, Section 8, Limitation 6). Three checks do not come from the engine code: both authors' manual verification of 40 claims (40/40 with the medical match on both readings, 39/40 with the keyword match), rules cited to IRDAI text, and the award sample (A2). P55, P58, P62, P83, P84 | `results/b3_handcalc.json` → `v2`; `reports/A0b_engine_rules.md`; `results/a2_awards_engine_check.json` | Done | RA, S1, RAW |
| A2 | RUN + CHANGE | Design committed before any award was read; seeded sample of 80 health awards (30 corpus-wide, 50 deduction-mention); 11 recomputable (1/30 and 10/50); engine = insurer 5/11, = Ombudsman 5/11; no award states a UIN; 67/80 public-sector Mediclaim not in the library. P18, P63, P83, P84 | `reports/review/A2_design.md` (`6797435`); `results/a2_award_sample.json`; `results/a2_awards_engine_check.json` (`bafc32f`); `reports/A2_awards_engine_check.md` | Done | RAW |
| A3 | DEFEND + CHANGE | Two annotators (the authors) worked the 40 claims independently and adjudicated. Daksh wrote the engine (every commit to `src/bima/engine` is from his account); the record attributes no engine code to Amey. Both worked from the engine's stated rule list, so the check tests the implementation of those rules, not the rules. Amey entered his answers from Daksh's claude.ai account (owner's statement, L2). P58, P84 | `reports/B3_handcalc.md`; `git log -- src/bima/engine`; `AGENT_LEAD_PROMPT.md` L2 | Done; Amey's statement in Blocked 1 | RA |
| A4 | DEFEND + CHANGE | The LLM got a fixed text rendering of the record (`describe_policy`, `describe_claim`) plus the seven-step order, with non-payable lines pre-marked; the engine got the typed `PolicySpec` and `ClaimInput`. So Table 7.1 measures sheet reading, rule application and arithmetic, not extraction. The 11 flags: 3 accident carve-outs, 8 "calculus". Report error found: Opus 5.5 PAL without the 11 is 286/289 = 99.0%, not 100%. P57, P59 | `src/bima/models/deduction_a1.py`; `results/b3_analysis.json` → `test_excl`; N-RA-4 | Done | RA |
| B1 | RUN + DEFEND + CHANGE | Confirmed: on all 176 study claims the correct payout is within Rs 0.39 to 0.66 of B − D_hi, because one policy template fixes every uncertain deduction; +1% missed 71/72 on room-breach claims. Framed as intended (underpayment is the policyholder's risk), with the varied-policy result beside it (−1% flagged on 39/246). P35, P67, P69 | `results/gate_interval_position.json`; `results/gate_error_types_v1icu.json` | Done | RB |
| B2 | CHANGE | Neither bound is a sum: both walk the stage order. Eq. 3 is right as an inequality; its description is replaced by Eq. 3a/3b from `deduction_interval()`. P35 | `src/bima/eval/gate.py` lines 167 to 246 | Done | RB |
| B3 | RUN + DEFEND + CHANGE | The 4,000 controls are 20 more seeds of the first generator (one template), not dev/test/stress; all 4,000 and 560 claims distinct (4,560 distinct), so the Wilson bounds stand at claim level. After the P2 and P2b fixes the gate has 0 false alarms on 7,220 controls including the 300 varied test claims (was 24/300). P67, P84 | `results/gate_interval_position.json` → `controls`; `results/gate_v2_comparison_v1icu.json` | Done | RB |
| B4 | RUN + CHANGE | Design committed first (`ac95fd5`); 20 structural error types on the 300 test claims. Caught: paid repudiations 25/25, wrongful repudiations 246/246, prior SI use 14/14. Missed: sub-limit 54/54, proportionate deduction 60/60, co-pay before deductible 48/56. Gate v2 (recomputation check, not reported as the gate; Option A) catches all 20. P01, P67, P81, P84, P88, P94 | `results/gate_error_types_v1icu.json`; `results/gate_v2_comparison_v1icu.json`; `reports/review/RB_gate_error_types_design.md` | Done | RB |
| C1 | CHANGE | Paragraph at the start of 7.2: LLMs are evaluated to test the design choice and to supply payouts with known errors for the gate. P53 | P53 | Done | RC |
| C2 | RUN (look-up) + CHANGE | The 7.5 drafts are the September B4 study: Haiku 4.5 and Gemini 2.5 Flash-Lite via OpenRouter, chain-of-thought, temperature 0, 100 claims of the first generator; not the 7.2 models or claims, and not chosen for their error rate. 7.5 and Table 7.2 now lead with miss and false-alarm rates. P70, P73 | `runs/b4_scaled/results.json` (`providers`, sha256 `b83a953699823f1a`); `scripts/run_b4_scaled.py` l. 189-217 | Done | RC |
| C3 | RUN + CHANGE | Engine timed locally: 0.08 ms per claim, 0.25 ms with parsing and gate (median of 10 passes). LLM cost per claim = run cost / 300 (US$0.0003 to US$0.0395; Rs 0.03 to Rs 3.72 at Rs 94.04). LLM seconds per claim not recorded (Message Batches); the timed sub-run is blocked by API credit. P62 | `results/cost_latency_per_claim.json` (RP re-run `c87c701`; RC's first run `eb3902f`) | Done; latency BLOCKED (Blocked 2) | RC, RP |
| C4 | DEFEND + RUN + CHANGE | The runs hold 22 of 24 test cells; the table showed 6. Fable 5.2 CoT run (RP, $10.38); Fable 5.2 structured refused by the API (credit), nothing billed. Full grid in Table 7.1. P57, P59 | RC "C4 cell inventory"; `results/b3_review_grid.json` | CoT done; structured BLOCKED (Blocked 2) | RC, RP |
| D1 | RUN + CHANGE | No IRDAI document held prescribes the stage order: a modelling choice. All 30 readable "progressive order" clauses (Care, Niva Bupa) take the deductible before the sum insured, 28 the co-pay too. Examiner's case: Rs 500,000 on the old engine; 8 of the 130 specs are top-ups (all among the 110). Engine change (tests first): typed top-ups take deductible and co-pay before the cap (super top-up deductible aggregate): Rs 700,000. No stored key moves; wording order for all policies would move 18/300 test keys. P30, P33, P34, P84 | `results/review_rd.json` → `d1_*`; `src/bima/engine/claims.py`; `tests/test_engine_topup.py`; `data/reference/cover_types.csv` | Done; owner decision Blocked 11 | RD |
| D2 | DEFEND + CHANGE | Circular 151/06/2020 is not on disk; the 2024 Health MC body does not restate it and lists it as superseded; the 2020 standard product spares medicines only. Warning and range kept. 30 of the 110 standalone products carry the 2020 definition or the differential-billing clause in their own wording; the parser reads the spared heads for none. "29 of 38 (76%)" replaced. P34 | `results/review_rd.json` → `d2_d3_policy_wording_carve_outs` | Done; circular text Blocked 10 | RD |
| D3 | CHANGE | New claim input `hospital_differential_billing` (yes / no / unknown): demo claim Rs 148,275 (yes, unknown + warning naming Rs 71,750), Rs 212,850 (no); the gate interval covers both. P49 | `tests/test_engine_differential_billing.py`; `results/review_rd.json` | Done | RD |
| D4 | RUN + CHANGE | Realistic variant: associated charges at the room ratio 0.5 in the eligible room: bill Rs 169,250, insurer Rs 148,275 in both rooms, policyholder Rs 20,975. Caption caveat. P51 | `results/review_rd.json` → `fig_7_2` | Done | RD |
| D5 | RUN + CHANGE | Annexure I has 146 items (68/37/23/18); the table has 145, ambulance applied by its own rule. List I optional, II-IV subsumed; the engine deducts all four with a reason per list. A consumables rider is not handled (24 of the 110 standalone products offer one). P20, P25, P31, P32, P84 | `results/review_rd.json` → `d5_*` | Done (rider stated as a limitation) | RD |
| E1 | RUN + CHANGE | 15,305 = 3,254 health + 11,441 life + 610 other (508 miscellaneous, 57 fire, 40 motor, 5 none). P21, P22 | `results/review_award_lines.json` | Done | RA |
| E2 | DEFEND + CHANGE | Of 205 distinct PDFs: 130 parsed (69 wordings, 61 CIS), 72 outside health indemnity by content, 3 no text; the 3 travel documents were never part of the gap. The 130 carry 96 distinct UINs (7 none). P20, P23 | `results/v1_step1_parse.json`; `results/spec_product_lines.json` | Done; 4 Care "unclear" documents Blocked 13 | RA |
| E3 | RUN + CHANGE | All 7 missing bugs (22-27, 29) added to `REVERTS` (`0cc01df`; 4 new known-answer tests); each caught one by one. Paper: "30 numbered silent failures, each re-introduced and caught" [lead: confirm after the final harness run]. P65, P96 | `scripts/verify_silent_bugs.py`; tests `86606e5`, `a0c57d2`, `e6a077d`, `2004f28` | Done; full harness run by the lead pending | RA |
| E4 | CHANGE | Stress-set results added: no configuration 100%; highest Sonnet 5.5 CoT 99% [94.6, 99.8] on both matches; only 3 models run. P57 | `results/b3_rescore_medical.json` → `headline.*.stress` | Done | RA |
| E5 | DEFEND + CHANGE | Two different 200-claim sets: B7 (seed 20261120; 600 images, 200 letters) and A4 (seed 20261112; 60 dev / 140 test). Table 4.1 gains the A4 row. P20, P76 | `results/b7_benchmark.json`; `results/a4_claims_eval_text_medical.json` | Done | RA |
| E6 | DEFEND + CHANGE | The 176 are the payable part of a separate 200-claim gate-study set (24 Excl01 repudiations), not of the 300. Repudiations are checked exactly (non-zero payout flagged): T03 25/25, T04 246/246. P20, P67 | `results/gate_interval_position.json`; `results/gate_error_types_v1icu.json` | Done | RB |
| E7 | CHANGE | Second Gemini-judge row added (Gemini 2.5 Flash-Lite drafts: before 52%, after 23%, missed 67%, false alarm 58%). P71, P73, P74 | `runs/b4_scaled/results.json` → `summaries` | Done | RA |
| E8 | DEFEND + CHANGE | Two different sets: the 22 Oct holdout (single-policy generator, seed 20261231, 9,000 rows) and the 11 Nov B3 test set (varied-policy generator, seed 20261111). P56 | `reports/holdout_design.md`; `reports/B3_design.md` | Done | RA |
| E9 | CHANGE | The 7.5 judge is Haiku 4.5 (`anthropic/claude-haiku-4.5`, OpenRouter, temperature 0); Haiku 5.5 is not involved. pass^3 defined at first use. P42, P57, P71, P73 | `runs/b4_scaled/results.json` → `providers` | Done | RA |
| E10 | RUN + CHANGE | Table of model IDs as sent, API and version, temperature, effort, max_tokens per run (Table A.2). 4.4 and the limitation now say what is not recorded (returned snapshot string, default effort, September commits). P27, P84, P93 | `reports/review/model_ids_table.md` | Done | RA |
| F1 | DEFEND + CHANGE | The demo ranks precedents with BM25 only; the 5.6 sentence claiming RRF was wrong. BGE-M3 v. RRF +0.023 [−0.003, +0.050], not established, on an unvalidated proxy. Retrieval moves to Appendix B. P40, P95 | `src/bima/api/models.py` L253-271; HEADLINE B1-1, B1-4, B1-5 | Done | RF |
| F2 | DEFEND + CHANGE | Two things: a rule-based clarity score, and the B6 flags shown only as "possible" (macro-F1 0.347 [0.229, 0.435], below zero-shot Sonnet 5.5 0.393; no supported threshold, 0 shown as a flag). P40, P41, P95 | `results/b6_gold_scores.json`; N-B6-8b, N-B6-11b, N-B6-12b | Done | RF |
| F3 | DEFEND + CHANGE | Shown only on the appeal screen as "Model estimates: not a decision", with caveats and a sensitivity list; letter unchanged by it (tests). Time split: raw models at or below the test-years majority; isotonic-calibrated LightGBM 0.963. Moved to Appendix B. P95 | `reports/A5_appeal.md` 6.3; `tests/test_appeal_estimates.py`; `results/b8_b2_time_split.json` | Done | RF |
| F4 | RUN + CHANGE | Git cannot show the corrections came only from dev failures: the split, the untuned run (test rows included) and the corrections were committed together (`bb0d1cd`). Every test failure kind but one also occurs on dev; the exception (1 case in 200) had no correction aimed at it; C152 left unfixed. Wording: "corrections made using the development set; the test set was scored both times". P76 | `results/review_f4_failure_kinds.json`; commits `bce03dc`, `bb0d1cd` | Done | RF |
| F5 | DEFEND + CHANGE | Acknowledged: parser precision (45/50), the silver set and the redaction labels rely on models; the 7.5 finding is narrower (LLM judges where a deterministic check exists). Table 7.3 and Limitation 2 name the labeller. P76, P84 | HEADLINE V1-3b, N-R6-1, N-R6-10, P-1 | Done | RF |
| F6 | DEFEND + CHANGE | Offline: typed or PDF-text bills by rules, photos by local OCR + rules (204/600 as run); no language model runs offline; Hindi/Hinglish questions by a template path (40/50, then 18/50). Vision reader, model replies and voice need keys. P41 | `src/bima/bills/reader.py`; `src/bima/assistant/explain.py`; `docs/LAPTOP_SETUP.md` | Done | RF |
| F7 | DEFEND + CHANGE | No spec was built by hand: the rule-based parser produced all 130. Validation: executability, field precision 45/50, silver set P 0.741, R 0.514, F1 0.607 (21 policies). The B3 claims use generated policies, so parser errors do not enter Table 7.1. P76, P82, P84 | `scripts/parse_health_wordings.py`; N-R6-8b, N-R6-10 | Done | RF |
| F8 | RUN (existing) + CHANGE | Best prompted arm now 3-shot Opus 5.5 0.793; every fine-tuned encoder below it after BH; "fine-tuning beats prompting" not supported. Kept because the demo runs offline on a CPU. P95 | `results/a3_v3.json`; N-A3-8, N-A3-9 | Done | RF |
| F9 | DEFEND + CHANGE | Contamination can be neither shown nor excluded (Qwen2.5-3B p = 0.0105; SmolLM3 replication p = 0.102); affects only award-based components; the settlement claims were generated in 2026. P95 | HEADLINE C1, C2, C6, C6b, N-B8-5 | Done | RF |
| G1 | RUN + CHANGE | McNemar + BH reported: between models within method, 50 pairs, 43 (v1) / 45 (v2_wait) significant; with the Fable 5.2 CoT arm, 55 pairs, 46 / 48. Within model across methods (post hoc) 15 / 14 of 31. P57 | `results/review_b3_stats.json`; `results/b3_review_grid.json` | Done | RA, RP |
| G2 | RUN + CHANGE | Wilson CIs on every Table 7.1 row, both key sets; "best" dropped everywhere. Fable 5.2 v. Opus 5.5 PAL p_BH 0.65 (v1), 0.13 (v2_wait); direct p_BH 0.008 / 0.0006. P01, P57, P59, P60, P88 | same | Done | RA, RP |
| G3 | RUN + CHANGE | Sonnet 5.5 low v. medium not significant after BH (31 v. 16, p_BH 0.072 v1; 0.106 v2_wait); both far below default (p_BH < 1e-6); 0 thinking tokens at both. P61 | `results/review_b3_stats.json` → `effort_direct` | Done | RA |
| H1 | CHANGE | "All data used are public" replaced by what the data is and where personal data is handled. P19 | P19 | Done | RF |
| H2 | CHANGE + DEFEND | Source described neutrally (123 live, 346 Internet Archive; Mediclaim books located by requesting file names that follow the site's pattern). The repository does not support the datasheet's "robots.txt checked first, rate-limited" (6 parallel requests, no delay); the paper does not repeat it. P21. Datasheet, Hugging Face card, datasheet copy and manifest now carry the owner's wording (six parallel requests, no delay, robots.txt not checked at the time) and the robots.txt status (404 on 28 Nov 2026); Ethics P86 states both | `src/bima/acquisition/cio_probe.py`; `data/manifests/cio_books_manifest.csv`; `docs/AWARD_CORPUS_DATASHEET.md`; Hub revision `484d3b4` (`results/review_ahf_hf_card.json`, HEADLINE N-B9-3) | Done (AHF) | RF (wording also RJ), AHF |
| H3 | CHANGE | Name and policy-number counts moved from 4.1 to Ethics. P21, P86 | P21, P86 | Done | RF |
| H4 | CHANGE | Abstract and Conclusion lead with the engine and the gate; "best" removed; the judge summary replaced by measured rates (CoVe detected 81% to 87%). P01, P88 | `results/b4_gate_detection.json`; `results/cost_latency_per_claim.json` | Done | RC |
| H5 | CHANGE | Contamination paragraph moved from 2.6 to Appendix B; "this describes our search, not proof that none exists" cut. P14, P15, P95 | P14, P15 | Done | RF, RJ |
| H6 | CHANGE | Both diary sentences cut (5.4, 7.4). P35, P67 | P35, P67 | Done | RB |
| H7 | CHANGE | Rewritten as a neutral finding plus the stopping criterion. P56 | P56 | Done | RC |
| H8 | CHANGE | "Older models" named (Haiku 4.5, Gemini 2.5 Flash-Lite; 150 claims, 24 Sep); figure kept in the body; every model ever run on settlement in Table A.1. P54, P55, P92 | HEADLINE A1-1 to A1-5; `docs/PAPER_FACTS.md` §7 | Done | RC, RP |
| H9 | CHANGE | Opus 5.5 / Haiku 5.5 low-effort sentence moved to a footnote with the thinking-token counts. P61 | `reports/B3_results.md` M2/M3 | Done | RC |
| H10 | CHANGE | Line-item withdrawal kept once, in Table 7.4. P72 | P72 | Done | RB |
| H11 | CHANGE | 7.7 (now 7.8) condensed to one paragraph; defect list to Appendix C. P78, P96 | `docs/EXPLAINED.md` §8 | Done | RF (wording RJ) |
| H12 | CHANGE | Table 7.3 keeps the components the product relies on; entailment, outcome, retrieval, clause flags and contamination move to Appendix B; Contribution 4 reworded. P11, P75, P76, P95 | P11, P76 | Done | RF |
| H13 | CHANGE | 5.7 separates evaluated features from built-but-unevaluated ones (claim-form filler, porting advisor, clarity score). P41 | P41 | Done | RF (wording RJ) |
| H14 | CHANGE | 1.1 says the fact lock checks presence in the fact record, not correct use. P08 | P08 | Done | RF, RJ |
| H15 | CHANGE | Point kept, phrased plainly: the manual reference values check the arithmetic and the reading of the sheet, not the rules. P83 | P83 | Done | RF, RJ |
| H16 | CHANGE | See E10 (the limitation now points to Table A.2 and names what is not recorded). P84 | see E10 | Done | RA, RF |
| I1 | CHANGE + DEFEND | The only component that decides its own next step is the orchestrator (chooses tools, records profile values, asks follow-ups; at most 5 tool rounds); it failed its pre-specified criteria in three tests, so the template path ships. Evidence for Indian users is synthetic Hindi/Hinglish sets and 30 real voice clips; no user study. New 7.7; title change proposed. P77, P101 | HEADLINE N-A1-1, N-A1-4, N-A1-6, N-A1-16, N-A1-19, N-A1-21 to 27, N-A1-15, N-V-1 to N-V-4 | Text done; title BLOCKED (Blocked 4) | RF |
| I2 | CHANGE | New 2.7: Bima Bharosa (from the PPI Master Circular 2024, p. 135, local copy) and Insurance Samadhan (home page, robots.txt allows `/`). P16, P91 | `data/manual/irdai/regulations/Master_Circular_on_Protection_of_Policyholders_Interests_2024.pdf` p. 135 | Done | RF |
| I3 | CHANGE | Ethics rewritten: collection, supervisor's permission, publisher's rights not cleared, Hugging Face release, masking, takedown contact, licence statement, redactor recall 0.835 and what the shipped index holds. P86 | `docs/PERMISSIONS.md`; `results/b9_upload.json`; `results/review_i3_bm25_index_tokens.json` | Done | RF |
| I4 | RUN (partial) + BLOCKED | CIO Annual Report 2024-25: all lines received 53,102 (p. 34), health 32,655 (p. 40); Fig 1.1's 53,184 and 71% not found; IRDAI Annual Report not in the repository. P03 | `data/raw/cio_awards/annualreports__AnnualReport2024-2025.pdf` | BLOCKED (Blocked 6) | RF |
| I5 | CHANGE + BLOCKED | Code availability statement, author contributions draft, "our" declaration, Acknowledgement fixes. Repository is private. Certificate page, signatures, dates, lists of figures and tables are in the owner's document. P97 to P100 | `git remote -v`; PROGRESS | Text done; front matter BLOCKED (Blocked 3, 5) | RF, RJ |
| J-term | CHANGE + DEFEND | Every term of the examiner's J table replaced where it appears, plus about 20 more found in the full pass (demo claim, holdout, planted-mutant, FA, oracle, rule inventory, ...); standard terms kept and defended (metamorphic relation, mutation testing, held-out set, silver-standard, LLM-as-a-judge, pass^k, exchangeability test, design effect, Wilson interval). Section 5 table | RJ E05 to E89 → P-blocks | Done | RJ |
| J-def | CHANGE | Policy specification, consistency gate and fact lock each defined once (P29, P37, P38); plain prose elsewhere (5 PolicySpec uses, 4 gate names unified). | P08, P09, P24, P28, P29, P36 to P38 | Done | RJ |
| J-pat | CHANGE + DEFEND | "X, not Y": 17 counted, 12 rewritten, 3 limitation sentences kept, 2 kept as real contrasts (decision support in 2.1; Eq. 3 as a consistency test). Aphorism, personified abstractions, set-up-then-twist, self-conscious framing, repeated hedges (the synthetic-reference caveat now 4 times, not 7), diary lines and sweeping summaries rewritten. No banned vocabulary, em dashes or rhetorical questions remain. | P02, P04 to P07, P12, P13, P34, P69, P70, P80, P89, P90 | Done | RJ |
| J-cur / J-num | CHANGE | "Rs." → "Rs" (14 occurrences); Indian grouping → international (261,000; 148,275; 212,850; 32.6 million); Fig 4.1 ticks; decimals → percentages in 7.2. | P03, P22, P42, P46 to P51, P56 | Done | RJ |
| J-model | CHANGE | Provider or partial names → model names (Haiku 4.5, Gemini 2.5 Flash-Lite, Haiku 5.5, Sonnet 5.5, Opus 5.5) in 18 figure and table labels, 2 table cells and 5 sentences. | P54, P55, P70, P71, P73, P74, P76 | Done | RJ |
| J-head | CHANGE | Question heading 7.2 and four more headings (2.6, 4.4, 7.4, 7.8) made descriptive. | P14, P26, P52, P66, P78 | Done | RJ |
| J-decl / J-ack | CHANGE + BLOCKED | "my" → "our"; "Regards" removed; two generic phrases replaced; pages 1 to 6 not supplied. | P97, P98 | Owner applies (Blocked 3) | RJ |
| J-cite | CHANGE | pass^3 defined with τ-bench's pass^k; self-consistency and chain-of-verification cited. | P42, P71, P73, P91 | References to verify (Blocked 9) | RJ |
| O1a | RUN + CHANGE | Full grid (23 cells run + Fable 5.2 structured "not run") on both key sets with Wilson, catastrophic, MAE, cost; McNemar + BH (50 and 55 pairs); Fable 5.2 PAL v. direct paired p = 1.0; Fable 5.2 CoT paid run (295/300 v1, 298/300 v2_wait, $10.38); models appendix. P57, P59, P60, P92 | `results/b3_review_grid.json`; `results/b3_review_fable52_llm_cot.json`; `reports/review/RP_tables.md`; design `62e63b1` | CoT done; structured BLOCKED (Blocked 2) | RP |
| O1b | RUN + CHANGE | Cost-and-benefit table (Table 7.1b; HEADLINE "Examiner review" section), PAL effect per model with cost multiple, and the two non-circular measures (manual verification; gate on drafts, B4-u as upper bound only). P62 | `results/cost_latency_per_claim.json` → `llm.arms`, `pal_effect_per_model`, `engine` | Done | RC, RP |
| O1c | CHANGE | 5.6 names every encoder, the GBM arms and the small LMs used; placeholders for the new runs. P40, P95 | N-A3-1, N-A3-2, L-R2a to c, B2-1, B2-2, C6, C6b, N-B8-5 | Text done | RF |
| O1c-1 | RUN | **[RSLM placeholder]** Local open instruction-tuned models on the 300 test claims, PAL and direct (agent RSLM, GPU, no API cost). | **Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 0.3% (direct) and 1.9% PAL on a partial 268 claims (results/b3_local_slm.json; reports/review/RSLM.md)** | Running | RSLM (pending) |
| O1c-2 | RUN | **[RENC placeholder]** InLegalBERT and legal-bert on B6 clause flags with the B6 recipe, on the adjudicated human test set. | **[RENC result]** | Running | RENC (pending) |
| O1c-3 | DEFEND | GBM for settlement not run: settlement is rule arithmetic, not a learned mapping; one sentence if asked (viva). | addendum §1c item 3 | Done (no run, by decision) | assembler |
| X1 | CHANGE | +50% is 161/176 and +100% 171/176, not "all at +50% and above"; text fixed and Figure 7.5 specified with eight bars. P67, P68 | `results/gate_study.json` → `perturbation`; `results/gate_interval_position.json` | Done; figure redraw Blocked 5 | RB |
| X2 | CHANGE | See F8. | see F8 | Done | RF |
| X3 | CHANGE | All "single reader" lines rewritten (7.2, Discussion, Limitation): C3 two authors, independent, adjudicated; C4 two annotators, kappa 0.488 to 0.893, 34 of 36 disputes adjudicated. P58, P83, P84 | `results/b3_handcalc.json`; `results/b6_gold.json` | Done | RA |
| X4 | CHANGE | See F2. | see F2 | Done | RF |
| X5 | CHANGE | 4.1 and Ethics rewritten for the public release (with H2, H3, I3). P21, P86 | `results/b9_upload.json` | Done | RF |
| X6 | CHANGE | 4.3 says ambulance is a separate engine rule; 36/300 test and 12/100 stress claims affected, reported with and without them. Merged with D5. P25, P57 | `results/engine_rule_impact.json` | Done | RA, RD |
| X7 | CHANGE | Test count and bug reverts restated: "3,653 tests pass (3,647 in the full sharded run at 93cd8a3 plus the 6 RSLM tests run on the merge), 2 skipped; ruff clean; 31 of 31 bug reverts caught" (lead restates after the final suite) and 30/30 [lead: confirm after the final harness run]. P65 | lead decision; HEADLINE G8b, N-RA-7 | Pending the lead's final runs | RA |
| X8 | RUN + CHANGE | See E1. | see E1 | Done | RA |
| X9 | CHANGE | See E7. | see E7 | Done | RA |
| X10 | CHANGE | See E4. | see E4 | Done | RA |
| X11 | CHANGE | New 7.7 on the assistant, Hindi, voice and the fact lock as a detector; orchestrator did not pass, template ships. P77 | as I1; N-A1-19, N-C7-1 | Done | RF |
| X12 | CHANGE | Wrongful-deduction row: 115/116 found, none flagged wrongly (0/434), F1 0.996 [0.986, 1.000]; the addendum's 122/123 and E5's 116/117 superseded. P76 | `results/a4_wrongful_f1_medical.json`; HEADLINE E5b, E5b-F1 | Done | RA |
| X13 | CHANGE | Both key sets in Table 7.1 with the moved claims listed; medical-match sentence in Methods. P34, P57, P59 | `data/benchmarks/b3/keys_v2.json`; `results/b3_rescore_medical.json` → `moved_claims` | Done | RA |
| X14 | RUN (look-up) + CHANGE | See C2. | see C2 | Done | RC |

**Other items answered in the same round (not examiner IDs).**

| Item | Action | What was done | Evidence | Status | File |
|---|---|---|---|---|---|
| RN1-A8 laptop zip | RUN + CHANGE | Clean unpack in a fresh venv with only the demo requirements: doctor passes, `verify_bundle.py` passes, every endpoint answers; two crashes (httpx, pymupdf imports) fixed with tests | `tests/test_demo_minimal_install.py`; commits `074b11f` to `09e4c8d` | Done; final tag open | S1 |
| RN1-A3 market flags on the 110 | RUN | 16/110 [0.092, 0.223] v. 18/123; no flag on the 110 moves | `results/a3_market_flags_110.json` | Done | S1 |
| RN1-L9 2020 guideline line | CHANGE | "proportionate" does not occur in 194/07/2020; written into REGULATORY_FINDINGS §5 and A0b §5 | `77f6167` | Done | S1 |
| RN1-B7 letters re-priced | RUN | 7 of 200 letters change; F1 back to v1 on 5 of 6 arms | `results/b7_letters_v2_medical.json` | Done | S1 |
| RN1-C3 claim 00003 | CHANGE + RUN | Confirmed at 45,000.00 under the medical sub-limit (owner); engine v. adjudicated 40/40 on v2_wait and v2_both; Amey to check the one rule | `results/b3_handcalc.json` | Done | S1 |
| Gate P2 and P2b fixes | CHANGE + RUN | Zero-payout check (`b91aec1`) and ICU excess (`742a22d`), tests first; v1 false alarms 0/7,220 | `results/gate_v2_comparison_v1icu.json` | Done | RB |
| Gate v2 | RUN | Built as `gate(..., version=2)`, not the product gate (Option A) | `results/gate_v2_comparison.json` | Done | RB |

**Counts.** 88 rows: the 77 examiner and addendum IDs (A1 to A4, B1 to B4, C1 to C4, D1 to D5, E1 to E10, F1 to F9, G1 to G3, H1 to H16, I1 to I5, O1a to O1c, X1 to X14), J as 8 rows by kind, and O1c-1 to O1c-3; every ID appears once (checked by script). By action (look-up and existing-file runs counted as RUN): CHANGE 41; DEFEND + CHANGE 19; RUN + CHANGE 19; RUN + DEFEND + CHANGE 3; CHANGE + BLOCKED 2 (I5, J-decl / J-ack); RUN + BLOCKED 1 (I4); RUN 2 (O1c-1, O1c-2, placeholders); DEFEND 1 (O1c-3). Cross-referenced ("see X"): 7 (H16, X2, X4, X8, X9, X10, X14). Rows with an owner item in Blocked: 14 (A3, C3, C4, D1, D2, E2, H2, I1, I4, I5, J-decl / J-ack, J-cite, O1a, X1). Pending the lead's final runs: E3, X7. Pending agents: O1c-1 (RSLM), O1c-2 (RENC).
## 2. Paper changes

All edits are exact OLD → NEW text for the owner to apply to the PDF's source, ordered by report page and then by
position on the page. OLD text is from the submitted PDF (pages 7 to 23); line-break hyphens are removed and "Rs." is
written "Rs. " where the PDF has a thin space. Each block names the findings it answers and the agent files it comes
from. **Merged** marks a block where two or more agents edited the same sentence: the content owner's rewrite comes
first and RJ's term and style replacements are applied on top; the merge note says what was taken from whom.
Assembler changes beyond a merge are listed in each merge note (house-style terms, a number brought up to date
from the result file, a cross-reference renumbered). RD's nine edits are included (merged 28 Nov); RSLM and RENC
results are placeholders, marked **Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 0.3% (direct) and 1.9% PAL on a partial 268 claims (results/b3_local_slm.json; reports/review/RSLM.md)** and **[RENC result]**.

**Numbering used in the new text.** New references: [24] Master Circular on Protection of Policyholders' Interests
2024 and [25] Insurance Samadhan (RF); [26] τ-bench, [27] self-consistency, [28] chain-of-verification (RJ wrote these
as [24] to [26]; renumbered here). New body table: Table 7.1b (cost and benefit; RC's "Table 7.X"). New appendices:
Appendix A with Table A.1 (every model run on settlement; RP), Table A.2 (model identifiers and settings; RA's
"Table A.1") and Table A.3 (gate on structural errors; RB's "Appendix Table X"); Appendix B "Exploratory components"
(RF's "Appendix X"); Appendix C "Silent failures" (RF's "Appendix Y"). New sections: 2.7 (RF) and 7.7 (RF); old 7.7
becomes 7.8, so references to "Section 7.7" for the silent failures read "Section 7.8".

### Report page 7 (Abstract, Section 1, Figure 1.1)

**P01 · page 7, Abstract, third paragraph · H4, G2, B1, B4, J-pat, J-term · RC (H4a), RB, RP, RJ (E02, E03) · merged**
OLD: On 300 synthetic claims, the best language-model configuration reached 99.0% exact-match agreement with the engine-defined reference. The gate flagged all 704 injected underpayment perturbations and raised no false alarm on 4,000 correct-claim controls, whereas language-model judges either missed every error or rejected correct answers.
NEW: The engine and the gate were evaluated on synthetic claims. Both authors computed 40 test claims manually and then adjudicated their answers; the engine agreed within Rs 1 on all 40 when waiting-period disease lists are matched by disease group, and on 39 under the original keyword reading. The engine makes no API call and takes under 1 ms per claim. On claims sharing one policy template, the gate flagged all 704 injected underpayments and no correct payout among 4,000 further claims. On 300 claims with varied policies, its detection of 20 structural error types ranged from 0% to 100%. On settlements drafted by two language models, it flagged 80 of 101 incorrect drafts and none of 99 correct ones. Chain-of-verification flagged 81% to 87% of incorrect drafts but also 26% to 37% of correct ones, and a Haiku 4.5 judge flagged almost none. As a baseline, language models were also asked to compute the payable amount. On 300 test claims the four highest-scoring configurations (Fable 5.2 with three prompting methods and Opus 5.5 with PAL) agreed with the engine's reference on 98.0% to 99.7% of claims, at Rs 1.28 to Rs 3.72 per claim, and paired tests did not separate them.
Merge note: RC's H4a is the base. RB's gate sentence (one template; 20 structural error types, 0% to 100%) replaces RC's "raised no false alarm on 4,000 correct-claim controls". RP's point (paired tests do not separate the top configurations) is the last clause. RC wrote "three highest-scoring configurations"; RP's Fable 5.2 chain-of-thought arm (99.3%) makes them four, and the range 98.0% to 99.7% and Rs 1.28 to Rs 3.72 are unchanged (`results/cost_latency_per_claim.json`: Fable 5.2 CoT $0.0346 = Rs 3.25). RJ's E02 and E03 are superseded by this text; their terms ("agreement within Rs 1", no "best", per-judge rates) are kept. The sentence "These results measure agreement with a synthetic reference..." that follows stays.

**P02 · page 7, Abstract, last sentence · J-pat ("X, not Y") · RJ (E01)**
OLD: Bima Sahayak is therefore positioned as decision support for policyholders, not as an autonomous claim adjudicator.
NEW: Bima Sahayak is intended as decision support for policyholders; the claim decision remains with the insurer.

**P03 · page 7, Figure 1.1, first box · J-num, I4 · RJ (E04)**
OLD (figure label): 3.26 crore
NEW (figure label): 32.6 million
Note: the source page for 3.26 crore, 53,184, 71% and 8% is still open (I4, Blocked item 6).

**P04 · page 7, Section 1 · J-pat · RJ (E05)**
OLD: For the policyholder, the real difficulty is therefore not only obtaining an estimate, but understanding which policy clause supports each deduction and whether the stated terms were followed.
NEW: A policyholder therefore needs, for each deduction, the policy clause that supports it and a check that the stated terms were followed.

**P05 · page 7, Section 1 · J-pat (personified abstraction) · RJ (E06)**
OLD: Large language models (LLMs) can read complicated text and write accessible explanations, but a fluent explanation says nothing about whether the arithmetic is right.
NEW: Large language models (LLMs) can read complicated text and write accessible explanations, but the fluency of an explanation does not show that its arithmetic is correct.

**P06 · page 7, Section 1 · J-pat (set-up then twist; question) · RJ (E07)**
OLD: Instead of asking whether an LLM can judge a claim, this project asks a narrower question: can deterministic, policy-grounded computation and a separate consistency check make the numbers in an LLM-assisted policyholder workflow more trustworthy and easier to inspect?
NEW: This project studies whether deterministic, policy-grounded computation and a separate consistency check can make the numbers in an LLM-assisted policyholder workflow more reliable and easier to inspect.

### Report page 8 (Sections 1.1 to 2.1)

**P07 · page 8, Section 1.1 · J-pat (aphorism) · RJ (E08)**
OLD: The tools find; the model explains.
NEW: Deterministic tools retrieve policy facts and compute every amount; the language model only explains their output.

**P08 · page 8, Section 1.1 · H14, J-def · RF (H14), RJ (E09) · merged**
OLD: Every number in generated text is verified against a tool-generated fact record.
NEW: The fact lock checks that every amount, date, clause reference and case identifier in generated text appears in a fact record produced by the tools (Section 5.5). It does not check that a number is used correctly.
Merge note: RF's text with RJ's cross-reference "(Section 5.5)".

**P09 · page 8, Section 1.2, objective 2 · J-def · RJ (E10)**
OLD: To compute the payable amount with a deterministic engine and to verify proposed payouts with a bounds-based gate.
NEW: To compute the payable amount with a deterministic engine and to check proposed payouts with an interval-based consistency gate.

**P10 · page 8, Section 1.4, contribution 1 · J-term · RJ (E11)**
OLD: A traceable architecture that separates policy interpretation, deterministic settlement computation and model-output verification.
NEW: An architecture that separates policy interpretation, deterministic settlement computation and verification of model outputs, and links every amount to its source clause.

**P11 · page 8, Section 1.4, contribution 4 · H12 · RF**
OLD: 4. An empirical study of synthetic settlement tasks, prompting methods, verification behaviour, retrieval and auxiliary text tasks, including withdrawn findings and methodological shortcomings.
NEW: 4. An empirical study of settlement computation and verification on synthetic claims, across prompting methods and model sizes, with negative and withdrawn findings reported. The award-based models (entailment, outcome prediction, retrieval and clause flags) are reported as exploratory in Appendix B.

**P12 · page 8, Section 2.1 · J-pat ("rather than") · RJ (E12)**
OLD: so retrieval must be validated per model rather than assumed to help.
NEW: so the effect of retrieval must be measured for each model.

### Report page 9 (Sections 2.2 to 2.6, new 2.7)

**P13 · page 9, Section 2.2 · J-pat · RJ (E13)**
OLD: These findings motivate a design in which the LLM is not the final calculator.
NEW: These findings motivate a design in which deterministic code computes the final amount.

**P14 · page 9, Section 2.6, heading and first paragraph · H5, J-head, J-term · RF (H5), RJ (E14, E15, E16) · merged**
OLD: 2.6 Evaluation Contamination and Regulation Public awards may have appeared in pretraining data, and a date split cannot guarantee isolation when every record predates the models. We therefore run exploratory tests motivated by work on black-box contamination [21]. The encoded rule inventory draws on the IRDAI Master Circular on Health Insurance Business [23] and the Insurance Ombudsman Rules, 2017 [22].
NEW: 2.6 Regulatory Sources and Research Gap
The encoded rules draw on the Insurance Ombudsman Rules, 2017 [22] and the IRDAI Master Circular on Health Insurance Business [23].
Merge note: RF's structure (the two contamination sentences move to Appendix B, item 5; P71). RJ's heading (E14; RF had "2.6 Regulation", but the section also states the research gap) and RJ's "encoded rules" with citations in order (E16) are applied on top. RJ's E15 rewrite of the moved sentences is folded into Appendix B item 5.

**P15 · page 9, Section 2.6, last sentence · H5, J-pat · RF (H5), RJ (E17) · merged (identical NEW)**
OLD: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements; this describes our search, not proof that none exists.
NEW: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements.

**P16 · page 9, new subsection after 2.6 · I2 · RF**
INSERT after: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements
NEW: 2.7 Existing Routes for Policyholders in India
A policyholder can complain to the insurer or register the complaint on IRDAI's Bima Bharosa portal, with which insurers must integrate their own grievance systems and on which the complainant can track the complaint; an unresolved complaint can then go to the Insurance Ombudsman [24, p. 135]. Private claim-assistance services also exist. Insurance Samadhan, for example, represents a policyholder before the insurer's grievance officer, Bima Bharosa, the Ombudsman or a consumer court, for a registration fee and a success fee of 20% of the amount received plus GST [25]. Both routes act on a complaint after the insurer has decided. Their public descriptions do not say that they recompute the settlement from the policy wording and the itemised bill. Bima Sahayak addresses that step: it gives the policyholder a clause-linked computation and a check of the insurer's figure, which can then support a grievance or an appeal.
References to add: [24] Insurance Regulatory and Development Authority of India: Master Circular on Protection of Policyholders' Interests, 2024, Ref. IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 September 2024. [25] Insurance Samadhan: home page, https://www.insurancesamadhan.com/ (accessed 28 November 2026).

### Report page 10 (Section 3, Section 4, Table 4.1, Section 4.1)

**P17 · page 10, Section 3, first bullet · J-term ("oracle") · RJ (E18)**
OLD: Implementation agreement: agreement with the reference implementation or synthetic oracle.
NEW: Implementation agreement: agreement with the reference implementation (for synthetic claims, the engine-computed reference answers).

**P18 · page 10, Section 3, after the three bullets · A2 · RAW**
OLD: The experiments in this report mainly measure the first, give limited evidence about the second, and none about the third.
NEW: The experiments in this report mainly measure the first and give limited evidence about the second. The only evidence on the third is a small check against real Ombudsman awards (Section 7.2), which few awards permit.

**P19 · page 10, Section 4, first paragraph · H1 · RF**
OLD: All data used are public documents or synthetic. Real hospital bills contain sensitive personal and medical data, and no public Indian dataset pairs wording, bills and judged settlements, so synthetic claims were generated from public rate lists with injected non-payable items.
NEW: The project uses published Insurance Ombudsman awards, insurers' published policy documents, regulatory and government rate tables, and claims and bills generated for this work. The awards contain personal data; Section 10 describes how it was handled. No real hospital bill or policy schedule was used. Because no public Indian dataset pairs policy wording, bills and judged settlements, synthetic claims were generated from public rate lists with injected non-payable items.

**P20 · page 10, Table 4.1 (four rows changed, two rows added) · E2, E5, E6, D5, J-def, J-term · RA (E2, E5), RD (D5), RJ (E19); gate row assembled from RB · merged**
OLD (table row): Executable PolicySpecs 130 (110 standalone hospitalisation) Structured policy records
NEW (table row): Executable policy specifications | 130 from 130 documents (96 distinct UINs; 110 standalone hospitalisation) | Structured policy records
OLD (table cell): 18 exclusions, 145 non-payable items, 46 definitions
NEW (table cell): 18 exclusions, 145 of 146 IRDAI annexure items, 46 definitions
OLD (table cell): 60 dev, 300 test, 100 stress
NEW (table cell): 60 development, 300 test, 100 stress
OLD (table cell): Engine and LLM evaluation with known answers
NEW (table cell): Engine and LLM evaluation against reference answers
OLD (table row): Bill-reading benchmark 600 images, 200 letters Bill and settlement-letter reading
NEW (table row): Bill-reading benchmark | 200 synthetic claims, each as 3 images (600) with a settlement letter | Bill reading
ADD ROW: Claim-reader set | 200 synthetic claims with settlement letters (60 development, 140 test) | Settlement-letter reading and wrongful-deduction detection
ADD ROW: Gate-study set | 200 synthetic claims from the first claim generator (seed 11), one policy template; 176 payable | Perturbation test of the consistency gate (Section 7.4)
Merge note: RA's E2 row text, with RJ's "policy specifications" (E19) already in it. RD's D5 cell. RA asked for RB's gate set to be added (E6); RB gave no row, so the assembler wrote it from RB's 7.4 text (`results/gate_study.json`, `results/gate_interval_position.json`).

**P21 · page 10, Section 4.1 · H2, H3, X5, E1, X8, J-term ("probing URLs") · RF (H2, H3, X5), RA (E1), RJ (E20) · merged**
OLD: Awards were collected from published Ombudsman award books. The monthly archive is about 99% life insurance, so most health awards come from Mediclaim books recovered by probing URLs. After de-duplication the corpus holds 15,305 distinct awards, of which 3,254 relate to health and 11,441 to life (Figure 4.1). The corpus contains complainant names in 12,791 records and policy numbers in 5,472, so nothing has been released.
NEW: Awards were collected in September 2026 from the website of the Council for Insurance Ombudsmen: 123 award-book PDFs from the live site and 346 PDFs of monthly releases and books from the Internet Archive where the live link no longer worked. The monthly releases are about 99% life insurance, so most health awards come from the Mediclaim award books. The Internet Archive's index listed only two of these books, while their file names showed that more existed, so the others were located by requesting file names that follow the site's naming pattern for award books (for example Mediclaim-Book14.pdf), first on the live site and then in the Internet Archive. No login or form was used, and every PDF is listed with its URL and SHA-256 hash. After de-duplication the corpus holds 15,305 distinct awards: 3,254 health, 11,441 life and 610 from other lines of business (508 miscellaneous, 57 fire, 40 motor and 5 with no line recorded) (Figure 4.1). The corpus is public for research use; Section 10 gives the terms and how personal data was handled.
Merge note: RF's paragraph. RA's breakdown of the 610 (E1, `results/review_award_lines.json`) is inserted. RJ's E20 is superseded (RF's text already describes the source neutrally). The name and policy-number counts move to Section 10 (P86).

### Report page 11 (Figure 4.1, Sections 4.2 to 5)

**P22 · page 11, Figure 4.1 · E1, X8, J-num · RA (E1), RJ (E21) · merged**
OLD (figure bars): Health 3,254 Life 11,441
NEW (figure bars): Health 3,254; Life 11,441; Other lines 610
OLD (figure axis): 0 2000 4000 6000 8000 10000 12000
NEW (figure axis): 0 2,000 4,000 6,000 8,000 10,000 12,000
Caption unchanged.

**P23 · page 11, Section 4.2 · E2 · RA**
OLD: Of the 214 health-policy PDFs located, 205 were distinct. Three travel policies were later removed, leaving 130 executable specifications, of which only 110 are standalone hospitalisation products.
NEW: Of the 214 health-policy PDFs located, 205 were distinct; the other 9 were byte-identical copies. The parser classifies each document by its content, and it classified 72 of the 205 as outside health indemnity: 17 fixed-benefit, 15 travel, 11 personal accident, 6 motor and 2 life covers, and 21 documents with no clear health or hospitalisation terms, 4 of them from a health insurer. Another 3 have no extractable text. The remaining 130 documents (69 policy wordings and 61 customer information sheets) give 130 executable specifications. Several products appear more than once, for example as a wording and its customer information sheet: the 130 carry 96 distinct product identifiers (UINs), and 7 carry none. Of the 130, 110 are standalone hospitalisation products. The rest are 8 add-ons, 3 narrow in-patient covers, 1 package policy and 8 that are not hospitalisation cover. This categorisation was made by a model and has not been checked by a person.

**P24 · page 11, Section 4.2 · J-def · RJ (E22)**
OLD: so a complete PolicySpec needs the schedule as a second record;
NEW: so a complete policy specification needs the schedule as a second record;

**P25 · page 11, Section 4.3 · D5, X6 · RD (D5), RA (X6) · merged**
OLD: The reference tables cover the 18 IRDAI standard exclusions, 145 non-payable items and 46 definitions, plus the CGHS 2020 rate list and the PMJAY HBP 2.0 package master. A check against the IRDAI circular matched all 18 exclusion codes and 145 of 146 annexure items; one item (ambulance) is missing from our table.
NEW: The reference tables cover the 18 IRDAI standard exclusions, 145 of the 146 items in IRDAI's Annexure I and 46 definitions, plus the CGHS 2020 rate list and the PMJAY HBP 2.0 package master. Annexure I has four lists: optional items that an insurer may cover (List I, 68 items) and items subsumed into room, procedure or treatment charges (Lists II to IV, 78 items). A check against the circular matched all 18 exclusion codes and 145 of the 146 items. The missing item, road ambulance (List I, item 67), is applied by a separate engine rule: an ambulance charge is not payable as a bill line unless the policy states its own ambulance benefit, which is then paid up to its cap. The rule was added after the reference answers of the synthetic sets were frozen. Under it, 36 of the 300 test claims and 12 of the 100 stress claims would change, so Section 7.2 reports results with and without them.
Merge note: RD's D5 text is the base (both RD and RA rewrote the same sentence). RA's X6 sentences on when the rule was added and its effect on the test and stress sets are appended, and RA's wording of the rule replaces RD's shorter one.

**P26 · page 11, heading 4.4 · J-head · RJ (E23)**
OLD: 4.4 Provenance of Results
NEW: 4.4 Run Metadata and Reproducibility

**P27 · page 11, Section 4.4 · E10, H16, J-term · RA**
OLD: Every result file records the script, code version, random seed, package versions and input hashes, so that any reported number can be traced to the data and code that produced it.
NEW: Every result file records run metadata: the script and its arguments, the code version, the random seed, package versions and input hashes. For runs made before the repository's first commit (September 2026), the code version is a digest of the source files. Table A.2 lists, for every model in this report, the model identifier as sent, the API and its version, and the temperature, reasoning-effort and output-length settings. The model snapshot string returned by each API was not stored.
Note: RA's "Table A.1" is Table A.2 here (the first table of `reports/review/model_ids_table.md`).

**P28 · page 11, Section 5 · J-def · RJ (E24)**
OLD: is checked by the policy-bound gate.
NEW: is checked by the consistency gate (Section 5.4).

### Report page 12 (Section 5.1)

**P29 · page 12, Section 5.1 · J-def · RJ (E25)**
OLD: A PolicySpec is a typed record of the fields that can affect settlement.
NEW: A policy specification (the PolicySpec class in the code) is a typed record of the fields that can affect settlement.

### Report page 13 (Section 5.3, Figure 5.2, Table 5.2)

**P30 · page 13, Section 5.3, paragraph 1 · D1 · RD**
OLD: It applies eight stages in the order a third-party administrator uses (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause.
NEW: It applies eight stages in a fixed order (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause. No IRDAI document we hold prescribes this order, so it is a modelling choice.

**P31 · page 13, Figure 5.2 (box 2 and caption) · D5, J-pat · RD (D5), RJ (E26)**
OLD (figure label): (145)
NEW (figure label): (Annexure I)
OLD: The eight engine stages in fixed order. Order matters because the deductions do not commute.
NEW: The eight engine stages in fixed order.
Note: the non-commuting point is kept once, in the 5.3 text (P34).

**P32 · page 13, Table 5.2, row 2 · D5 · RD**
OLD (table cell): Removes bill lines on IRDAI's list of 145 items an insurer may not pay
NEW (table cell): Removes bill lines on IRDAI's Annexure I: optional items the policy does not cover (List I) and items subsumed into room, procedure or treatment charges (Lists II to IV); ambulance beyond the policy's own benefit

**P33 · page 13, Table 5.2, row 6 · D1 · RD**
OLD (table cell): Sum insured plus bonus
NEW (table cell): Sum insured plus bonus; after stages 7 and 8 for a top-up product

**P34 · page 13, Section 5.3, paragraph after Table 5.2 · D1, D2, X13, J-pat · RD (D1, D2), RA (X13), RJ (E27) · merged**
OLD: Order matters: applying co-payment before the sum-insured cap, or the deductible after co-payment, moves the answer by thousands of rupees. The order is therefore stated once and tested. It is still a modelling choice. Of 38 policies that force proportionate deduction, 29 (76%) never say which charges it spares, so the engine warns instead of guessing. All findings are outputs of the applied rule set, not a general statement of insurance practice.
NEW: Order matters because the deductions do not commute, so the order is stated once and tested. Policy wordings that state an assessment order differ from it in one respect: all 30 such clauses we could read (Care and Niva Bupa wordings) apply the deductible before the claim is deducted from the sum insured, and 28 apply the co-payment first as well. For products typed as top-ups (8 of the 130 specifications), the engine therefore applies the deductible and co-payment before the sum-insured cap, with a super top-up's deductible counted over the policy year. For other policies it keeps the order above and states the alternative amount whenever the cap binds. Applied to every benchmark policy, the wording order would raise 18 of the 300 test reference answers. When a policy record does not list the heads that a proportionate deduction spares, the engine spares pharmacy, consumables, implants and ambulance, and warns. IRDAI's June 2020 norm, as policy wordings reproduce it, also spared diagnostics, but it is listed as superseded in the 2024 Master Circular, the 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only. A disease named in a waiting-period list or a sub-limit is matched to the diagnosis by a fixed table of 34 ICD-10 (WHO 2019) disease groups, each term cited to its code. The literal word also still matches. All results in this report describe the applied rule set (Section 3).
Merge note: RD's D1/D2 text is the base. RA's X13 sentences (anchored on "so the engine warns instead of guessing", which RD removes) follow RD's proportionate-deduction sentences. RJ's E27 replaces the last sentence.

### Report pages 13 and 14 (Sections 5.4 to 5.7)

**P35 · pages 13-14, Section 5.4, Eq. 3 description · B2, B1, H6 · RB**
OLD: and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and D_hi the sum of all deductions it could apply, each at its maximum, so the bound needs no model call. The first version checked only the upper bound and therefore caught no underpayment; the revised gate bounds the deduction from both sides.
NEW: and otherwise flags it for review (Figure 5.3). The deductions do not commute, so both bounds follow the engine's stage order. Let N be the non-payable items, E the room-rent excess (on the ICU charge for an ICU stay), A the sum insured still available, d the deductible, c the co-payment rate that applies to the claim and c_max the policy's co-payment rate whatever its condition. The upper end applies only the deductions the policy makes certain:
B − D_lo = (1 − c) · max(min(B − N − E, A) − d, 0). (3a)
The lower end sets each uncertain deduction to its largest effect. The proportionate deduction R is taken on every associated charge the policy does not exempt, and is assumed to apply unless the policy says it does not; the smallest sub-limit in the policy, S_min, is assumed to bind whatever the diagnosis; and a conditional co-payment is assumed to apply:
B − D_hi = (1 − c_max) · max(min(B − N − E − R, S_min, A) − d, 0). (3b)
Each end is widened by Rs 0.50 for rounding, and no model call is needed. When the policy fixes all of these choices, B − D_hi equals the engine's payout, so any underpayment is flagged while an overpayment is flagged only above B − D_lo. This asymmetry is intended: for a policyholder, underpayment is the error that matters.
Note: for a typed top-up (P34) the engine applies d and c before A; RB's equations describe the gate as committed (`src/bima/eval/gate.py`, `deduction_interval`), which RD did not change.

**P36 · page 14, Figure 5.3 (caption and one box) · J-def · RJ (E29)**
OLD: Operation of the two-sided verification gate.
NEW: Operation of the two-sided consistency gate.
OLD (figure label): PolicySpec + bill
NEW (figure label): Policy specification + bill

**P37 · page 14, Section 5.4 · J-def, J-term ("common-mode error") · RJ (E28)**
OLD: Because a common-mode error in the PolicySpec can affect both engine and gate, we call it a policy-bound consistency gate and make no claim of unconditional independence or soundness.
NEW: An error in the policy specification affects the engine and the gate in the same way (a common-mode error). We therefore call the check a policy-bound consistency gate, and we do not claim that it is independent of the engine or sound in general.

**P38 · page 14, Section 5.5 · J-def (fact lock defined once) · RJ (E30)**
OLD: Before a letter or reply is written, the framework assembles a fact record of permitted amounts, dates, clause references and case identifiers.
NEW: The fact lock restricts the numbers and identifiers in generated text to a fixed fact record. Before a letter or reply is written, the framework assembles this record of permitted amounts, dates, clause references and case identifiers.

**P39 · page 14, Section 5.5 · J-term · RJ (E31)**
OLD: it cannot show that a supported number is used soundly or that the fact record itself is right.
NEW: it cannot show that a supported number is used correctly or that the fact record itself is correct.

**P40 · page 14, Section 5.6 · O1c (text), F1, F2 · RF; placeholders for RENC and RSLM**
OLD: The prototype also contains an entailment encoder that judges whether an award passage supports a stated denial ground, a LightGBM model for exploratory appeal-outcome prediction, and a clause classifier with six operational labels (clear, vague, optional, undefined term, conflicting, hidden limitation). These are secondary components; their outputs are not legal checks or individual advice. Precedent retrieval combines BM25 with BGE-M3 using reciprocal rank fusion.
NEW: The prototype also contains three trained models, all outside the settlement path. An entailment classifier judges whether an award passage upholds, rejects or does not mention a stated denial ground. We fine-tuned five encoders for it: bert-base, Legal-BERT [13], InLegalBERT [14], InLegalBERT with an intermediate ContractNLI stage [11], and ModernBERT-large [16], and compared them with prompted language models. Four of these encoders (bert-base, Legal-BERT, InLegalBERT and ModernBERT), each with and without the ContractNLI stage, were also compared on life-insurance awards. An appeal-outcome model was compared across a majority baseline, logistic regression, LightGBM [17] on award metadata, and LightGBM with TF-IDF text features. A clause classifier (ModernBERT-large, with InLegalBERT as a second encoder) marks a policy clause as ambiguous, discretionary, using an undefined term, conflicting or hiding a limitation **[RENC result: Legal-BERT and InLegalBERT trained with the same recipe]**. The demo ships the InLegalBERT entailment model, LightGBM on metadata with isotonic calibration, and the clause classifier's precomputed flags, all of which run on a CPU. Precedent retrieval in the demo uses BM25 over 1,356 health awards; a dense retriever (BGE-M3 [18]) and a reciprocal-rank-fusion hybrid [19] were evaluated and not adopted (Appendix B). Small open language models (Qwen2.5-0.5B, Qwen2.5-3B and SmolLM3-3B-Base) were used only for the contamination tests **[RSLM result: open instruction-tuned models on the settlement task]**. The outputs of these models are not legal checks or individual advice.

**P41 · page 14, Section 5.7 · H13, F6, F2, J-term · RF (H13, F6, F2), RJ (E32) · merged**
OLD: The engine and checks are exposed through an offline laptop demonstration (React front end, Python router) that needs no internet connection, API keys or GPU. The built features are: reading a policy and the user's schedule, a pre-admission cost estimate using the PMJAY and CGHS schedules, a bill audit with proportionate deduction and exclusions, a claim reader and writer that fills the IRDAI claim form only from known data, appeal letters up to the Insurance Ombudsman with every amount taken from the engine, clause-clarity scores, a question-and-answer assistant in English, Hindi and Hinglish, and a porting advisor that only advises.
NEW: The engine and checks are exposed through a laptop demonstration (React front end, Python router). In its default offline mode it needs no internet connection, API key or GPU. Offline, a bill is read from typed text or a PDF text layer by rules, a photographed bill by local OCR and rules, and a question is answered by a template that places tool results into fixed English or Hindi sentences; no language model runs offline. With API keys, a vision model reads bill images, a language model phrases replies under the fact lock, and a speech service handles voice. Evaluated features: policy reading, the bill audit and claim reader, and appeal letters (Section 7.6); a pre-admission cost estimate from the PMJAY and CGHS schedules (30 of 30 synthetic users agreed with an independent calculator, and 30 of 30 manually verified cases agreed within Rs 1); and the question-and-answer assistant in English, Hindi and Hinglish (Section 7.7). Clause flags are shown only as "possible", because no flag reached the pre-specified precision (Appendix B). Built but not evaluated: the claim-form filler, which fills the IRDAI claim form only from known data; the porting advisor, which reports dates and waiting periods and makes no recommendation; and a rule-based clarity score for each policy.
Merge note: RF's text; RJ's E32 ("porting advisor that only advises") is superseded by RF's description.

### Report page 15 (Section 6, Figure 6.1, 6.1, 7.1)

**P42 · page 15, Section 6 · J-term, J-cur, J-pat, J-cite, E9 · RJ (E33)**
OLD: The primary metric is exact-match agreement with the engine-defined reference payout, where exact means within Rs. 1. This tests whether a system reproduces the applied calculation, not whether it agrees with an independent adjudicator.
NEW: The primary metric is agreement within Rs 1 with the engine-computed reference payout. It measures implementation agreement as defined in Section 3. For repeated runs we also report pass^3, the fraction of claims answered correctly in all three independent runs (the pass^k measure of Yao et al. [26]).
Note: RJ's [24] is [26] here.

**P43 · page 15, Section 6 · J-term (design file, paid model call, provenance stamp) · RJ (E34)**
OLD: Each experiment's design file was committed before its first paid model call or training run, every result file carries a provenance stamp, and findings that later proved wrong were kept and marked withdrawn (Figure 6.1).
NEW: For each experiment, a pre-specified analysis plan was committed to the repository before data collection (any API call or training run). Every result file stores its run metadata (code version, seed and input hashes), and findings that later proved wrong were kept and marked as withdrawn (Figure 6.1).

**P44 · page 15, Figure 6.1 labels · J-term · RJ (E35)**
OLD (figure label): Design file committed
NEW (figure label): Analysis plan committed
OLD (figure label): Paid model call or training run
NEW (figure label): API calls or training run
OLD (figure label): Result file + provenance stamp
NEW (figure label): Result file + run metadata
OLD (figure label): Marked withdrawn, kept
NEW (figure label): Kept, marked withdrawn
OLD (figure label): holds / wrong
NEW (figure label): confirmed / error found

**P45 · page 15, Section 6.1 · J-term · RJ (E36)**
OLD: As a check that the tests can fail, a harness re-introduces each known silent bug into the code and confirms that a test crashes.
NEW: To confirm that the tests can detect faults, a script re-introduces each fixed silent failure into the code and confirms that the tests written for it fail.

**P46 · page 15, Section 7.1 · J-cur, J-num, J-term ("demo claim") · RJ (E37)**
OLD: Figure 7.1 traces the demo claim (billed Rs. 2,61,000) through the engine.
NEW: Figure 7.1 traces a worked example claim (billed Rs 261,000) through the engine.

**P47 · page 15, Section 7.1 · J-cur, J-num · RJ (E38)**
OLD: remove Rs. 4,500, 20,000, 71,750 and 16,475, leaving Rs. 1,48,275.
NEW: remove Rs 4,500, 20,000, 71,750 and 16,475, leaving Rs 148,275.

**P48 · page 15, Section 7.1 · J-cur, J-term ("visible penalty") · RJ (E39)**
OLD: A room Rs. 5,000 a day above its cap for four days costs Rs. 20,000 directly but triggers Rs. 71,750 of proportionate deduction, 3.6 times the visible penalty.
NEW: A room Rs 5,000 a day above its cap for four days costs Rs 20,000 in room-rent excess and triggers Rs 71,750 of proportionate deduction, 3.6 times the room-rent excess.

**P49 · page 15, Section 7.1 · D3, J-cur, J-num, J-term · RD (D3), RJ (E40) · merged**
OLD: In the eligible room the same policy pays Rs. 2,12,850 (Figure 7.2).
NEW: In the eligible room, with every other charge unchanged, the same policy pays Rs 212,850 (Figure 7.2). The Rs 71,750 assumes that the hospital bills associated services by room category. Policy wordings that carry IRDAI's June 2020 norm do not allow a proportionate deduction where the hospital does not follow such differential billing. The engine takes this as an input (yes, no or unknown; unknown keeps the deduction and states the amount at stake), and with "no" the worked example claim pays Rs 212,850. The gate's interval, Rs 148,274.50 to Rs 212,850.50, covers both answers.
Merge note: RD's D3 text; RJ's currency and number format (E40, already in RD's text) and "worked example claim" for "demo claim" (E37 term) applied.

### Report page 16 (Figures 7.1, 7.2, Section 7.2)

**P50 · page 16, Figure 7.1 · J-term, J-cur · RJ (E41, E42)**
OLD: Deductions applied by the engine on the demo claim.
NEW: Deductions applied by the engine on the worked example claim.
OLD (figure label): Amount (Rs.)
NEW (figure label): Amount (Rs)

**P51 · page 16, Figure 7.2 labels and caption · D4, J-cur · RJ (E43), RD (D4)**
OLD (figure label): Amount (Rs.)
NEW (figure label): Amount (Rs)
OLD (figure label): (Rs. 5,000/day)
NEW (figure label): (Rs 5,000/day)
OLD (figure label): Room Rs. 5,000/day above cap
NEW (figure label): Room Rs 5,000/day above cap
OLD: Figure 7.2: Who pays for the same treatment in an eligible room and in a more expensive room (policyholder share = billed − payable).
NEW: Figure 7.2: Who pays for the same treatment in an eligible room and in a more expensive room (policyholder share = billed − payable). The eligible-room bar keeps every associated charge as billed in the expensive room. If the hospital also bills doctor, operation theatre, investigation and nursing charges at the room ratio of 0.5, the eligible-room bill is Rs 169,250, the insurer pays Rs 148,275 in both rooms, and the policyholder pays Rs 20,975 in the eligible room.

**P52 · page 16, heading 7.2 · J-head · RJ (E44)**
OLD: 7.2 Can an LLM Compute the Settlement?
NEW: 7.2 LLM Agreement on Settlement Computation

**P53 · page 16, Section 7.2, first paragraph, first sentence · C1, J-term · RC (C1), RJ (E45) · merged**
OLD: Direct answers, chain-of-thought, fixed JSON output and PAL (the model writes Python that is then executed) were compared.
NEW: The system does not let a language model compute the payable amount. We still measured how well language models compute it, for two reasons. The first is to test the design choice: if a model computed settlements reliably and cheaply, the engine would need a different justification. The second is that the gate is meant to check payouts proposed by someone else, such as a language model or an insurer's settlement letter, and LLM-drafted payouts supply such proposals with known errors (Section 7.5). Four prompting methods were compared: direct answers, chain-of-thought, structured JSON output and program-aided language modelling (PAL), in which the model writes Python that is then executed.
Merge note: RC's C1 text; RJ's "structured JSON output" (E45) replaces RC's "fixed JSON output".

**P54 · page 16, Section 7.2, first paragraph, rest · H8, J-pat, J-model, J-num, O1a · RC (H8), RJ (E46), RP (O1a sentence) · merged**
OLD: The earliest comparison used 150 claims and older models, and showed that the method decides almost everything (Figure 7.3): PAL reached 82.3% with one provider's model, chain-of-thought 59.0% to 62.0%, and direct answers 2% to 3%. These runs predate the final models and are context only.
NEW: An earlier comparison (September 2026) used 150 synthetic claims and two models, Haiku 4.5 and Gemini 2.5 Flash-Lite (Figure 7.3). The prompting method had a large effect. PAL reached 82.3% with Haiku 4.5. Chain-of-thought reached 59.0% with Haiku 4.5 and 62.0% with Gemini 2.5 Flash-Lite. Direct answers reached 2.0% and 2.7%. Appendix Table A.1 lists every language model run on the settlement task, the claims it ran on and where its results appear.
Merge note: RC's H8 text (RJ's E46 terms are already in it; "Claude Haiku 4.5" shortened to the house name "Haiku 4.5"); RP's sentence appended at the end of the paragraph as RP asked.

### Report page 17 (Figure 7.3, Section 7.2, Table 7.1)

**P55 · page 17, Figure 7.3 · A1, H8, J-model, J-term · RA (A1), RC (H8), RJ (E47) · merged**
OLD (figure label): Deterministic engine
NEW (figure label): Deterministic engine (defines the reference)
OLD (figure label): PAL, Anthropic
NEW (figure label): PAL, Haiku 4.5
OLD (figure label): Chain-of-thought, Google
NEW (figure label): Chain-of-thought, Gemini 2.5 Flash-Lite
OLD (figure label): Chain-of-thought, Anthropic
NEW (figure label): Chain-of-thought, Haiku 4.5
OLD (figure label): PAL, Google
NEW (figure label): PAL, Gemini 2.5 Flash-Lite
OLD (figure label): Structured JSON, Google
NEW (figure label): Structured JSON, Gemini 2.5 Flash-Lite
OLD (figure label): Direct answer, Google
NEW (figure label): Direct answer, Gemini 2.5 Flash-Lite
OLD (figure label): Direct answer, Anthropic
NEW (figure label): Direct answer, Haiku 4.5
OLD (figure label): Structured JSON, Anthropic
NEW (figure label): Structured JSON, Haiku 4.5
OLD (figure axis): Exact-match accuracy on 150 synthetic claims (%)
NEW (figure axis): Agreement within Rs 1 on 150 synthetic claims (%)
OLD: Figure 7.3: Exact-match accuracy of prompting methods on 150 synthetic claims (older models). PAL bars are dark.
NEW: Figure 7.3: Agreement within Rs 1 with the reference answers, by prompting method, on 150 synthetic claims (Haiku 4.5 and Gemini 2.5 Flash-Lite through OpenRouter, September 2026). The engine scores 100% by construction, because the reference answers are its output. PAL bars are dark.
Merge note: bar labels identical in RC and RJ; RA's engine label. Caption: RC's structure, RA's model names, route and construction sentence (RC's "Anthropic is ... Google is ..." dropped, because the bar labels now name the models).

**P56 · page 17, Section 7.2, paragraph after Figure 7.3 · H7, E8, J-term · RC (H7), RA (E8), RJ (E48) · merged**
OLD: We first expected the strongest LLM to remain well below the engine. A 60-claim ladder across seven Claude models broke that expectation: Opus 5.5 scored 60/60 [94.0, 100.0] with direct answers and with PAL, and our pre-registered capability gate fired. We therefore make no claim that language models cannot match the engine; the case for the engine rests on determinism, cost, latency and the audit trail. A fresh 300-claim holdout (9,000 calls) agreed: Sonnet 5.5 and Opus 5.5 reached 0.98 to 0.997 on every method, and the PAL advantage for Haiku 4.5 replicated at +0.277 [0.22, 0.33].
NEW: In a 60-claim comparison across seven Claude models of different sizes and generations (October 2026), Opus 5.5 agreed with the reference on 60 of 60 claims [94.0, 100.0] with direct answers and with PAL. This met the stopping criterion in the pre-specified analysis plan, which required us to withdraw any claim that language models cannot match the engine. We make no such claim. The case for the engine rests on determinism, cost, latency and the audit trail; Table 7.1b gives the cost and latency. A separate held-out set of 300 claims gave the same result. It was drawn from the earlier single-policy generator with a new seed and is distinct from the stratified test set below (9,000 API calls, six models). Sonnet 5.5 and Opus 5.5 reached 98.0% to 99.7% with every method, and the PAL advantage over chain-of-thought for Haiku 4.5 was replicated at +27.7 points [22, 33].
Merge note: RC's H7 text for the first four sentences (RJ's "of different sizes and generations" added); RA's E8 text for the held-out set, with RJ's E48 replacements ("held-out set", "API calls", percentages and points).

**P57 · page 17, Section 7.2, test-set paragraph · A4, G1, G2, O1a, C4, E4, X6, X13, E9, J-term · RA (A4, G1, G2, E4, X6, X13), RP (G2, O1a), RJ (E49, E50) · merged**
OLD: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). The best configuration reached 99.0% exact match. A post-hoc audit marked 11 of the 300 answer keys as generator wording defects; without them Fable 5.2 and Opus 5.5 both score 100.0%, but because the audit came after the check the unadjusted score stays primary.
NEW: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). Each model received the policy and the claim as a short text sheet, with the policy terms, the claim facts and the itemised bill, in which non-payable lines were already marked. A system prompt listed the deduction order. The engine received the same facts as typed fields. The task therefore measures reading a fixed-format sheet, applying the stated rules in order and doing the arithmetic. Extraction from policy wording and the identification of non-payable items are evaluated separately (Section 7.6). The reference answers were first computed with a literal keyword match of the specified-disease list. We later matched that list by cited ICD-10 disease group, which moves five test claims to repudiation. Table 7.1 gives every model and method run on the test set against both sets of reference answers. With the medical match, Fable 5.2 agreed with the reference on 99.7% of claims with direct answers [98.1, 99.9], on 99.3% with chain-of-thought and on 99.3% with PAL, and Opus 5.5 on 98.0% with PAL [95.7, 99.1]. With the keyword match the Fable 5.2 figures are 98.7%, 98.3% and 99.0%, and Opus 5.5 with PAL scores 98.3%. Paired McNemar tests between models within each method (55 comparisons, Benjamini–Hochberg correction) were significant for 48 pairs with the medical match and 46 with the keyword match. They do not separate Fable 5.2 from Opus 5.5 with PAL (+1.3 points, adjusted p = 0.13; keyword match 0.65) or with chain-of-thought (+2.0 points, adjusted p = 0.08), and Fable 5.2's three methods do not differ from one another (adjusted p = 1.0 for each pair). With direct answers Fable 5.2 is ahead of Opus 5.5 (+4.0 points, adjusted p < 0.001; keyword match 0.008). With PAL, Opus 5.5 answered all 100 hard claims correctly in all three independent runs (pass^3, the fraction of claims answered correctly in all three independent runs: 100% [96.3, 100.0]; 99.0% with the keyword match). A post hoc audit found errors in the generated claim descriptions of 11 test claims, where the sheet left the engine's rule unstated or open to another reading. In 8 of them the sheet listed "calculus" and the diagnosis was cholelithiasis. In the other 3 the engine lifted a waiting period for an accident, which the sheet did not state. Without these claims (keyword match, post hoc), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL, and Opus 5.5 scores 99.0% [97.0, 99.7] with PAL. The unadjusted scores stay primary. Another 36 test claims carry an ambulance line that the frozen reference pays and the later ambulance rule would not (Section 4.3). Without them, Fable 5.2 (all three methods) and Opus 5.5 with PAL each score 99.6% [97.9, 99.9] with the keyword match and 100.0% [98.6, 100.0] with the medical match. On the 100-claim stress set, which has at least four interacting rules per claim and was run on Haiku 4.5, Sonnet 5.5 and Opus 5.5 only, no configuration reached 100%. The highest was Sonnet 5.5 with chain-of-thought, at 99% [94.6, 99.8] with either match. Fable 5.2 was not run with structured JSON (Appendix Table A.1).
Merge note: RA's text is the base (input description, key sets, audit, ambulance, stress). RP's content is merged in: the Fable 5.2 chain-of-thought arm (99.3% / 98.3%), the 55-pair family that includes it (48 / 46 significant; the 50-pair published family gives 45 / 43), its p-values (0.13, 0.08, 1.0 for Fable 5.2's method pairs), the pass^3 definition and the "not run" sentence. RA's figures that did not change with the new family are kept (keyword 0.65; direct 0.008). The without-ambulance sentence now covers all three Fable 5.2 methods and adds the medical-match figure (`reports/review/RP_tables.md`, "Without the 36 ambulance-rule-ambiguous claims"). RJ's E49 and E50 are superseded; their terms are in the text. Evidence: `results/b3_review_grid.json`, `results/review_b3_stats.json`, `results/b3_analysis.json` → `test_excl`.

**P58 · page 17, Section 7.2, manual-verification sentence · A1, A3, X3, J-term · RA (A1, A3, X3), RJ (E51); S1 figure · merged**
OLD: In addition, 40 test claims were worked by hand without a model and the engine matched all 40 within Rs. 1 [91.2, 100.0], though with a single reader.
NEW: Both authors also computed the payable amount for 40 stratified test claims by hand, without model assistance. They worked independently, from the same sheets the models received and without the engine's answers, and then adjudicated their judgement notes together. Their submitted figures agreed with each other on all 40 claims. The engine agreed within Rs 1 with the adjudicated answer on 39 of 40 claims with the keyword match [87.1, 99.6] and on 40 of 40 with the medical match [91.2, 100.0], whether or not sub-limits are also matched medically. The one difference, claim 00093, is the waiting-period reading described above. Because the sheets state the engine's rule order, this manual verification checks the implementation of the stated rules. Whether those rules match insurer practice is not tested.
Merge note: RA's text; RJ's "without model assistance" (E51); S1's result that both medical readings give 40 of 40 (claim 00003 confirmed at Rs 45,000; `results/b3_handcalc.json` → `v2.v2_both`).

**P59 · page 17, Table 7.1 (replace the table and caption) · G2, O1a, C4, X13, E9, J-term · RP (O1a), RA (G2, X13), RJ (E52) · merged**
OLD (table): Configuration or finding Reported result Fable 5.2, PAL 99.0% [97.1, 99.7] Opus 5.5, PAL 98.3% Opus 5.5, PAL, pass3 on hard claims 99.0% Both, PAL, 11 flagged keys excluded (post hoc) 100.0% Sonnet 5.5, direct, low / medium effort 78.3% / 73.3% Haiku 4.5, direct 8.0% [5.4, 11.6]
OLD (caption): Table 7.1: Model-ladder results on the 300-claim stratified test set.
NEW (table): RP's "Proposed Table 7.1" in `reports/review/RP_tables.md` (24 rows: 23 run, Fable 5.2 structured JSON "not run"), with the column headers "Keyword match [95% CI]" and "Medical match [95% CI]" in place of "Keyword reading (v1)" and "Disease-group reading (v2)", and two rows added from RA's table: "Sonnet 5.5 | direct, low effort | 78.3% [73.3, 82.6] | 77.3% [72.3, 81.7] | 29 | 5,276 | 0.0041" and "Sonnet 5.5 | direct, medium effort | 73.3% [68.1, 78.0] | 72.7% [67.4, 77.4] | 40 | 6,282 | 0.0042" (catastrophic, MAE and cost from `results/cost_latency_per_claim.json`).
NEW (caption): Table 7.1: Agreement within Rs 1 with the reference answers on the 300-claim stratified test set, by model and method (one run, default effort unless stated). Keyword match: the specified-disease list matched as a literal word (the original reference answers). Medical match: the list matched by cited ICD-10 disease group (current); this moves claims 00059, 00093, 00097, 00365 and 00597 to repudiation. Catastrophic: more than 10% off the reference, or no parseable answer (medical match). Cost per claim: run cost divided by 300 at the Message Batches price. Fable 5.2 chain-of-thought was run on 28 November 2026 with the same prompts and settings as the other arms. Excluding the 11 claims flagged after the run (keyword match, n = 289), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL and Opus 5.5 with PAL scores 99.0% [97.0, 99.7]. pass^3 for Opus 5.5 with PAL on the 100 hard claims is in the text.
Merge note: RP's table (generated by `scripts/b3_review_grid.py`) replaces RA's 8-row version; RA's two effort rows and its caption content (moved claims, the 11-claim exclusion) are kept. The old row "Both, PAL, 11 flagged keys excluded (post hoc) 100.0%" is dropped because it is wrong for Opus 5.5 (99.0%; RA N-RA-4, RP). RJ's E52 label edits are superseded by the new table.

### Report page 18 (Figure 7.4, Sections 7.2 to 7.4)

**P60 · page 18, Figure 7.4 · G2, O1a, J-term · RA (G2), RP (G2), RJ (E53) · merged**
OLD (figure bars): Fable 5.2, PAL 99.0% Opus 5.5, PAL 98.3% Opus 5.5, PAL, pass^3 on hard claims 99.0% Both PAL, 11 keys excluded (post hoc) 100.0% Sonnet 5.5, direct, low effort 78.3% Sonnet 5.5, direct, medium effort 73.3% Haiku 4.5, direct 8.0%
NEW (figure bars): medical match, Wilson 95% intervals as error bars: Fable 5.2, direct 99.7% [98.1, 99.9]; Fable 5.2, chain-of-thought 99.3% [97.6, 99.8]; Fable 5.2, PAL 99.3% [97.6, 99.8]; Opus 5.5, PAL 98.0% [95.7, 99.1]; Sonnet 5.5, direct, default effort 97.7% [95.3, 98.9]; Sonnet 5.5, direct, low effort 77.3% [72.3, 81.7]; Sonnet 5.5, direct, medium effort 72.7% [67.4, 77.4]; Haiku 4.5, direct 8.0% [5.4, 11.6]. The "Both PAL, 11 keys excluded" bar and the pass^3 bar are dropped.
OLD (figure axis): Exact match on 300 stratified claims (%)
NEW (figure axis): Agreement within Rs 1 on 300 stratified claims (%)
OLD: Figure 7.4: Exact-match agreement with the engine reference on the 300-claim test set.
NEW: Figure 7.4: Agreement within Rs 1 with the reference answers on the 300-claim test set, with Wilson 95% intervals (medical match; Table 7.1 gives both matches).
Merge note: RA drew the bars on the medical match and RP on the keyword match; the brief makes the medical match (v2_wait) the current reading, so RA's choice is kept and RP's Fable 5.2 chain-of-thought bar is added. RJ's axis label (E53) applied. Figure source not in the repository (Blocked item 5).

**P61 · page 18, Section 7.2, effort paragraph · G3, H9, J-term · RA (G3), RC (H9) · merged**
OLD: Reasoning effort mattered for Sonnet 5.5: direct answers fell to 73.3% at medium and 78.3% at low effort, where it used no thinking tokens. Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.
NEW: Reasoning effort mattered for Sonnet 5.5. At its default setting it answered 97.7% of claims correctly with direct answers. At low and medium effort it produced no thinking tokens and fell to 77.3% and 72.7% (keyword match: 78.3% and 73.3%).¹ Both falls are significant (adjusted p < 0.001; McNemar, Benjamini–Hochberg over the seven effort comparisons). Low and medium effort do not differ after correction (31 against 17 discordant claims, adjusted p = 0.11; keyword match 0.07). Opus 5.5 did not change with effort (95.7% to 97.3%, all adjusted p > 0.3).
Footnote ¹: At low effort Opus 5.5 and Haiku 5.5 still produced thinking tokens (65,777 and 285,505 over 300 claims). The effort setting of every run is listed in Table A.2.
Merge note: RA's G3 text with RC's H9 footnote (H9 asked for the Opus 5.5 / Haiku 5.5 sentence to be footnoted or cut; RA cut it, RC footnoted it; the footnote keeps the information without the advice sentence).

**P62 · page 18, end of Section 7.2: new paragraph and Table 7.1b · C3, O1b · RC; numbers updated · insert**
INSERT after: Reasoning effort mattered for Sonnet 5.5
NEW (paragraph): Table 7.1b compares each configuration with the engine on the 300 test claims. Cost per claim is the run's API cost divided by 300, at Message Batches prices, which are half the standard per-token price. The engine runs locally and makes no API call. It took 0.08 ms per claim on a desktop CPU (median of 10 passes over the 300 claims), or 0.25 ms including parsing the policy specification and running the gate. Per-claim latency was not recorded for the language-model runs, because they were submitted through the asynchronous batch interface. On the current reference answers, the four highest-scoring configurations (Fable 5.2 with direct answers, chain-of-thought and PAL, and Opus 5.5 with PAL) were 0.3 to 2.0 points below the engine. They cost Rs 1.28 to Rs 3.72 per claim and made one to three catastrophic errors each. PAL changed agreement by +62.0 points for Haiku 4.5 and +2.3 points for Opus 5.5. It lowered agreement for Fable 5.2 (−0.3), Sonnet 5.5 (−5.0), Sonnet 4.6 (−5.7) and Haiku 5.5 (−3.3), and it cost 1.5 to 6.1 times as much per claim as direct answers. The engine removes the arithmetic from the model at no API cost.
NEW (paragraph): Two further measures do not depend on the engine's own reference. Both authors computed 40 test claims manually and independently, then adjudicated their answers. The engine agreed with the adjudicated answers within Rs 1 on 40 of 40 claims when waiting-period disease lists are matched by disease group, also when sub-limits are matched the same way. It agreed on 39 of 40 under the original keyword reading, where the authors read gallstones as falling under a "calculus" waiting period. When the gate screened LLM-drafted settlements (Section 7.5), it flagged 80 of 101 incorrect drafts and none of 99 correct ones.
NEW (table): Table 7.1b, columns: Configuration | Agreement, keyword / medical match (%) | Gap to engine, medical match (points) | Catastrophic errors, keyword / medical | MAE, keyword / medical (Rs) | Cost per claim (US$ / Rs) | Seconds per claim. Rows:
Engine | 100.0 / 100.0 | 0.0 | 0 / 0 | 0 / 0 | 0 / 0 | 0.00008 (0.00025 with parsing and gate)
Fable 5.2, direct | 98.7 / 99.7 | 0.3 | 4 / 1 | 2,280 / 506 | 0.0136 / 1.28 | not recorded
Fable 5.2, chain-of-thought | 98.3 / 99.3 | 0.7 | 5 / 2 | 2,334 / 560 | 0.0346 / 3.25 | not recorded
Fable 5.2, PAL | 99.0 / 99.3 | 0.7 | 3 / 2 | 1,881 / 905 | 0.0395 / 3.72 | not recorded
Opus 5.5, PAL | 98.3 / 98.0 | 2.0 | 2 / 3 | 925 / 1,889 | 0.0153 / 1.44 | not recorded
Sonnet 5.5, direct | 97.3 / 97.7 | 2.3 | 6 / 5 | 2,235 / 1,385 | 0.0044 / 0.41 | not recorded
Haiku 5.5, structured JSON (highest for Haiku 5.5) | 76.7 / 75.0 | 25.0 | 37 / 42 | 9,029 / 11,815 | 0.0006 / 0.06 | not recorded
Haiku 4.5, direct | 8.0 / 8.0 | 92.0 | 195 / 196 | 58,852 / 61,617 | 0.0006 / 0.06 | not recorded
NEW (caption): Table 7.1b: Agreement, errors and cost per configuration on the 300-claim synthetic test set (run 0, default effort; every configuration is in Table 7.1). Agreement is within Rs 1 of the reference answers, with the keyword match and the medical match. The engine's 100% is agreement with its own reference, so the gap is a gap to the applied rule set, not to a correct settlement. A catastrophic error is an answer more than 10% from the reference, an unparsed answer, or a payment on a repudiated claim. MAE is the mean absolute error over parsed answers. Cost is the API cost per claim at Message Batches prices (half the standard price), converted at Rs 94.04 per US$ (ECB reference rate, 12 November 2026). Engine time is the median over 10 passes on one desktop CPU. Language-model latency was not recorded (batch interface).
Merge note: RC wrote this paragraph and table. Updated by the assembler from the current `results/cost_latency_per_claim.json` (RP re-ran RC's script with the Fable 5.2 chain-of-thought arm, `c87c701`): engine time 0.08 ms and 0.25 ms over 10 passes (RC's run gave 0.099 ms and 0.628 ms over 30 passes; the committed file is RP's), "three" → "four highest-scoring configurations", the chain-of-thought row added, and "40 of 40 ... also when sub-limits are matched" from S1. To avoid repeating Table 7.1, the table keeps the addendum's rows (§1b) plus Fable 5.2 chain-of-thought; RC's 23-row version is in `reports/review/RC.md` and HEADLINE N-B3-20.

**P63 · page 18, end of Section 7.2: award paragraph · A2 · RAW · insert**
INSERT after: Reasoning effort mattered for Sonnet 5.5
NEW: Because these reference answers come from the engine, we also ran it on real health Ombudsman awards. A seeded random sample of 80 awards, drawn under a pre-specified analysis plan committed before any award was read, was read by hand: 30 from all 3,254 health awards and 50 from the 581 whose text mentions a deduction. Only 11 stated enough to recompute the disputed deduction: 1 of the 30 corpus-wide awards (3.3% [0.6, 16.7]) and 10 of the 50 deduction awards (20.0% [11.2, 33.0]). Of the rest, 17 turned on a question of fact or medical judgement, 19 gave amounts without the rule, rates or bill heads, 13 rested on a rule the engine does not encode, chiefly reasonable and customary charges, 10 were procedural, settled or closed, 8 were corpus records that merge several awards, and 2 allowed only a waiting-period check. On the 11, the engine agreed within Rs 1 with the insurer's figure in 5 (45.5% [21.3, 72.0]) and with the Ombudsman's figure in 5 (45.5% [21.3, 72.0]); the insurer and the Ombudsman agreed in 4. The disagreements came from inputs the awards do not state, Ombudsman discretion such as ex gratia payments, engine rules that differ from the clause as applied, a later policy version in the library, and gaps in the non-payable item matcher. No award states a policy UIN, and 67 of the 80 concern public-sector Mediclaim versions that are not in the library. The awards therefore cannot serve as a reference set for the engine.
Note: the last paragraph of 7.2, after P62. RAW anchored it on the effort sentence that P61 rewrites; the text is unchanged. "Read by hand" is RAW's reading (agent RAW); a second human reader is Blocked item 8.

**P64 · page 18, Section 7.3 · J-term, J-pat (diary) · RJ (E54)**
OLD: Ten of the thirteen relations have a planted-mutant test that catches them; the remaining three (MR2, MR8, MR11) do not yet.
NEW: For ten of the thirteen relations, a test confirms that the relation detects a deliberately seeded fault (a mutant); the other three (MR2, MR8 and MR11) have no such test.

**P65 · page 18, Section 7.3 · E3, X7, J-term · RA (E3, X7), RJ (E55); lead decisions · merged**
OLD: Re-introducing each known silent bug into the code was caught 23 of 23 times, and all 1,952 tests pass.
NEW: Each of the 30 numbered silent failures (Section 7.8) was re-introduced into the code one at a time by a script, and the test suite caught all 30 [lead: confirm after the final harness run]. All 3,653 tests pass (3,647 in the full sharded run at 93cd8a3 plus the 6 RSLM tests run on the merge), 2 skipped; ruff clean; 31 of 31 bug reverts caught tests pass.
Merge note: RA's text ("30 numbered silent failures, each re-introduced and caught") with RJ's term. RA checked only the 7 new entries one by one; the 30 / 30 claim waits for one full `python scripts/verify_silent_bugs.py` on main, and the test count (RA wrote 3,432, which predates the 7 new tests; the addendum said 3,043) is restated by the lead after the final suite.

**P66 · page 18, heading 7.4 · J-head, J-def · RJ (E56)**
OLD: 7.4 Verification-Gate Evaluation
NEW: 7.4 Evaluation of the Consistency Gate

**P67 · page 18, Section 7.4, first paragraph (and two new paragraphs) · B1, B3, B4, E6, X1, H6, J-pat, J-term · RB, RJ (E57) · merged**
OLD: The perturbation experiment changed 176 correct payouts by −100%, −50%, −10% and −1%, giving 704 underpayment perturbations. The first, one-sided gate caught none; the two-sided version caught all 704. On the overpayment side it caught 105 of 176 perturbations at +1%, 109 at +10% and all at +50% and above (Figure 7.5). No false alarms occurred among 560 correct claims in one control and among 4,000 correct-claim checks in a larger one (upper bounds 0.68% and 0.096%); these are notes on synthetic controls, not deployment guarantees.
NEW: The perturbation experiment used 200 synthetic claims from the first claim generator (seed 11), which pairs every bill with one policy template: a 10% co-payment, a room cap of 1% of the sum insured, proportionate deduction with stated exempt heads, and no sub-limit or deductible. These are separate from the 300 test claims of Section 7.2. Of the 200 claims, 24 are repudiated under the pre-existing-disease waiting period. Their payout is 0, which a percentage change cannot alter, and the gate checks them exactly: a repudiated claim must pay 0. The remaining 176 correct payouts were changed by −100%, −50%, −10% and −1%, giving 704 underpayments, and the gate flagged all 704. Overpayments were flagged on 105 of 176 claims at +1%, 109 at +10%, 161 at +50% and 171 at +100% (Figure 7.5). On this template the policy fixes every deduction that Eq. 3b treats as uncertain, so the lower end of the interval lies within Rs 0.66 of the correct payout on all 176 claims. The worked example claim of Section 7.1 uses the same policy terms and behaves the same way: its interval is Rs 148,274.50 to Rs 212,850.50 and its correct payout is Rs 148,275. The gate raised no false alarm on the correct payouts of 560 and 4,000 further claims from the same generator and template (seven and twenty seeds, all claims distinct; Wilson 95% upper bounds 0.68% and 0.096%). These controls cover one policy template and five combinations of engine stages.
Scalar perturbations do not resemble real errors, so we also applied 20 structural errors to the 300 test claims, whose policies vary (Appendix Table A.3; analysis plan committed before the run). Each error was applied to the engine's inputs or stage order, and the resulting payout was checked by the gate against the original policy and claim. The gate flagged every paid repudiated claim (25 of 25), every wrongful repudiation (246 of 246) and every payout that ignored earlier use of the sum insured (14 of 14). It flagged none of the 54 missed sub-limits, none of the 60 missed proportionate deductions and 8 of 56 payouts that applied the co-payment before the deductible. On these policies the median interval is 52% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims. It flagged none of the 300 correct payouts. The gate is therefore a consistency check that is tight only where the policy fixes every deduction.
A tighter variant of the gate takes every deduction that the policy and the claim fix exactly as the engine does: sub-limits whose condition matches the diagnosis, proportionate deduction when the policy names its exempt heads, and a co-payment whose condition the claim decides. On these synthetic policies every such choice is fixed, so its interval reduces to the engine's payout, within the Rs 0.50 rounding allowance, on all 176 study claims and all 246 payable test claims. It then flags all 20 structural error types, including 54 of 54 missed sub-limits and 60 of 60 missed proportionate deductions, and 53 of 53 and 48 of 48 wrong drafts in Section 7.5, with no false alarm on 7,220 correct payouts. It achieves this by recomputing the engine's rules from the same policy record with the same disease matcher, so it cannot detect an error in those shared rules. We therefore report the interval gate as the design and treat the tighter variant as a recomputation check.
Merge note: RB's text (fixed v1 gate, Option A paragraph as decided by the owner). RJ's E57 is superseded (RB removes the "X, not Y" clause and states the scope positively). "The demo claim" → "The worked example claim of Section 7.1" (RJ's term). RB's "Appendix Table X" is Table A.3. "52%" is RB's rounded median (51.6% after the P2b fix, `results/gate_error_types_v1icu.json`).

### Report page 19 (Figure 7.5, Sections 7.4 and 7.5, Table 7.2)

**P68 · page 19, Figure 7.5 · X1 · RB**
OLD (figure): seven bars, the last labelled "≥ +50%" at 176/176 (100%)
NEW (figure): eight bars: −100%, −50%, −10%, −1% each 176/176 (100%); +1% 105/176 (59.7%); +10% 109/176 (61.9%); +50% 161/176 (91.5%); +100% 171/176 (97.2%). Optional second series (room-cap breach claims, n = 72): 72, 72, 72, 72, 1, 5, 57, 67. y-axis capped at 100% (RJ).
OLD: Figure 7.5: Share of perturbed payouts flagged by the two-sided gate.
NEW: Figure 7.5: Share of perturbed payouts flagged by the two-sided gate (176 payable claims, one policy template).
Note: the figure source is not in the repository; regenerate from `results/gate_interval_position.json` → `summary.caught.<pct>.all` (Blocked item 5).

**P69 · page 19, paragraph after Figure 7.5 · X1, B1, J-term, J-pat · RB, RJ (E58, E59) · merged**
OLD: On 105 of the 176 payable claims the interval collapses to a single payout within a few paise. Where a claim breaches the room-rent cap, the median interval is 15.3% of the bill wide, and small overpayments slip through (98.6% of +1% overpayments are missed on those claims). This is the central trade-off: wider bounds lower false alarms but also reduce sensitivity to modest mismatches.
NEW: On 105 of the 176 payable claims the interval is no wider than the Rs 1 rounding allowance. On the 72 claims that breach the room-rent cap, the median interval is 15.3% of the bill wide, and 71 of 72 overpayments of +1% (98.6%) are not flagged. A wider interval lowers the false-alarm rate and also lowers sensitivity to small overpayments.
Merge note: RB's text; RJ's E58 and E59 are superseded (same fixes).

**P70 · page 19, Section 7.5, first paragraph · C2, X14, E9, J-model, J-pat · RC (C2, X14), RJ (E60, E61) · merged**
OLD: Settlements drafted by LLMs for 100 claims were checked by the gate and by LLM-based checkers (Table 7.2, Figure 7.6). The gate flagged 38 of 53 wrong Anthropic drafts (71.7%) and 42 of 48 wrong Google drafts (87.5%), with no false flags among the 99 correct drafts tested. The gains of 38 and 42 points describe a detect-and-replace pipeline, not the gate's standalone precision, and are an upper bound because the replacement is the engine's own answer.
NEW: Section 7.2 measures whether a language model can compute the payout. This section measures whether a checker detects a payout that is incorrect. The drafts come from the September 2026 study, not from the models of Section 7.2. Haiku 4.5 and Gemini 2.5 Flash-Lite each drafted a settlement with chain-of-thought at temperature 0 for 100 synthetic claims from the earlier claim generator. The drafts agreed with the reference on 47% and 52% of claims, which leaves 53 and 48 incorrect drafts on which to measure detection. The gate flagged 38 of 53 incorrect Haiku 4.5 drafts (71.7%, 95% interval [58.4, 82.0]) and 42 of 48 incorrect Gemini 2.5 Flash-Lite drafts (87.5% [75.3, 94.1]). It flagged none of the 99 correct drafts (0 of 47 and 0 of 52; upper bounds 7.6% and 6.9%). Replacing each flagged draft with the engine's answer raised agreement by 38 and 42 points. This is an upper bound, because the replacement is the reference answer itself.
Merge note: RC's text ("Claude Haiku 4.5" shortened to the house name); RJ's E60 and E61 are superseded (model names and the upper-bound statement are in RC's text).

**P71 · page 19, Section 7.5, checker sentence · E7, X9, E9, J-model, J-pat, J-cite · RA (E7, E9), RJ (E62) · merged**
OLD: LLM checkers did worse: chain-of-verification flagged 25% to 37% of correct drafts, a Haiku judge flagged nothing, and a Gemini judge lowered accuracy by 27 and 29 points.
NEW: The LLM-based checkers performed worse. Chain-of-verification [28] flagged 26% to 37% of correct drafts. A Haiku 4.5 judge flagged none of the 100 Haiku 4.5 drafts and 1 of the 100 Gemini 2.5 Flash-Lite drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 27 points on Haiku 4.5 drafts and by 29 points on its own drafts.
Merge note: RA's content; RJ's wording, model names for the draft sources and citation (RJ's [26] is [28] here). Assembler: "25%" → "26%" to match Table 7.2's chain-of-verification row (26%) and RC's computation (25.5% and 36.5% of correct drafts, `results/b4_gate_detection.json`).

**P72 · page 19, Section 7.5 · H10, J-term · RB (H10), RJ (E63) · merged**
OLD: This agrees with documented position, verbosity and self-preference effects in LLM judges [9, 10]. A line-item gate variant that appeared to add 48 points was withdrawn because it falsely flagged 98% to 100% of correct drafts.
NEW: This is consistent with the position, verbosity and self-preference biases reported for LLM judges [9, 10].
Merge note: RB cut the second sentence (kept once, in Table 7.4); RJ reworded the first.

**P73 · page 19, Table 7.2 (columns, rows, one new row, caption) · C2, E7, X9, E9, J-model, J-term, J-cite · RC (C2), RA (E7, E9), RJ (E64) · merged**
OLD (table header): Checker Before After Missed FA
NEW (table header): Checker | Missed | False alarm | Before | After (row values move to the new columns)
OLD (table row label): Gate, Google drafts
NEW (table row label): Gate, Gemini 2.5 Flash-Lite drafts
OLD (table row label): Gate, Anthropic drafts
NEW (table row label): Gate, Haiku 4.5 drafts
OLD (table row label): Self-consistency
NEW (table row label): Self-consistency [27], Gemini 2.5 Flash-Lite drafts
OLD (table row label): Chain-of-verification
NEW (table row label): Chain-of-verification [28], Haiku 4.5 drafts
OLD (table row label): Judge: Claude Haiku
NEW (table row label): Judge: Haiku 4.5, Haiku 4.5 drafts
OLD (table row label): Judge: Gemini, Anthropic drafts
NEW (table row label): Judge: Gemini 2.5 Flash-Lite, Haiku 4.5 drafts
ADD ROW: Judge: Gemini 2.5 Flash-Lite, Gemini 2.5 Flash-Lite drafts | 67% | 58% | 52% | 23%
OLD (caption): Table 7.2: Checker comparison on 100 drafted claims. "After" is the flag-and-replace pipeline; "Missed" is the share of incorrect drafts passed and "FA" the share of correct drafts flagged.
NEW (caption): Table 7.2: Checkers on 100 synthetic claims drafted with chain-of-thought by Haiku 4.5 and Gemini 2.5 Flash-Lite (OpenRouter, temperature 0, September 2026). "Missed" is the share of incorrect drafts passed and "False alarm" the share of correct drafts flagged. "Before" and "After" give agreement with the reference before and after each flagged draft is replaced by the engine's answer, which is an upper bound.
Merge note: RC's column order and caption, RA's added row (values from `runs/b4_scaled/results.json` → `summaries`) and route, RJ's row labels (draft source of each row checked against HEADLINE B4-2b) and "False alarm" header.

### Report page 20 (Figure 7.6, Section 7.6, Table 7.3, new 7.7, 7.8)

**P74 · page 20, Figure 7.6 labels · J-model, E7 · RJ (E65), RA (E7)**
OLD (figure label): Gate (Google drafts)
NEW (figure label): Gate (Gemini 2.5 Flash-Lite drafts)
OLD (figure label): Gate (Anthropic drafts)
NEW (figure label): Gate (Haiku 4.5 drafts)
OLD (figure label): Judge: Claude Haiku
NEW (figure label): Judge: Haiku 4.5
OLD (figure label): Judge: Gemini (Anthropic drafts)
NEW (figure label): Judge: Gemini 2.5 Flash-Lite (Haiku 4.5 drafts)
ADD (figure bar): Judge: Gemini 2.5 Flash-Lite (Gemini 2.5 Flash-Lite drafts), values as the new Table 7.2 row
NEW (figure axis, panel b): Share of drafts (%); both axes capped at 100%

**P75 · page 20, Section 7.6 · H12, J-term · RF (H12), RJ (E66) · merged**
OLD: Auxiliary components were evaluated but are not relied on for the principal claims, since several rest on weak or synthetic evaluation sets (Table 7.3).
NEW: Table 7.3 reports the components the product relies on beyond the engine and the gate. All bills, letters and claims are synthetic. Labels made by a model are marked as such. The award-based models are reported in Appendix B.
Merge note: RF's text; RJ's E66 is superseded (RF moves the weak components out of the table).

**P76 · page 20, Table 7.3 (replace) · H12, F4, F5, F7, X12, E5, J-term, J-model · RF, RA (E5, X12), RJ (E67) · merged**
OLD (table): Policy parsing Field precision 46/50 = 0.92 [0.81, 0.97] (model-judged); against a reviewed silver set (25 policies, 15 fields) precision 0.752, recall 0.529 Bill reading 600 bill images, payable exact: Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204 Claim reader 140 test claims: 26 exact before eight dev-set fixes, 140 after
NEW (table rows):
Policy parsing (130 policies, rule-based parser, no manual correction) | Field precision 45/50 = 0.90 [0.79, 0.96], judged by a language model against the source page. Against a silver-standard set (21 hospitalisation policies, 15 fields; two language-model annotators, disagreements decided by one author): precision 0.741, recall 0.514, F1 0.607 [0.542, 0.670]
Bill reading (600 synthetic bill images) | Payable amount within Rs 1: Gemini 2.5 Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204 as run; OCR plus rules 444 after three corrections written from these failures (post hoc)
Claim reader (140 synthetic test claims of a separate 200-claim set, text) | Payable amount within Rs 1: 26/140 before corrections made using the 60-claim development set, 140/140 after (the test set was scored both times)
Wrongful-deduction detection | 140 synthetic test claims, 122 settlement letters: 115 of 116 wrongful deductions found and none flagged wrongly (0 of 434 correct deductions called unsupported); F1 0.996 [0.986, 1.000]
Appeal letters (450 drafts by Haiku 5.5, Sonnet 5.5 and Opus 5.5) | Real errors in first drafts, by one author's reading: Haiku 5.5 1/150, Sonnet 5.5 0/150, Opus 5.5 0/150; all 12,163 figures traced to the fact record; of 30 delivered letters read by one author, 16 fine, 8 with a wrong argument, 6 with a wrong fact
The rows Entailment, Outcome model, Retrieval, Clause flags and Contamination move to Appendix B (P78).
OLD (caption): Table 7.3: Headline figures for supporting components (synthetic data; several labels come from models or rules).
NEW (caption): Table 7.3: Supporting components the product relies on (synthetic data; labels made by language models or rules are marked).
Merge note: RF's table; RA's E5 phrase "of a separate 200-claim set" and RA's X12 row (RF had put the wrongful-deduction result inside the claim-reader row; it is now one row, RA's, so it is not stated twice); RJ's E67 terms ("judged by a language model", "silver-standard", model names, "all 12,163 figures traced to the fact record") applied; RJ's caption wording merged with RF's. RJ's cell edits for the five moved rows are folded into Appendix B. The OLD table runs on to the five moved rows and RJ checked each cell separately (E67).

**P77 · page 20, new Section 7.7 after 7.6 · X11, I1 · RF · insert**
INSERT after: Auxiliary components were evaluated but are not relied on for the principal claims
NEW: 7.7 Policy Assistant in English, Hindi and Voice
The assistant was evaluated on generated dialogues and questions, with each analysis plan fixed before the sets were scored. About half of the dialogues and 50 of the explainer questions in each test are in Hindi or Hinglish, and no real user took part. In the first test (50 dialogues and 350 explainer questions, three samples each), Haiku 5.5 and Sonnet 5.5 filled the household profile with slot accuracy 0.970 and 0.964, against 0.659 for the template path; on the Hindi and Hinglish dialogues the figures were 77/81, 75/81 and 49/81. On 50 Hindi and Hinglish explainer questions, answers matched the parsed policy field in 145/150 and 146/150 samples, against 40/50 for the template. A third test with newly generated wordings scored lower for both paths (Haiku 5.5 0.523, template 0.432; Hindi 60/150 and 18/50). An audit traced the drop to the keyword router, which reached the intended policy field for 109 of 250 wordings. The model path did not meet all of its pre-specified criteria in any test (Haiku 5.5 and Sonnet 5.5 in the first, Haiku 5.5 in the second and third), so the template path is the default and the model path is optional. On model replies it was not designed from, the fact lock detected violations with F1 0.806 [0.731, 0.879] in the second test and 0.625 [0.500, 0.737] in the third. For voice, 30 real clips (15 English, 15 Hindi) were transcribed by a speech service (Sarvam saaras:v4) and passed to the offline explainer. After number words were normalised, the transcript led to the same answer as the typed question on all 130 parsed policies for 28 of 30 clips [0.79, 0.98], 14 of 15 in Hindi. A Whisper model adapted on synthetic insurance speech lowered the script word error rate from 0.191 to 0.058 but did not exceed the service on answers (27 against 28 of 30), so it is not used.
Note: inserted after Table 7.3 ("Claude Haiku 5.5" in RF's text shortened to the house name).

**P78 · page 20, Section 7.7 (becomes 7.8) · H11, E3, J-head, J-term, J-cur · RF (H11), RJ (E68 to E71) · merged**
OLD: 7.7 Withdrawn Findings and Silent Bugs Several early findings were wrong and are kept as withdrawn (Table 7.4). Thirty "silent" bugs were also numbered, each producing a plausible wrong number rather than an error. An unknown sum insured treated as Rs. 0 underpaid 66 of 76 specifications, and for a time the engine ignored a policy's own exclusions. In every case nothing crashed; a separate check found the fault.
NEW: 7.8 Withdrawn Findings and Silent Failures
Four early findings were withdrawn after validation (Table 7.4). Thirty silent failures (defects that produced plausible incorrect outputs without raising errors) were found and fixed during development, before the reported numbers were produced. Each was found by a separate check, not by a crash. Appendix C lists them with the check that found each one, and Section 7.3 reports the test that re-introduces them.
Merge note: RF's text; RJ's E68 heading is the same, and E69 to E71 are superseded by RF's condensed paragraph (the examples move to Appendix C).

### Report page 21 (Table 7.4, Sections 8 and 9)

**P79 · page 21, Table 7.4 · J-term · RJ (E72)**
OLD (table header): First number
NEW (table header): Reported value
OLD (table header): What it actually was
NEW (table header): Reason for withdrawal
OLD (table cell): 212 of 353 test examples were in training
NEW (table cell): 212 of 353 test examples also appeared in the training data
OLD (table cell): A four-document test split
NEW (table cell): The test split held only four source documents
OLD (table cell): A proxy marking 52.7% of the corpus relevant
NEW (table cell): The relevance proxy marked 52.7% of the corpus as relevant
OLD (table cell): Falsely flagged 98–100% of correct drafts
NEW (table cell): Flagged 98% to 100% of correct drafts

**P80 · page 21, Section 8, paragraph 1 · J-pat (personified abstractions; X, not Y) · RJ (E73)**
OLD: The strongest LLM setup agrees closely with the synthetic reference, but that does not make verification redundant. Agreement measures whether a model reproduces the applied rules; auditability asks whether a reviewer can trace each deduction to the policy evidence behind it. The two are not interchangeable, and the project's own bug history is the concrete case for the latter.
NEW: The highest-scoring LLM configurations agree closely with the synthetic reference, but verification is still needed. Agreement measures whether a model reproduces the applied rules. Auditability means that a reviewer can trace each deduction to the policy evidence behind it, and a high agreement score does not provide it. The thirty silent failures in Section 7.8 each produced a plausible but incorrect amount, which is why each amount needs to be traceable to its rule.
Note: "Section 7.7" → "Section 7.8" (RF's renumbering).

**P81 · page 21, Section 8, paragraph 2, first two sentences · B4, J-term · RB, RJ (E74) · merged**
OLD: The gate caught every underpayment in the reported test, but this does not mean it catches every incorrect settlement. A wrong policy field can change engine and gate together, and a modest deviation can sit inside a broad interval.
NEW: The gate flagged every scalar underpayment on claims from one policy template. On varied policies it missed most structural errors, such as a missed sub-limit or a wrong stage order. A wrong policy field can also change the engine and the gate together.
Merge note: RB's text; RJ's E74 is superseded.

**P82 · page 21, Section 8, paragraph 2 · F7, J-term · RJ (E75), RF (F7 number) · merged**
OLD: On the reviewed silver set the parser reaches only 0.529 recall, so upstream extraction remains the weakest link.
NEW: On the reviewed silver-standard set the parser's recall is 0.514 (F1 0.607), so policy extraction is the least reliable stage of the pipeline.
Merge note: RJ's wording with RF's current figure (0.529 is the superseded hub figure; N-R6-8b, N-R6-10).

**P83 · page 21, Section 8, last sentence · H15, A1, A2, X3, J-term · RF (H15), RA (A1, X3), RAW (A2), RJ (E76) · merged**
OLD: The synthetic reference comes from the same rule framework as the engine, so we test implementation agreement and not agreement with an insurer; the 40-claim hand check is only a small step away from that circularity.
NEW: The synthetic reference comes from the same rule framework as the engine, so these experiments measure implementation agreement (Section 3) and not agreement with an insurer. The 40 reference values computed manually by the two authors follow the same policy sheets and rule descriptions, so they check the arithmetic and the reading of each sheet; they do not test the rules themselves. Real Ombudsman awards do not provide an external reference either: in a sample of 80 health awards only 11 allowed the disputed deduction to be recomputed, and on those the engine matched the insurer in 5 and the Ombudsman in 5 (Section 7.2).
Merge note: RF's H15 text is the base; RA's "by the two authors"; RJ's "(Section 3)" and the second "not" turned into a positive clause; RAW's appended sentence, reworded at its start because "Real awards do not remove it" referred to the cut phrase "that circularity".

**P84 · page 21, Limitations 1 to 6 · A2, F7, F5, B3, B4, D1, D5, A3, X3, E10, H16, J-term · RAW, RF, RD, RB, RA, RJ (E77, E78) · merged**
OLD: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available.
NEW: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available. Ombudsman awards do not fill this gap: in a sample of 80 health awards, 11 stated enough to recompute one disputed deduction, none stated a policy UIN, and 67 concerned public-sector Mediclaim versions not in the library.
OLD: 2. Policy-field extraction was reviewed by model annotators and one person, and recall on the reviewed set is only 0.529. Award labels come from rules.
NEW: 2. The 130 policy specifications were produced by the parser without manual correction. Against a silver-standard set made by two language-model annotators and reviewed by one author, the parser's recall is 0.514 and F1 0.607. Field precision and the redaction reference labels were judged by language models. Award labels come from rules.
OLD: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review.
NEW: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review. The stage order is a modelling choice, and the engine follows the wordings' deductible-first order only for products typed as top-ups. The engine has no input for a cover of List I items (a consumables or "claim shield" cover, offered in 24 of the 110 standalone products' texts), so with such a cover it under-pays by the value of those lines.
ADD (new item 4, after item 3): 4. The consistency gate's interval is tight only when the policy fixes every deduction. On the 300 varied test policies its median width is 52% of the bill and it missed most structural errors.
(Old items 4, 5 and 6 become 5, 6 and 7.)
OLD: 5. Hand checks used a single reader, so no inter-rater agreement exists.
NEW: 6. Manual verification of the engine covers 40 claims, computed independently by the two authors and then adjudicated. The authors also designed the rules it checks, so it is not an independent check of the rules, and no assessor outside the project took part.
OLD: 6. Exact model identifiers, API versions and decoding settings are incomplete, and no user study has tested whether policyholders understand the explanations or decide better.
NEW: 7. No user study has tested whether policyholders understand the explanations or make better decisions. Table A.2 lists the model identifier sent, the API version and the decoding settings of every run; the model snapshot returned by each API, and the effort level the newer Claude models used when none was sent, were not recorded.
Merge note: item 1 RAW; item 2 RF (RJ's E77 terms applied: "language-model annotators"); item 3 RD; new item 4 RB; item 5 (now 6) RA's X3 text with RJ's E78 ("independently ... adjudicated"; "not an independent check of the rules"); item 6 (now 7) RA's E10/H16 content in RF's order (user study first, then the table pointer).

### Report pages 21 and 22 (Section 10)

**P85 · page 21, Section 10 · J-term ("vague cases") · RJ (E79)**
OLD: Vague cases should go to a human reviewer.
NEW: Ambiguous cases should be referred to a human reviewer.

**P86 · page 22, Section 10, second paragraph · X5, I3, H3 · RF, AHF (owner items 5.3, 5.4; supersedes RF's NEW) · merged**
OLD: The award corpus contains personal data. The application shows award text only after redaction, which on 50 held-out awards reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against model-written reference labels. Any release requires written permission, a recorded redaction process, a takedown contact, a licence statement and legal review, and must respect India's Digital Personal Data Protection Act, 2023.
NEW: The award corpus contains personal data. Complainant names appear in 12,791 records and policy numbers in 5,472, and many awards state a medical condition, which is sensitive personal data under India's Digital Personal Data Protection Act, 2023. The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time. A request for https://www.cioins.co.in/robots.txt on 28 November 2026 returned HTTP 404 (not found), so the site publishes no robots.txt file. The Council publishes the awards but states no reuse licence, and no position from the Council was obtained; a university's permission covers our use, not the publisher's rights. Our academic supervisor gave permission to use and release the corpus, and the written permission is attached to this report. The corpus was released on Hugging Face on 28 November 2026 (dakshchpra12/bima-sahayak-ombudsman-awards, revision 484d3b4) under the statement "No licence granted; research use only", with a datasheet that excludes uses such as profiling or contacting any named person. The release keeps complainant names, phone numbers, addresses and email addresses as printed in the published awards, beside the medical conditions those awards describe; by pattern, which over-counts, phone numbers occur in 2,386 records, address blocks in 5,838 and email addresses in 392. Keeping them was the project owner's decision (decision N3, 11 November 2026), made with the supervisor's permission, to release the awards as the Council published them; no pseudonymisation was applied, and whether a later version removes names and contact details has not been decided. Before release, 12-digit groups in the shape of an Aadhaar number (37 occurrences in 24 records) and PAN-shaped strings (8 in 7 records) were masked by pattern; numbers written in other forms are not caught. Removal requests can be sent to dc163@snu.edu.in, and removed records are listed in the next version's changelog. Inside the application, precedents are shown by citation (case number, centre, year and outcome), and award excerpts are shown only after automatic redaction. On 50 held-out awards the redactor reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against reference labels written by language models, so about one personal span in six can remain in an excerpt. The shipped precedent index stores citation fields and the word counts of each award, which include name tokens, but no readable award text.
Merge note: AHF's paragraph (`reports/review/OWNER_AHF.md`, AHF-1) supersedes RF's NEW: the owner's collection text and the robots sentence are added, what the release keeps and why (N3) replaces "Names, phone numbers, addresses and email addresses were kept as printed in the published awards.", and the revision is 484d3b4 (data files unchanged since the 8f55e58 release; HEADLINE N-B9-3). RF's takedown and licence sentences are unchanged. "The project owner" may be replaced by the owner's name.

### Report page 22 (Section 11)

**P87 · page 22, Section 11, first sentence · J-term, C1 · RJ (E83)**
OLD: This report presented Bima Sahayak, a policy-grounded framework for LLM-assisted health-insurance claim settlement.
NEW: This report presented Bima Sahayak, a policy-grounded framework that supports policyholders with health-insurance claims, in which language models assist with reading and explanation.

**P88 · page 22, Section 11, results sentence · H4, G2, B4, J-pat · RC (H4b), RB (B4), RP (G2), RJ (E80) · merged**
OLD: On synthetic data the best configuration agreed with the reference on 99.0% of claims, and the gate detected every named underpayment perturbation while LLM judges failed as checkers.
NEW: On synthetic claims the engine agreed with both authors' adjudicated manual calculations on 40 of 40 test claims (medical match) and computed each claim in under 1 ms without an API call. On claims sharing one policy template the gate detected every injected underpayment perturbation, while on varied policies it missed most structural errors. It flagged 80 of 101 incorrect LLM-drafted payouts without a false flag. The LLM judges missed almost every incorrect draft (Haiku 4.5) or flagged most correct ones (Gemini 2.5 Flash-Lite). The most accurate language-model configurations agreed with the engine's reference on 98.0% to 99.7% of claims, and paired tests did not separate them.
Merge note: RC's H4b is the base; RB's one-template and varied-policy clause (B4 Conclusion edit); RP's "most accurate configurations ... paired tests did not separate them" for RC's "strongest language models"; RJ's E80 is superseded.

**P89 · page 22, Section 11 · J-pat · RJ (E81)**
OLD: The experiments also show where the work is weak:
NEW: The experiments also show three limitations:

**P90 · page 22, Section 11 · J-pat · RJ (E82)**
OLD: Our conclusion is deliberately modest. Deterministic computation
NEW: Deterministic computation

### References (new entries)

**P91 · References · J-cite, I2 · RF, RJ (E87, E88)**
NEW: [24] Insurance Regulatory and Development Authority of India: Master Circular on Protection of Policyholders' Interests, 2024, Ref. IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 September 2024.
NEW: [25] Insurance Samadhan: home page, https://www.insurancesamadhan.com/ (accessed 28 November 2026).
NEW: [26] Yao, S., Shinn, N., Razavi, P., Narasimhan, K.: τ-bench: A benchmark for tool-agent-user interaction in real-world domains. arXiv:2406.12045 (2024).
NEW: [27] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., Zhou, D.: Self-consistency improves chain of thought reasoning in language models. In: ICLR (2023).
NEW: [28] Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., Weston, J.: Chain-of-verification reduces hallucination in large language models. In: Findings of ACL (2024).
Note: [26] to [28] were written by RJ from memory, without web access; the owner checks them before adding (Blocked item 9).

### New appendices

**P92 · Appendix A, Table A.1: every language model run on settlement · O1a, H8 · RP**
NEW: the table "Appendix Table A.1: Every language model run on settlement computation" in `reports/review/RP.md` (ten studies, 17 Sep to 28 Nov 2026), with its "Not run" line changed to: "Not run: Opus 4.5 and Fable 5.2 at low effort on B3 (refused by the pre-set spending cap, 12 Nov); Fable 5.2 structured JSON on B3 (API credit exhausted, 28 Nov)."

**P93 · Appendix A, Table A.2: model identifiers, API versions and decoding settings · E10, H16 · RA**
NEW: the first table of `reports/review/model_ids_table.md` ("Settlement and verification experiments in the report"), with its transport notes as the table note.

**P94 · Appendix A, Table A.3: gate detection of structural errors · B4 · RB**
NEW: the 20-row table "Error types on the 300 test claims" in `reports/review/RB.md` (fixed v1 gate, `results/gate_error_types_v1icu.json`), columns: error, claims where the payout changed, flagged, miss rate [Wilson 95%]. Caption: "Table A.3: Gate detection of structural errors on the 300 test claims (synthetic bills, varied synthetic policies). Reference: current engine. A claim counts for an error only if the error changes its payout by more than Rs 1."

**P95 · Appendix B: Exploratory components · H12, H5, F1, F3, F8, F9, X2, X4, O1c · RF, RJ (E15); placeholders for RENC**
NEW: Appendix B. Exploratory Components
These components use the award corpus or clause labels. They are shown in the demo only as estimates, or not at all, and no principal claim rests on them. Award labels (outcome, denial ground) come from rules applied to the award text.
1. Entailment (794 test examples from five held-out award books, 229 awards; macro-F1). Fine-tuned encoders: ModernBERT-large 0.727 [0.690, 0.761], bert-base 0.699, InLegalBERT 0.696, Legal-BERT 0.695, InLegalBERT with ContractNLI 0.685. Prompted: 3-shot Opus 5.5 0.793 [0.754, 0.830], 3-shot Sonnet 5.5 0.790, 3-shot Haiku 5.5 0.745. Every fine-tuned encoder scored below 3-shot Opus 5.5 after Benjamini-Hochberg correction (ModernBERT-large −0.067 [−0.115, −0.019]), so the pre-specified hypothesis that fine-tuning beats prompting is not supported. The demo uses a fine-tuned InLegalBERT model because it runs on a CPU without API calls. On life-insurance awards, the ContractNLI stage changed the score by −0.025 to +0.050 across the four encoders, in both directions. **[RENC result]**
2. Outcome prediction (2,308 health awards from 20 award books; because awards from the same book are correlated, the effective sample size is about 111, with a design effect of 21 to 30). Accuracy with cross-validation grouped by book: LightGBM with TF-IDF 0.847 [0.757, 0.911], LightGBM on metadata 0.834, logistic regression 0.789, majority class 0.466. On a time split (test years 2013 and 2014, 573 awards) the share of complaints allowed fell from 63% to 15%. Uncalibrated models scored at or below the test-years majority class (0.846); after isotonic calibration on the last training year, LightGBM on metadata scored 0.963 [0.948, 0.977]. The shift most likely reflects which award books fall in which year. In the demo the model's estimate is shown beside an appeal letter with its caveats and its sensitivity to inputs unrelated to the merits; it does not change the letter.
3. Retrieval (200 queries from 4 documents; graded relevance from shared denial grounds, never checked by a person; nDCG@10). Random 0.288, BM25 0.350, BGE-M3 0.459, reciprocal rank fusion 0.435; BGE-M3 minus fusion +0.023 [−0.003, +0.050], not established. The demo uses BM25, which runs on the laptop without an embedding model.
4. Clause flags (186 clauses in the human test set, labelled by both authors and adjudicated; macro-F1 over four flags). The classifier scored 0.347 [0.229, 0.435]; a zero-shot Sonnet 5.5 baseline scored 0.393 [0.298, 0.469]; no arm is distinguishable from another. No flag reached a precision of 0.80 in grouped cross-validation, so every flag is shown only as "possible". On the two models' agreement labels (silver-standard) the classifier scored 0.840, which measures agreement with models, not with people. **[RENC result: InLegalBERT and Legal-BERT on the same 186 clauses]**
5. Contamination. Published awards may have appeared in the pretraining data of the language models, and no date split isolates them, because every award predates the models (0 of 6 cut-offs usable). We ran exploratory contamination tests based on the black-box method of Oren et al. [21]. An exchangeability test was significant on Qwen2.5-3B (p = 0.0105), not on Qwen2.5-0.5B (p = 0.21), and not on the pre-specified replication with SmolLM3-3B-Base (p = 0.102). A guided-completion test found no sign of memorisation in Haiku 4.5 (−0.0051 ROUGE-L [−0.0084, −0.0018]) and a small positive gap in Gemini 2.5 Flash-Lite (+0.0073 [+0.0002, +0.0143]). We conclude that contamination of the award corpus can be neither shown nor excluded. It can affect only the components in this appendix: the settlement claims were generated for this project in 2026 by our own generator. None of these tests covered the models in Section 7.2.
Merge note: RF's appendix ("Appendix X"), with RJ's E15 wording for the moved contamination sentences ("pretraining data of the language models", "based on the black-box method of Oren et al. [21]") and RJ's "silver-standard".

**P96 · Appendix C: Silent failures · H11, E3 · RF, RA**
NEW: a table of the thirty defects (number, what went wrong, effect, the check that found it, whether the re-introduction harness covers it). Source rows: `docs/EXPLAINED.md` (bug table from line 699) and `scripts/verify_silent_bugs.py` `REVERTS`. Coverage column: all 30 are in `REVERTS` since `0cc01df` (RA's E3 table gives the 7 added entries, 22 to 27 and 29) [lead: confirm after the final harness run].

### Front matter and title (pages 1 to 6, not in the supplied PDF)

**P97 · Declaration · I5, J-decl · RF, RJ (E84) · merged (identical)**
OLD (front matter, examiner's quotation): my ideas in my own words
NEW: our ideas in our own words (and "we", "our" for every "I", "my" in the declaration)

**P98 · Acknowledgement · J-ack · RJ (E85, E86)**
OLD (front matter, examiner's quotation): Regards, Daksh Chopra Amey Gautam
NEW: Daksh Chopra Amey Gautam
OLD (front matter, examiner's quotation): patience, understanding and steady support, which sustained us through every stage
NEW: support throughout the project
OLD (front matter, examiner's quotation): shape Bima Sahayak from an initial idea into a carefully evaluated research prototype
NEW: develop and evaluate Bima Sahayak

**P99 · Code and data availability (new statement, after the Conclusion or before the References) · I5 · RF; revision AHF-2**
NEW: Code and data availability. The source code, the analysis plans, the result files with their run metadata (code version, seed and input hashes) and the tests are in the GitHub repository https://github.com/dakshbillcut/bima-sahayak, which is private at the time of submission; access is available to the examiners on request. The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision 484d3b4), for research use only. Policy wordings and award PDFs are not redistributed; the repository lists their source URLs and SHA-256 hashes.

**P100 · Author contributions (new statement; draft from the records, owner to complete) · I5 · RF**
NEW: Daksh Chopra directed the project, wrote and ran the code and experiments, and made the manual verification of the pre-admission estimates (C2), the review of the policy-reading silver-standard set (C1) and the appeal-letter review (C7). Daksh Chopra and Amey Gautam each computed the 40 reference claims by hand (C3) and labelled the 300 policy clauses (C4) independently, and settled their disagreements together. [Owner: add who wrote which report sections, and Amey Gautam's other contributions.]

**P101 · Title · I1, J-term · RF (proposal), RJ (E89)**
OLD (front matter, examiner's quotation): End-to-End Agentic AI ... for Bharat
NEW (proposal, owner decides): Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims

### OLD strings checked against the extracted text

Every OLD and INSERT-anchor string above (144) was searched in `report_pages_7-23.txt` after normalising whitespace, line-break hyphens, quotes, dashes and the PDF's minus glyph. **128 were found; 16 were not**, all for layout reasons (or because the page is not in the PDF), listed here. None is a misquotation.

| Block | OLD | Why not in the extract |
|---|---|---|
| P20 | Executable PolicySpecs 130 (110 standalone hospitalisation) Structured policy records | table cells wrap across lines in the PDF, so the extract interleaves the cells of adjacent columns ("130 (110 standalone hospitali- Structured policy records / sation)"); the text is on PDF page 4 (report page 10) |
| P20 | 18 exclusions, 145 non-payable items, 46 definitions | table cells wrap across lines in the PDF, so the extract interleaves the cells of adjacent columns ("130 (110 standalone hospitali- Structured policy records / sation)"); the text is on PDF page 4 (report page 10) |
| P35 | and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and… | the extract sets the subscripts of D_lo and D_hi on the next line ("D is the sum ... / lo"); the sentence is on report pages 13-14 |
| P44 | Design file committed | figure labels wrap inside the boxes and the extract interleaves boxes ("Design file Paid model call / committed or training run"); Figure 6.1, report page 15 |
| P44 | Result file + provenance stamp | figure labels wrap inside the boxes and the extract interleaves boxes ("Design file Paid model call / committed or training run"); Figure 6.1, report page 15 |
| P44 | Marked withdrawn, kept | figure labels wrap inside the boxes and the extract interleaves boxes ("Design file Paid model call / committed or training run"); Figure 6.1, report page 15 |
| P44 | holds / wrong | figure labels wrap inside the boxes and the extract interleaves boxes ("Design file Paid model call / committed or training run"); Figure 6.1, report page 15 |
| P50 | Amount (Rs.) | the y-axis label is rotated and extracted reversed (").sR( tnuomA"); Figure 7.1, report page 16 |
| P51 | Amount (Rs.) | rotated y-axis label (as P50) and a category label split over two lines; Figure 7.2, report page 16 |
| P51 | Room Rs. 5,000/day above cap | rotated y-axis label (as P50) and a category label split over two lines; Figure 7.2, report page 16 |
| P68 | seven bars, the last labelled "≥ +50%" at 176/176 (100%) | descriptive OLD for a figure (bar list), not quoted text; Figure 7.5, report page 19 |
| P97 | my ideas in my own words | front matter (pages 1 to 6) is not in the supplied PDF; OLD is the examiner's quotation |
| P98 | Regards, Daksh Chopra Amey Gautam | front matter, as P97 |
| P98 | patience, understanding and steady support, which sustained us through every stage | front matter, as P97 |
| P98 | shape Bima Sahayak from an initial idea into a carefully evaluated research prototype | front matter, as P97 |
| P101 | End-to-End Agentic AI ... for Bharat | title page, as P97 |

**Edit counts.** 101 edit blocks (P01 to P101), holding 144 OLD or anchor strings and 165 NEW or ADD lines. 36 blocks merge edits from two or more agents: P01, P08, P14, P15, P20, P21, P22, P25, P34, P41, P49, P53, P54, P55, P56, P57, P58, P59, P60, P61, P65, P67, P69, P70, P71, P72, P73, P75, P76, P78, P81, P82, P83, P84, P88, P97. Every one of RJ's 89 edits (E01 to E89), RD's 9 and every edit in RA, RAW, RB, RC, RF and RP is in a block (checked by hand against each file's edit list).


## 3. New evidence

Every new or recomputed result from the review round. Provenance is as stamped in each file (`_provenance`), or as
the owning agent recorded it. All claims, bills and letters are synthetic. Total paid spend: **$10.38** (RP, cap
`R_review`); everything else $0.

| Result | Path | Provenance (as stamped) | Cost (USD) | File |
|---|---|---|---|---|
| Fable 5.2 chain-of-thought on the 300 test claims: v1 295/300 = 0.983 [0.962, 0.993], v2_wait 298/300 = 0.993 [0.976, 0.998], v2_both 0.983; catastrophic 5 / 2; MAE Rs 2,334 / 560; 300 calls, 0 errors; batch turnaround 130 s (not per-call latency) | `results/b3_review_fable52_llm_cot.json`; rows `runs/b3_review/review_fable52_llm_cot/rows.jsonl` (gitignored) | design `62e63b1` committed before the call; run 2026-11-28T01:46Z, batch `msgbatch_019qbrvMrXk2woCNFQ1Lj3uv`; input `test.json` 9208db34f26c436e; no seed (models unpinned) | 10.38 | RP |
| Full test grid, 23 cells × 3 readings, with and without ambulance; McNemar families (50 and 55 pairs); PAL v. direct within model; Fable 5.2 method pairs | `results/b3_review_grid.json`; `reports/review/RP_tables.md` | `scripts/b3_review_grid.py`, commit `87c7864`; inputs keys_v2 27cde50b2621498c, rows main 74485d06, others d3d2b0da, others_sonnet46 d5a501be, reserve_fable52 aa7d0d58, review CoT 64bd89de | 0 | RP |
| Cost, tokens and engine time per claim, 28 arms (22 default + 5 effort + Fable 5.2 CoT); PAL effect per model; INR rate | `results/cost_latency_per_claim.json` | `scripts/cost_latency_per_claim.py`, commit `b3384402349f` (dirty: untracked outputs), branch `lead/rpaid`, 2026-11-28T01:48:35Z, 10 timing passes; committed `c87c701`. Supersedes RC's first run (`eefd3db340a4`, 30 passes, committed `eb3902f`: engine 0.099 ms, 0.628 ms with parse and gate); current file: 0.082 ms and 0.247 ms | 0 | RC, RP |
| Prompt identity check: keyword sheet reproduces all 1,200 B3 test prompts of `3b15a9f` (sha256 ba93a492...948412); token counts 30/30 equal to stored | `tests/test_describe_b3.py`; `src/bima/models/deduction_a1.py` (`sheet="keyword_b3"`, `9ad011b`) | — | 0 | RP |
| Per-arm exact, Wilson, catastrophic, MAE, cost on v1 / v2_wait / v2_both; McNemar between models (50, pre-specified; reproduces `b3_analysis.json`), within model (31, post hoc), effort (7, post hoc); top-arm errors | `results/review_b3_stats.json` | `scripts/review_b3_stats.py`, git `458b9fce55cc` (dirty only by the untracked output), 2026-11-28T01:43:43Z; inputs keys_v2 27cde50b2621498c, b3_rescore_medical 48c26eb05ec4c12d, b3_analysis 3eca487d0e3b1bc6, answer-key audit e16ad83f3acdfc27, row files as listed in RA | 0 | RA |
| Award lines: 15,305 = 3,254 + 11,441 + 508 + 57 + 40 + 5 | `results/review_award_lines.json` | `scripts/review_award_lines.py`, git `458b9fce55cc`, 2026-11-28T01:43:42Z; inputs awards.jsonl ec1a909cc828aad9, awards_recent.jsonl a305f9ac4b954fda, award_dedup b4df83f27a1502e5 | 0 | RA |
| Model IDs as sent, transport, API version, temperature, effort, max_tokens per run (Table A.2) | `reports/review/model_ids_table.md` | read from result files and code | 0 | RA |
| Silent-bug harness: 7 entries added (22-27, 29), each caught by its selector, checked one by one; 30 entries in `REVERTS` | `scripts/verify_silent_bugs.py` (`0cc01df`); tests `86606e5`, `a0c57d2`, `e6a077d`, `2004f28` | full harness not run [lead: confirm after the final harness run] | 0 | RA |
| Award sample (80 = 30 corpus-wide + 50 deduction-mention) | `results/a2_award_sample.json` | `scripts/a2_draw_award_sample.py`, seeds 20261128 (S1), 20261129 (S2), 20261130 (S3); commit `67974352892b`, `--extend` at `b917c9a`, committed `40236ae`; inputs awards.jsonl ec1a909cc828aad9, awards_recent.jsonl a305f9ac4b954fda | 0 | RAW |
| Engine on the recomputable awards: 11/80; engine = insurer 5/11, = Ombudsman 5/11 | `results/a2_awards_engine_check.json`; `reports/A2_awards_engine_check.md` | `scripts/a2_awards_engine_check.py`, seed 20261128, commit `8ef35161bb65` (dirty only from untracked files); inputs as above plus sample cbc0ca0765c48c3f, reading b948566b18544fe0, FHO spec 4fb61cd017c6b668 | 0 | RAW |
| Award reading (384 quotes, 0 not found in the award text) | `data/manual/a2_awards/extraction.json` | read by agent RAW, 28 Nov | 0 | RAW |
| Gate: interval position on the 176 study claims, demo intervals, controls distinct | `results/gate_interval_position.json` (and `_v1icu.json`) | `scripts/gate_interval_position.py`, commit `510f78bf4202`, seed 11; inputs gate.py 930d96c923e40eaf, claims.py ad1aae4b072317e3, gate_study 15236b9e7af44128, gate_soundness a6c3318c87cf4766, scenarios 06e15ab7783fc227 | 0 | RB |
| Gate: 20 structural error types on the 300 test claims (pre-fix, P2-fixed, P2b-fixed v1; v2) | `results/gate_error_types.json` (kept), `results/gate_error_types_v1fix.json`, `results/gate_error_types_v1icu.json`, `results/gate_error_types_v2.json` | `scripts/gate_error_types.py`, seed 20261128; commits `94abde38a4e2` (pre-fix), `356fed54f857` (v1fix, v2), v1icu after `742a22d`; design `ac95fd5` before the script | 0 | RB |
| Gate v1 v. v2 on 7,220 controls, the B4 drafts and the October corpus | `results/gate_v2_comparison.json`, `results/gate_v2_comparison_v1icu.json` | `scripts/gate_v2_comparison.py`, commit `b663574845bc`, seed 11 (fresh pool 20261129); design amendment `2c959d6` | 0 | RB |
| D1-D5: examiner's top-up case, assessment-order clauses, B3/B7 order sensitivity, wording carve-outs, demo claim under each billing answer, Fig 7.2 variants, annexure counts, consumables covers | `results/review_rd.json` | `scripts/review_rd_evidence.py` at `f8cd9b0`, clean tree, 2026-11-28T02:07Z; no seed; inputs spec_product_lines 57b585e8, health_clauses a313b604, scenarios 06e15ab7; committed `572fbe0` | 0 | RD |
| Top-up products typed from their own text (8 rows, page and quote each) | `data/reference/cover_types.csv` | checked by `tests/test_cover_types_reference.py` | 0 | RD |
| Engine cost and latency, PAL effect (first run, superseded by RP's re-run above) | `results/cost_latency_per_claim.json` at `eb3902f` | `scripts/cost_latency_per_claim.py --repeats 30`, git `eefd3db340a4` | 0 | RC |
| A4 failure kinds by split (untuned and corrected runs) | `results/review_f4_failure_kinds.json` | git `e6e86f6` dirty (new files), branch `lead/rf`; inputs a4_claims_eval_v0_untuned a10a633abc13e7da, a4_claims_eval 152a590fb2a10b02; committed `a93f1c7` | 0 | RF |
| What the shipped BM25 index holds (1,356 awards, 9 citation fields, term counts; 1,034 with an honorific token) | `results/review_i3_bm25_index_tokens.json` | git `e6e86f6` dirty; input `models/bm25/index.pkl` 78b30d794b4abdc9; committed `a93f1c7` | 0 | RF |
| CIO Annual Report 2024-25 complaint counts (all lines 53,102; health 32,655) | read from page images of `data/raw/cio_awards/annualreports__AnnualReport2024-2025.pdf` (d88e53dbca0e2a3d), pp. 34 and 40 | read by an agent, not a person; no file written | 0 | RF |
| Bima Bharosa description | `Master_Circular_on_Protection_of_Policyholders_Interests_2024.pdf` (2356489207c4959e) pp. 110 and 135 | local file; irdai.gov.in not fetched | 0 | RF |
| Web requests (robots.txt first, 2 s gap): insurancesamadhan.com robots.txt and home page (200), cioins.co.in robots.txt (404) | log in the scratchpad `rf_fetch/fetch_log.txt` | 2026-11-28T01:40:40Z to 01:40:53Z | 0 | RF |
| cioins.co.in robots.txt, one GET (404, empty body: no robots.txt exists); Hub card, datasheet copy and manifest corrected and read back logged out (README.md and DATASHEET.md equal the local package build, MANIFEST.json lists them, 5 data files unchanged since `fb15e68`) | `results/review_ahf_hf_card.json` (`scripts/review_ahf_hf_card_record.py`); Hub revisions `fb15e68`, `484d3b4` | 2026-11-28T15:24:31Z (robots); Hub read-back 28 Nov | 0 | AHF |
| A3 market flags restated on the 110 (16/110 v. 18/123) | `results/a3_market_flags_110.json` | `scripts/a3_market_on_110.py`, commit `4f6f4eeb68d6`, clean; inputs spec_product_lines 57b585e85b804b4b, term_flags 47e4c1d68c4e05d6 | 0 | S1 |
| B7 letters v2 re-priced with the medical match (7 of 200 change) | `data/benchmarks/b7/letters_v2_medical.json` (f0a1dd98...8228202) | `scripts/reprice_b7_letters.py`, seed 20261116 | 0 | S1 |
| B7 wrongful-deduction F1 on the re-priced letters | `results/b7_letters_v2_medical.json` | same script, commit `7daddbe61726`, clean, bootstrap seed 20261127; inputs cases be2ee13d902e2fbf, letters_v2 a56ea8290a64372f, letters_v2_medical f0a1dd987011a871, b7_rescore_medical 65d4e9b4767e364a, runs/b7 SHA256SUMS 17b974167b5519cd | 0 | S1 |
| C3 re-import with 00003 confirmed: 40/40 on v2_wait and v2_both, 39/40 on v1 | `results/b3_handcalc.json`, `reports/B3_handcalc.md` | `scripts/import_handcalc.py ... --adjudication tools/term_review/adjudication_notes.json`, commit `cca567d962e0`, clean; adjudication input 89d685c49031c97f | 0 | S1 |
| Laptop zip, clean unpack (432 files, 8,116,424 bytes, sha256 64ae81e1...c8997a6) | `dist/bima-laptop.zip` (not committed) | `scripts/make_bundle.py` at `09e4c8d` | 0 | S1 |

## 4. Viva answer sheet

The six priority questions first, then the four next most likely. Each answer is 2 to 5 sentences with its evidence.

**1. What independent standard was the engine checked against?** None outside the project adjudicated it: the reference answers are the engine's output, so its 100% holds by construction and the LLM scores measure agreement with our rule set (Section 3, implementation agreement). Three checks do not come from the engine code. Both authors worked 40 claims by hand from the stated rules and adjudicated; the engine agreed with them on 40 of 40 with the medical match (also with sub-limits matched medically) and 39 of 40 with the keyword match, where the one difference (claim 00093) changed how the engine matches disease lists (`results/b3_handcalc.json`). Every rule cites IRDAI text (18/18 exclusion codes, 145/146 annexure items plus the ambulance rule), and on 80 real Ombudsman awards the engine agreed with the insurer on 5 of the 11 that can be recomputed and with the Ombudsman on 5 (`results/a2_awards_engine_check.json`). So we describe the engine as checked against its stated rules, not against an independent assessor. (RA, RAW, S1)

**2. Why weren't the health awards used to test the engine?** After the review we did, under a design committed before any award was read (`reports/review/A2_design.md`). Of 80 sampled health awards only 11 state enough to recompute the disputed deduction (1 of 30 drawn from all 3,254, 10 of 50 drawn from awards that mention a deduction); the rest give amounts without the rule or bill heads (19), turn on fact or medical judgement (17), or rest on rules the engine does not encode, mainly reasonable and customary charges (13). No award states a UIN, and 67 of 80 concern 2005 to 2014 public-sector Mediclaim versions not in the library. On the 11, the engine matched the insurer in 5 and the Ombudsman in 5, and each gap has a named cause: missing inputs, Ombudsman discretion (ex gratia, a tariff ceiling), rules the engine lacks, and three non-payable matcher misses. (RAW)

**3. Isn't the gate's lower bound just the engine's answer?** On the 176 claims of Section 7.4, yes: the lower end was within Rs 0.39 to 0.66 of the engine's payout on all of them, because their single policy template fixes every deduction the gate treats as uncertain (`results/gate_interval_position.json`). That is why every −1% underpayment was flagged and 71 of 72 room-cap claims let a +1% overpayment through; the paper now states this and frames it as intended, since underpayment is the policyholder's risk. It is not true in general: on the 300 varied test policies the payout sits a median 38% of the bill above the lower end, a −1% underpayment is flagged on 39 of 246 claims, and missed sub-limits (0/54) and missed proportionate deductions (0/60) are not caught (`results/gate_error_types_v1icu.json`). A tighter variant that does catch them collapses to the engine's payout, so we report it only as a recomputation check (Option A). (RB)

**4. Where does the stage order come from, and does it break on super top-ups?** It is a modelling choice: none of the 13 IRDAI documents we hold prescribes an order of settlement steps, and the report now says so instead of attributing it to third-party administrators. The policy wordings disagree with one step: all 30 readable "progressive order" clauses (Care and Niva Bupa) take the deductible, and 28 the co-payment, before the claim is deducted from the sum insured (`results/review_rd.json`, `d1_assessment_orders`). It did break on super top-ups: the examiner's case (sum insured Rs 10 lakh, deductible Rs 5 lakh, bill Rs 12 lakh) gave Rs 500,000 where the product pays Rs 700,000. The engine now applies the deductible and co-payment first for products typed as top-ups (`PolicySpec.cover_type`; the 8 top-up specifications are typed from their own text), with an aggregate deductible for super top-ups, and warns with the alternative figure for other policies. No benchmark key moved; had every benchmark policy used the wording order, 18 of 300 test answers would be higher. (RD)

**5. What does this cost per claim?** The engine makes no API call; it takes 0.08 ms per claim on a desktop CPU, or 0.25 ms including parsing the policy specification and running the gate (median of 10 passes over the 300 test claims, `results/cost_latency_per_claim.json`). The language-model configurations cost US$0.0003 to US$0.0395 per claim at batch prices, Rs 0.03 to Rs 3.72 at Rs 94.04 per US$; standard interactive pricing doubles this. The most accurate configuration, Fable 5.2 direct, costs Rs 1.28 per claim and still makes one catastrophic error in 300; PAL costs 1.5 to 6.1 times direct and helps only Haiku 4.5 (+62 points) and Opus 5.5 (+2.3, not significant after correction). LLM latency was not recorded, because the runs went through the asynchronous batch interface, and the timed sub-run is waiting for API credit. (RC, RP)

**6. Are 7.2 and 7.5 measuring the same thing?** No. 7.2 asks whether a model can compute the payout; 7.5 asks whether a checker detects a payout that is incorrect. They also use different models and claims: 7.2 uses the November models with four methods on the 300 B3 test claims, while 7.5 uses chain-of-thought drafts from the September study by Haiku 4.5 and Gemini 2.5 Flash-Lite on 100 claims from the earlier generator, 47% and 52% correct (`runs/b4_scaled/results.json`, `providers`). Those were the two models of the September studies, not chosen for their error rate, and their errors give 53 and 48 incorrect drafts on which to measure detection. So 7.5 now leads with detection (71.7% and 87.5%) and false alarms (0 of 99), and the 38- and 42-point gains are reported only as an upper bound. (RC)

**7. Who did the manual verification, and did that person write engine code?** Both authors, independently, then adjudicated together: their submitted figures agreed on 40 of 40, and 4 of the 5 judgement notes were confirmed. Daksh wrote the engine (every commit to `src/bima/engine` is from his account); the record attributes no engine code to Amey. Because the sheet states the engine's rule order, the check verifies the implementation of those rules, not that the rules are right. Amey entered his answers from Daksh's claude.ai account (owner's statement, lead prompt L2), so a short statement from Amey would let us call the check independent without qualification (Blocked 1). For the clause labels (C4) the two disagreed on 30 of 300 clauses (kappa 0.488 to 0.893), which shows the label sets are not copies. (RA)

**8. Is Fable 5.2 the best configuration, and what does it do without PAL?** No test supports "best". With the medical match Fable 5.2 scores 99.7% direct, 99.3% with chain-of-thought and 99.3% with PAL; its three methods differ by at most 2 claims (adjusted p = 1.0), and McNemar with Benjamini–Hochberg over 55 pairs does not separate it from Opus 5.5 with PAL (p = 0.13) or chain-of-thought (p = 0.08); with direct answers it is ahead of Opus 5.5 (p < 0.001) (`results/b3_review_grid.json`). PAL costs 2.9 times direct for Fable 5.2 ($0.0395 against $0.0136). Structured JSON was not run: the API refused the batch for lack of credit (Blocked 2). (RA, RP)

**9. How does the gate do on realistic errors, and are the 4,000 controls independent?** The 4,000 are distinct claims (20 seeds × 200 from the first generator), so the 0.096% bound is right for claims, but they all use one policy template and five stage patterns, so it says nothing about other policies. On 20 structural error types applied to the 300 varied test claims under a committed plan, the gate catches errors that cross a hard rule (paid repudiations 25/25, wrongful repudiations 246/246, sum-insured exhaustion 14/14) and misses errors inside the policy's uncertain band (every missed sub-limit and missed proportionate deduction, most stage-order errors). After two fixes made in this review (deductible-zero payouts, ICU excess), v1 raises no false alarm on 7,220 correct payouts. This is why the engine computes the payout and the gate only checks consistency. (RB)

**10. What is agentic, and what evidence is there for Indian users?** One component decides its own next step: the orchestrator model chooses which tool to call, records profile values and asks follow-up questions (at most 5 tool rounds). It did not meet its pre-specified criteria in three tests, so the shipped default is the template path. Evidence for Indian users is synthetic Hindi and Hinglish dialogues and questions and 30 real voice clips (28 of 30 answered as typed, 14 of 15 in Hindi); there is no user study, which is why we propose removing "Agentic" and "for Bharat" from the title (Blocked 4). (RF)

Further prepared answers, by finding: F1 to F9 and I2, I3 in `RF.md`; pass^3, "pre-registered", silent failures and the component names in `RJ.md`; the holdout set in `RA.md`; the differential-billing and Figure 7.2 questions in `RD.md`; the laptop build and B7 letters in `S1.md`. If asked about GBM for settlement: settlement is rule arithmetic, not a learned mapping, so a gradient-boosted model is not a sensible baseline and was not run (addendum §1c). **Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 0.3% (direct) and 1.9% PAL on a partial 268 claims (results/b3_local_slm.json; reports/review/RSLM.md)** will answer "could a model that runs offline on a laptop do this?"; **[RENC result]** will answer whether legal encoders help the clause flags.

## 5. Terminology table

RJ's full table (86 rows, unchanged order) with the other agents' rows merged in: where another agent changed the
same term, its file is added in the last column and, if its NEW differed, the row gives the merged choice. Rows
after RJ's are terms only other agents changed. One row is the assembler's (one pair of terms for the two key sets).

| # | Old | New | Reason | Changed by |
|---|---|---|---|---|
| 1 | hand checks; hand check | manual verification | Informal; "manual verification" is the usual term in evaluation sections. | RJ, RA, RF |
| 2 | worked by hand without a model | manually computed reference values, without model assistance | States what was produced (reference values) and how. | RJ, RA |
| 3 | single reader | (no longer true) both authors, independently, then adjudicated | Record N-C3-1b to 1d. If the case ever comes up: "single annotator; inter-annotator agreement could not be computed". | RJ, RA |
| 4 | inter-rater agreement | inter-annotator agreement | Standard in NLP annotation (Cohen's kappa, Artstein and Poesio 2008). | RJ |
| 5 | answer keys; flagged keys | reference answers; audited claims | "Answer key" is exam language; "reference answer" is used in QA/MT evaluation. | RJ, RA |
| 6 | generator wording defects | errors in the generated claim descriptions | Says what was wrong and where. | RJ, RA |
| 7 | silent bugs; "silent" bugs; known silent bug | silent failures (defects that produced plausible incorrect outputs without raising errors) | "Bug" is slang; "silent failure" and "silent data corruption" are used in software reliability. | RJ, RF |
| 8 | capability gate fired | the pre-specified stopping criterion was met | "Gate fired" is internal slang; stopping rules are standard in trial design. | RJ, RC |
| 9 | pre-registered | pre-specified analysis plan, committed before data collection | "Pre-registered" implies a public registry (OSF, AsPredicted); a repo commit is not one. | RJ, RC |
| 10 | design file | analysis plan | Standard term (statistical analysis plan). | RJ |
| 11 | paid model call; calls | API call; API calls | Neutral; cost is reported separately. | RJ |
| 12 | provenance stamp | run metadata (code version, seed, input hashes) | Coined; "run metadata" is used in ML experiment tracking (MLflow, W&B). | RJ |
| 13 | Provenance of Results (heading) | Run Metadata and Reproducibility | Same; "provenance" alone is fine (W3C PROV) but the heading should say what is recorded. | RJ |
| 14 | model ladder; ladder; Model-ladder results | comparison across model sizes (and generations) | Coined. | RJ, RP |
| 15 | pass3 / pass^3 (undefined) | pass^3: the fraction of claims answered correctly in all three independent runs | Standard as pass^k (Yao et al. 2024, τ-bench); define on first use (Section 6). | RJ, RA, RP |
| 16 | exact match … where exact means within Rs 1; exact-match agreement / accuracy; payable exact | agreement within Rs 1 | "Exact" with a tolerance is a contradiction. | RJ, RA, RC, RP |
| 17 | dev-set fixes | corrections made using the development set | Informal. | RJ, RF |
| 18 | dev | development | Spell out in prose and tables. | RJ |
| 19 | effective sample near 111 | effective sample size about 111 (n divided by the design effect) | Kish's effective sample size; design effect 1 + (m − 1)ρ, ANOVA ICC (Kish 1965). | RJ |
| 20 | probing URLs; recovered by probing URLs | award books published on the Council for Insurance Ombudsmen website; books not linked from the archive were located by requesting file names that follow the site's naming pattern | Neutral and accurate; "probing" sounds like intrusion. | RJ, RF |
| 21 | PolicySpec (in prose) | policy specification (PolicySpec in code only) | Coined class name; defined once in 5.1. Related field term: "rules as code" or executable specification (e.g. Catala, Merigoux et al. 2021). | RJ |
| 22 | policy-bound gate; bounds-based gate; verification gate; Verification-Gate | consistency gate (defined once as "policy-bound consistency gate") | Four names for one component. Related standard ideas: runtime verification and range or interval checks. | RJ |
| 23 | Fact Lock / fact lock (undefined at first use) | fact lock, defined in 5.5 as a check that limits numbers in generated text to a fact record | Coined; define once. Related to grounding or attribution checks in NLG evaluation. | RJ |
| 24 | common-mode error | defined on first use: an error in the policy specification that affects engine and gate in the same way | Reliability-engineering term (common-mode or common-cause failure, IEC 61508). Kept with a definition. | RJ |
| 25 | synthetic oracle | engine-computed reference answers | "Test oracle" is standard in software testing (Barr et al. 2015), but readers outside testing misread "oracle". | RJ |
| 26 | demo claim | worked example claim | Informal. | RJ |
| 27 | visible penalty | room-rent excess | Uses the engine's own stage name. | RJ |
| 28 | fresh 300-claim holdout | separate held-out set of 300 claims | "Held-out set" is standard ML usage; "fresh" is informal. | RJ |
| 29 | planted-mutant test | test with a deliberately seeded fault (mutant) | Mutation testing (DeMillo et al. 1978; Jia and Harman 2011) uses "mutant" and "seeded fault". | RJ |
| 30 | harness … confirms that a test crashes | script … confirms that the tests fail | A test fails, it does not crash; this is also what the script checks. | RJ |
| 31 | FA | False alarm | Undefined abbreviation in a table header. | RJ |
| 32 | detect-and-replace pipeline / flag-and-replace pipeline | flag-and-replace pipeline | Two names for one thing; keep the table's. | RJ |
| 33 | model-judged | judged by a language model | Clearer. | RJ |
| 34 | silver set; silver labels | silver-standard set; silver-standard labels | Standard term (silver-standard corpora, e.g. CALBC, Rebholz-Schuhmann et al. 2010). | RJ |
| 35 | Headline figures | Results | Journalistic. | RJ |
| 36 | First number / What it actually was | Reported value / Reason for withdrawal | Informal table headers. | RJ |
| 37 | fixed JSON output | structured JSON output | Matches the method name used in Fig 7.3 and the B3 records. | RJ |
| 38 | rule inventory | encoded rules | Plainer. | RJ |
| 39 | slip through | are missed by the gate | Informal. | RJ, RB |
| 40 | the weakest link | the least reliable stage of the pipeline | Cliché. | RJ |
| 41 | broke that expectation; We first expected | (H7 owner) a neutral statement of the result | Development-diary framing. | RJ |
| 42 | the method decides almost everything | large differences between prompting methods | Overstated and unmeasured; no variance decomposition was done. | RJ, RC |
| 43 | Can an LLM Compute the Settlement? | LLM Agreement on Settlement Computation | Blog-style question heading. | RJ |
| 44 | Evaluation Contamination and Regulation | Regulatory Sources and Research Gap (RF proposed "Regulation"; RJ's heading kept because the section also states the research gap) | The contamination text moves to the appendix (H5). | RJ, RF |
| 45 | Withdrawn Findings and Silent Bugs | Withdrawn Findings and Silent Failures | As above. | RJ |
| 46 | Anthropic drafts / Google drafts | Haiku 4.5 drafts / Gemini 2.5 Flash-Lite drafts | Name the model, not the provider (E9). | RJ, RC |
| 47 | Claude Haiku; a Haiku judge | Haiku 4.5; a Haiku 4.5 judge | Two Haiku versions appear in the report (E9). | RJ, RA |
| 48 | Gemini; a Gemini judge; Flash-Lite | Gemini 2.5 Flash-Lite | Full name as the result files give it. | RJ, RA |
| 49 | one provider's model; older models | Haiku 4.5; Haiku 4.5 and Gemini 2.5 Flash-Lite | Name them (H8). | RJ, RC |
| 50 | three models (appeal letters) | Haiku 5.5, Sonnet 5.5 and Opus 5.5 | Name them. | RJ |
| 51 | the best configuration; the strongest LLM setup | the most accurate configurations, named, with their intervals; "paired tests do not separate them" (RC: "the three highest-scoring", RJ: "Fable 5.2 with PAL", RP's wording kept; there are now four top configurations) | "Best" is not supported by a test (G2: v1 Fable PAL v. Opus PAL p_BH 0.651). | RJ, RA, RC, RP |
| 52 | Rs. | Rs | House style (one form everywhere, no full stop). | RJ |
| 53 | 2,61,000 / 1,48,275 / 2,12,850 (Indian grouping) | 261,000 / 148,275 / 212,850 | One digit grouping in text and figures (the figures were already international). | RJ |
| 54 | 3.26 crore | 32.6 million | Same; lakh and crore are not used in the international format. | RJ |
| 55 | 0.98 to 0.997; +0.277 [0.22, 0.33] | 98.0% to 99.7%; +27.7 points [22, 33] | Same scale as Table 7.1 in the same section. | RJ |
| 56 | model annotators; one person | language-model annotators; one human annotator | Standard annotation terms. | RJ |
| 57 | vague cases | ambiguous cases | "Vague" is also one of the clause-flag labels; avoid the clash. | RJ |
| 58 | porting advisor that only advises | advisory tool for porting a policy to another insurer | Circular phrasing. | RJ |
| 59 | used soundly; is right | used correctly; is correct | "Soundly" has a technical meaning in verification (soundness); avoid it here. | RJ |
| 60 | traceable architecture | architecture that … links every amount to its source clause | Says what traceable means. | RJ |
| 61 | LLM-assisted health-insurance claim settlement | framework that supports policyholders with health-insurance claims, with language models for reading and explanation | The old phrase suggests the LLM settles the claim (C1). | RJ |
| 62 | The tools find; the model explains. | Deterministic tools retrieve policy facts and compute every amount; the language model only explains their output. | Aphorism → design rule. | RJ |
| 63 | Every number … is verified against a tool-generated fact record | Every number … is checked for presence in a fact record produced by the tools | H14: the lock checks presence, not use. | RJ, RF |
| 64 | only a small step away from that circularity | the manual verification used the same written rules, so it checks arithmetic and implementation, not the rules | H15: plain statement. | RJ, RF |
| 65 | this describes our search, not proof that none exists | (cut) | H5; "to our knowledge" already says it. | RJ |
| 66 | Our conclusion is deliberately modest. | (cut) | Self-conscious framing. | RJ |
| 67 | This is the central trade-off: | (cut; the trade-off stated directly) | Self-conscious framing. | RJ, RB |
| 68 | the real difficulty is therefore not only … but … | A policyholder therefore needs … | Set-up and "not only X but Y" pattern. | RJ |
| 69 | Instead of asking whether … this project asks a narrower question: …? | This project studies whether … | Set-up then twist; question form. | RJ |
| 70 | decision support for policyholders, not as an autonomous claim adjudicator | decision support for policyholders; the claim decision remains with the insurer | "X, not Y" pattern. | RJ |
| 71 | notes on synthetic controls, not deployment guarantees | These bounds apply to synthetic controls only. | "X, not Y" pattern. | RJ, RB |
| 72 | describe a detect-and-replace pipeline, not the gate's standalone precision | are for a flag-and-replace pipeline that substitutes the engine's answer | "X, not Y" pattern. | RJ |
| 73 | LLM judges either missed every error or rejected correct answers; LLM judges failed as checkers | per-judge rates (Haiku 4.5 passed almost all wrong drafts; Gemini 2.5 Flash-Lite flagged 58% to 60% of correct drafts) | Sweeping summary; chain-of-verification missed only 13%. | RJ |
| 74 | a Haiku judge flagged nothing | flagged 0 of 100 own-family and 1 of 100 other drafts | Not exactly true (B4-3). | RJ |
| 75 | Regards, (Acknowledgement) | (removed) | Letter format. | RJ |
| 76 | my ideas in my own words (Declaration) | our ideas in our own words | Two authors (I5). | RJ |
| 77 | patience, understanding and steady support, which sustained us through every stage; shape Bima Sahayak from an initial idea into a carefully evaluated research prototype | support throughout the project; develop and evaluate Bima Sahayak | Generic phrasing. | RJ |
| 78 | for Bharat (title) | (I1 owner) | Marketing tone. | RJ |
| 79 | Kept: metamorphic relation | (kept) | Standard (Chen et al. 1998; Segura et al. 2016 survey). | RJ |
| 80 | Kept: mutation testing | (kept) | Standard (DeMillo et al. 1978). | RJ |
| 81 | Kept: LLM judge / LLM-as-a-judge | (kept) | Standard (Zheng et al. 2023, cited as [9]). | RJ |
| 82 | Kept: PAL; chain-of-thought; self-consistency; chain-of-verification | (kept; cite [5], [6], add [25], [26]) | Standard method names; the last two were uncited. | RJ |
| 83 | Kept: Wilson interval; McNemar; Benjamini–Hochberg | (kept) | Standard statistics. | RJ |
| 84 | Kept: exchangeability test | (kept) | Used by Oren et al. 2024 ([21]) for black-box contamination. | RJ |
| 85 | Kept: implementation agreement / policy fidelity / adjudication agreement | (kept; defined in Section 3) | Defined terms. They map onto verification ("built right"), validation ("right thing built") and external validity (IEEE 1012). | RJ |
| 86 | Kept: proportionate deduction; room-rent limit; sub-limit; co-payment | (kept) | IRDAI regulatory terms (Master Circular 2024). | RJ |
| 87 | frozen keys v1 / v2_wait; keyword reading / disease-group reading; v1 / v2 keys | keyword match / medical match (of the specified-disease list) | one pair of terms for the two key sets everywhere in the paper (RA's; RP and RC used other pairs) | RA; assembler |
| 88 | (none) | "recompute the disputed deduction" | used for the award check instead of "reconstruct"; no existing term changed | RAW |
| 89 | "The first, one-sided gate caught none" / "The first version checked only the upper bound…" | cut | H6, development diary | RB |
| 90 | "the sum of all deductions it could apply, each at its maximum" | Eq. 3a/3b, stage-ordered | B2, did not match the code | RB |
| 91 | "correct-claim controls" / "correct-claim checks" | "correct payouts of … further claims from the same generator and template" | B3, says what they are | RB |
| 92 | "collapses to a single payout within a few paise" | "no wider than the Rs 1 rounding allowance" | plain statement | RB |
| 93 | the order a third-party administrator uses | a fixed order (a modelling choice) | No source found | RD |
| 94 | IRDAI's list of 145 items an insurer may not pay | IRDAI's Annexure I (146 items: optional List I, subsumed Lists II-IV) | Count and characterisation | RD |
| 95 | 145 non-payable items | 145 of 146 IRDAI annexure items | Count | RD |
| 96 | Precedent retrieval combines BM25 with BGE-M3 | precedent retrieval in the demo uses BM25 | factual correction (F1) | RF |
| 97 | clause-clarity scores | a rule-based clarity score; clause flags shown as "possible" | two different components (F2) | RF |
| 98 | six operational labels (clear, vague, optional, ...) | ambiguous, discretionary, undefined term, conflicting, hidden limitation | the labels the code uses (`src/bima/models/term_prelabel.py` `FLAGS`) | RF |
| 99 | Claude Haiku 4.5 (in RA, RC and RF text) | Haiku 4.5 | the house name list in the brief; one name per model | assembler |

## 6. Blocked items

**Left for the lead (final assembler, 28 Nov, stopped at the lead's deadline).** Done on `lead/final`: figures
redrawn on the owner's split (`scripts/make_report_figures.py` default `--keys v2_wait --beside v3 --stage-keys v3`;
Figure 7.4 v2_wait bars with v3 markers, Figure 5.2 wording order, Figure 7.5 unchanged because
`results/gate_interval_position_v3.json` gives the same counts as `_v1icu.json`; tests added); records rows of
OWNER_AV3, OWNER_AREG, OWNER_AMISC, RENC, AFIG and AHF's leftovers applied to HEADLINE (section "Owner answers of 28
Nov 2026 applied", with a per-row table of which reading is main), PAPER_FACTS §20e, LIMITATIONS (Track A 19 to 21,
Track B 36, updates), PROGRESS, TASKS, FEATURES, REPORT_FOR_REVIEW (L3). **Not done in this file:** (1) §1 log
statuses and evidence for the affected IDs (A1, A2, A3, C3, C4, D1, D2, D3, E2, I1, I4, I5, J-cite, J-cur/J-num,
O1a, O1c-2, X1, X7 and the 28 Nov rows); (2) §2: superseding P01, P03, P33, P34, P49, P57 to P63, P67, P70, P71, P73,
P84, P88, P91, P92, P94, P99 to P101 and adding AV3-1..17 (adapted to the split: 7.2 and C3 lead with v2_wait, v3 and
the 282 beside; engine, gate, 7.5 on v3), AREG's three edits and [29], AMISC's P58/P63/P84/P62/P102, RENC's text
(fill "[RENC result]" in P40 and P95 from `reports/review/RENC.md`), converting every NEW line to Indian grouping
and dropping RJ's J-num conversions, deleting reference [1] with every later citation number falling by one
(final numbers in PAPER_FACTS §20e), and the Figure 7.4 caption ("bars: medical match with the cap first, the rules
the models were given; markers: wording order"); then re-check every OLD string against `report_pages_7-23.txt`;
(3) §3 evidence rows for the new result files (OWNER_AV3 "New evidence", AREG, AMISC, RENC tables; paid spend
stays $10.38); (4) §4 viva Q1 (independence wording, AMISC), Q4 (wording order and super top-ups, AV3), Q3, Q5
(latency not measured, pilot medians, AMISC) and RENC; (5) §5 terminology rows (AV3, AREG, AMISC; Indian format
chosen by the owner, superseding rows 53 and 54); (6) the statuses below (RESOLVED / CLOSED BY OWNER / OPEN):
resolved 4, 5, 6, 7 (Hub part), 8 (text; v1.1), 9, 10 (circular), 11, 13, 14; closed by owner 2, 12 and the non-author
reader in 1; open: Amey's statement, pages 1 to 6 / LaTeX, v1.1, N3, Insurance Products Regulations 2024 and Health
MC annexure (not supplied), clause-7 default (AREG recommends no), B7 letters re-priced in the wording order,
"Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 0.3% (direct) and 1.9% PAL on a partial 268 claims (results/b3_local_slm.json; reports/review/RSLM.md)", "3,653 tests pass (3,647 in the full sharded run at 93cd8a3 plus the 6 RSLM tests run on the merge), 2 skipped; ruff clean; 31 of 31 bug reverts caught", the harness now has 31 entries (AV3 added bug 31), so P65/P78/P80/P96's "thirty" needs
the lead's full `verify_silent_bugs.py` run.


What is needed from the owner (or Amey), de-duplicated across the eleven files and ordered by how much each
strengthens the viva. Time estimates are the agents'.

1. **Amey's statement that his C3 and C4 answers were his** (A1, A3; RA, RAW). His C3 and C4 answers were entered from Daksh's claude.ai account (L2). A short signed statement from Amey, or his confirmation from his own account, lets the paper call the two checks independent without qualification. Stronger still: a non-author works 10 to 20 C3 sheets, which also helps A1. In the same sitting, **Amey checks the one rule** (2 minutes; S1): the sheet's disease keywords mean the disease, not the literal word; it decides both 00093 and 00003.
2. **API credit for the Anthropic account** (C3, C4, O1a; RP, RC; about 5 minutes). With credit: the Fable 5.2 structured JSON arm (`python scripts/run_b3_review.py --method llm_structured --measured-from review_fable52_llm_cot`, estimate $8.92; $10.38 + $8.92 = $19.30 under the $20 stop), then `python scripts/b3_review_grid.py` and `python scripts/cost_latency_per_claim.py`; and the timed standard-API sub-run for LLM seconds per claim (30 claims × 5 configurations, estimate $2.25; runner not written yet; needs the margin up to the $25 cap or a smaller sample: owner decides).
3. **Pages 1 to 6 of the report** (I5, J-decl, J-ack; RF, RJ). Supervisor certificate page (numbering starts at 3), signatures and dates, lists of figures and tables, "my" → "our" in the declaration, "Regards" and the two generic phrases in the Acknowledgement (P97, P98). Author contribution split: confirm the draft (P100), add who wrote which sections and Amey's other work. Whether the report needs an AI-assistance statement under the university's rules is the owner's decision (`AGENT_LEAD_PROMPT.md` records that the code and experiments were built with Claude Code agents).
4. **Title** (I1; RF, RJ). Proposed: "Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims". Owner decides whether to drop "Agentic" and "for Bharat".
5. **Figure sources** (X1, H8, G2, J; RB, RJ). The end-semester figures are not generated by any script in the repository. Figure 7.5 must be redrawn with eight bars (P68; data `results/gate_interval_position.json`); Figures 1.1, 4.1, 5.2, 5.3, 6.1, 7.1 to 7.4 and 7.6 need the label changes in P03, P22, P31, P36, P44, P50, P51, P55, P60, P74; y-axes of 7.5 and 7.6 capped at 100%.
6. **Figure 1.1 sources** (I4; RF). The page or table for 53,184, 71%, 3.26 crore and 8%. The CIO report in the repository gives 53,102 (all lines, p. 34) and 32,655 (health, p. 40); the IRDAI Annual Report 2024-25 is not in the repository. The figure must say "all lines" or use the health figure.
7. **CIO probe and datasheet wording** (H2, I3; RF, AHF). **Resolved 28 Nov:** the owner's wording replaced "robots.txt checked first, rate-limited" in `docs/AWARD_CORPUS_DATASHEET.md`, `docs/PERMISSIONS.md` §3 and on the Hub (README.md at `fb15e68`; DATASHEET.md and MANIFEST.json at `484d3b4`, pushed with the owner's approval; data files unchanged, checked logged out, `results/review_ahf_hf_card.json`); cioins.co.in robots.txt returned 404 on 28 Nov 2026 (no file exists); Ethics P86 and availability P99 cite revision 484d3b4. **Still open (owner's separate decision, N3):** whether a later version removes names, phone numbers (2,386 records by pattern), addresses and emails; the paper and datasheet state that they are kept and why.
8. **Repository availability** (I5; RF). The repository is private: make it public at a tagged commit, or keep "available to the examiners on request" (P99), and give the final tag to cite.
9. **Three references to verify** (J-cite; RJ). [26] τ-bench, [27] self-consistency, [28] chain-of-verification were written from memory; check authors, venue and year, or define pass^3 without the citation and drop [27] and [28].
10. **The June 2020 circular itself** (D2, D3; RD; about 5 minutes). IRDAI/HLT/REG/CIR/151/06/2020 ("Norms on Proportionate Deductions", 11 June 2020), downloaded by hand from the link in `src/bima/claims/writer.py` (`SOURCES["proportionate_deduction"]["url"]`) and saved as `data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf`, with a line in `SOURCES.txt`. Then the differential-billing and associated-medical-expenses quotes can cite IRDAI's clause. Also (about 10 minutes): the IRDAI (Insurance Products) Regulations 2024 and the English annexure volume of the Health MC 2024, to test "carried into the 2024 Master Circular" (the Products Regulations also unblock A7's minimum-cover check).
11. **Decision: the wording order as the default for all policies** (D1; RD). Deductible and co-payment before the cap for every policy would need versioned keys `keys_v3` (B3 test 18/300, dev 5/60, hard 20/100, B7 5/200 move).
12. **A second reader for the 80-award classification** (A2; RAW; about 1 hour for Amey with `data/manual/a2_awards/extraction.json`), to give a kappa on the classes. Optional: older public-sector Mediclaim wordings (New India 2007, United India Individual Health/Gold, National Parivar, Oriental Happy Family Floater 2015) if the owner can supply PDFs.
13. **The 4 Care Health documents classified "unclear"** (E2; RA). Extra Care CIS, Instant Care CIS and wording, and Special Care CIS may be health indemnity products the content classifier missed; a person should check them before the paper says the 72 are all outside health indemnity (P23 avoids saying so).
14. **Decision: the non-payable matcher vocabulary** (A2; RAW). "MRD charges", "N-95 mask", "Respirometer" and "Food charges" are not matched; a fix touches the B7 bill generator's table and must be versioned.

For the lead (not the owner): one full `python scripts/verify_silent_bugs.py` on main for the 30/30 claim (E3, X7, P65, P96); the full suite for "3,653 tests pass (3,647 in the full sharded run at 93cd8a3 plus the 6 RSLM tests run on the merge), 2 skipped; ruff clean; 31 of 31 bug reverts caught"; `runs/b7/SHA256SUMS` and `runs/b3_review/` copied to main before the B7 and B3 scripts run there (S1, RP); whether the A3 screen's market switches to the 110 (S1). For RSLM and RENC: their results fill the placeholders in P40, P95, O1c-1, O1c-2 and the viva note above.

## Records applied (28 Nov, `lead/assemble`)

The agents' record rows were applied as written, with these id changes: RC and RP both proposed N-B3-14 to N-B3-17;
RP keeps them (Fable 5.2 CoT, McNemar 55 pairs, Fable 5.2 PAL v. direct, PAL v. direct with BH) and RC's rows are
N-B3-18 to N-B3-21 (engine cost and latency, with the current file's 0.082 / 0.247 ms; cost per claim; cost and
benefit; PAL effect with cost multiple). RB's new "G8" is G13 (G8 is the silent-bug row); RB's G9 and G10 are kept
as superseded pre-fix rows beside G9b and G10b. Superseded rows are kept, with the reason in the supersession table.

- `reports/HEADLINE_NUMBERS.md`: E2a, E2b, G9, G9b, G10, G10b, G11, G12, G13, N-B3-14 to N-B3-21, N-B7-8, N-C3-1e;
  new section "Examiner review (28 Nov 2026)" with the addendum §1b cost-and-benefit table (Fable 5.2 CoT row
  included), A2-awards, N-RD-1 to N-RD-5, N-RA-1 to N-RA-8, R-F4, R-I3, R-I4, N-A8-1; notes added to E3, G2, G3, G7,
  G8b, W8, B4-1, B4-2, N-B7-7, N-B8-1, N-C3-1d, N-A3T-1; eight supersession rows.
- `docs/PAPER_FACTS.md`: A3 Terms row (110), C3 medical row (40/40), B3/B7 re-keyed row (letters re-priced); §7
  (transport and model IDs, every model run, B4 drafts); §9 (engine latency); §12 (gate study set); §19 (house
  style); new §20d (A2 awards, D1 to D5 numbers, new references, the 5.6 BM25 correction).
- `docs/LIMITATIONS.md`: Track A My claim item 5 (151/06/2020 still not on disk) and item 14 (c), (d); new items 15
  to 18 (RD); Track B item 25 (A3 on the 110); new items 29 to 35 (RAW, RF, RC, RP); P2 (fixed), new P2b, P3 (gate
  v2 note), new P3b.
- `PROGRESS.md`: one "28 Nov: examiner review" entry; open items 2, 4, 5, 8 marked done (S1); "Open after this"
  updated.
- `TASKS.md`: Done row for the review; Open rows updated (A8 part 2, C3 00003, B7 re-pricing, A3 on the 110, L9) and
  new rows (owner items, final suite and harness, RSLM and RENC, Fable 5.2 structured and latency, wording-order
  decision, parser spared heads, consumables input, matcher vocabulary, missing engine rules, corpus re-segmentation,
  datasheet wording).
- `REPORT_FOR_REVIEW.md`: new "Report L2: 28 November 2026 (examiner review)"; combined report item 8 entry 1 updated
  (00003 confirmed, letters re-priced, Amey's rule open).

AHF (owner items 5.3 and 5.4, 28 Nov, `lead/ahf`): HEADLINE N-B9-3 (Hub revision `484d3b4`) and a note on N-B9-2;
PAPER_FACTS release paragraph; LIMITATIONS item 30 rewritten; here P86 (AHF-1 merged), P99 (revision 484d3b4), the
H2 row, a §3 evidence row and §6 item 7 (Hub part resolved, N3 still open). `TASKS.md` row "Datasheet
"rate-limited" wording" is left for the lead to close.
