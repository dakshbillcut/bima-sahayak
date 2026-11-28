# Response to the examiner review (28 November 2026)

Assembled from the review agents' files in `reports/review/`: S1, RA, RAW, RB, RC, RD, RF, RJ, RP (with `RP_tables.md`,
`model_ids_table.md` and the design files `A2_design.md`, `RB_gate_error_types_design.md`, `RB_gate_v2_design.md`,
`RP_design_amendment.md`), then RENC (legal encoders on the B6 clause flags) and RSLM (local open models on
settlement), and the agents that applied the owner's answers of 28 Nov: AV3 (wording order, `OWNER_AV3.md`,
`AV3_tables.md`), AREG (the June 2020 circular, `OWNER_AREG.md`), AMISC (hand checks, API credit, front matter,
`OWNER_AMISC.md`), AFIG (figures, `OWNER_AFIG.md`) and AHF (datasheet and Hub, `OWNER_AHF.md`). Final assembly on
`lead/final` (28 Nov), after `OWNER_ANSWERS_28NOV.md` and `OWNER_NOTE_HANDCHECKS.md`.

The order follows `REPORT_REVIEW_PROMPT.md` "What to give me back": (1) response log, (2) paper changes, (3) new
evidence, (4) viva answer sheet, (5) terminology table, (6) blocked items. Addendum items are O1a to O1c and X1 to X14.

Decisions applied throughout:
- **Key sets, split by section (owner, 28 Nov, answering the lead).** Section 7.2's model accuracy and the C3 manual
  check lead with **v2_wait**: the reference answers in the rule order the models and the authors were given (the
  stored B3 prompts and the C3 kit state the sum-insured cap first), with the waiting-period disease list matched by
  cited ICD-10 disease group. **v3** (the engine's current wording order: deductible and co-payment, then the
  sum-insured cap) is given beside them, with the 282 claims the order does not move (every arm scores the same on
  those 282 in both). The engine, the gate (7.4, Table A.3), Section 7.5, A2/A4/A6 and the product use **v3**. v1 (the
  keyword match of the submitted report) and the readings with sub-limits also matched medically go in Table A.4.
  Captions say why.
- **Number format (owner, 28 Nov):** Indian digit grouping and "Rs" in all new paper text, matching the redrawn figures
  (Rs 2,61,000; Rs 1,48,275). RJ's edits that changed Indian grouping to international are dropped.
- **Hand checks (`OWNER_NOTE_HANDCHECKS.md`):** "both authors worked the items independently and by hand, then
  adjudicated their differences." The owner's statement (L2, 26 Nov) is the record. The one limitation kept is rule
  design (the authors set the rules the engine follows). The disease reading (the sheet's disease words mean the
  disease) is settled.
- Gate v1 stays the reported gate (RB Option A); gate v2 is described as a recomputation check.
- No more paid calls (owner §2): Fable 5.2 structured JSON is "not run (no API credit)"; LLM latency was not measured
  (pilot medians are quoted).
- Owner decisions: clause 7 of the June 2020 circular is not applied to policies silent on ICU stays (the warning
  stays); the corpus release stays as published for now (N3).
- Reference [1] is deleted and every later citation number falls by one (P03, P106); every NEW line uses the final
  numbers.

Placeholders filled by the lead (28 Nov): test count **3,662 (full sharded suite at 887b018, 0 failed, 2 skipped; ruff clean)**; release tag **v1.2**; **31** silent failures
re-introduced and caught (one full `python scripts/verify_silent_bugs.py` run: 31 verified, 0 not, suite passing
before and after); Phi-3.5-mini PAL on all 300 claims **2.0% [0.9, 4.3] (6/300; 7/300 on v3)**; B7 wrongful-deduction
F1 with the letters re-priced in the wording order: **vision Gemini 2.5 Flash-Lite 0.723 [0.636, 0.801], OCR plus rules 0.600 [0.510, 0.693], vision Sonnet 5.5 0.759 [0.681, 0.826], equal to the medical-key values on every arm (N-B7-10)**.

No paid call was made in assembly. Paid spend in the review round: $10.38 (RP, Fable 5.2 chain-of-thought).

## 1. Response log

One row per finding. "File" is the agent file under `reports/review/` with the full answer, evidence and commits.
"See X" marks a finding answered under another ID. Paper edits are the P-numbers of section 2.

| ID | Action | What was done | Evidence | Status | File |
|---|---|---|---|---|---|
| A1 | DEFEND + CHANGE | No standard outside the project adjudicated the engine; the reference answers are its output, so its 100% holds by construction, and the paper says so (Fig 7.3, 7.2, Section 8, Limitation 6). Three checks do not come from the engine code: both authors' manual verification of 40 claims (worked independently and by hand, then adjudicated: 40/40 in the rule order their sheets stated with the medical match, 39/40 with the keyword match, 37/40 in the engine's current order, where the 3 differences come from the order), rules cited to IRDAI text, and the award sample (A2). P01, P55, P58, P62, P83, P84, P88 | `results/b3_handcalc.json`; `results/b3_handcalc_v3.json`; `reports/A0b_engine_rules.md`; `results/a2_awards_engine_check.json` | Done | RA, S1, RAW, AV3, AMISC |
| A2 | RUN + CHANGE | Design committed before any award was read; seeded sample of 80 health awards (30 corpus-wide, 50 deduction-mention); 11 recomputable (1/30 and 10/50); engine = insurer 5/11, = Ombudsman 5/11; no award states a UIN; 67/80 public-sector Mediclaim not in the library. The classification is single-annotator: a coding agent (agent RAW) read every award and recorded a verbatim quote per value; "read by hand" corrected; no second reader (owner §1). Same output in both stage orders (AV3). P18, P63, P83, P84 | `reports/review/A2_design.md` (`6797435`); `results/a2_award_sample.json`; `results/a2_awards_engine_check.json`; `data/manual/a2_awards/extraction.json` | Done | RAW, AMISC |
| A3 | DEFEND + CHANGE | Both authors worked the 40 C3 claims and the 300 C4 clauses independently and by hand, then adjudicated their differences (owner's statement L2 is the record; `OWNER_NOTE_HANDCHECKS.md`). The code was written by coding agents under the authors' direction; the authors set the rules the engine follows, so the check is independent of the engine's arithmetic and implementation and not of its rule design, which stays as the one limitation. The disease reading is settled (00093 repudiated, 00003 Rs 45,000). P58, P62, P84, P100 | `reports/B3_handcalc.md`; `docs/PERMISSIONS.md` §8; `git log -- src/bima/engine` | Done | RA, AMISC |
| A4 | DEFEND + CHANGE | The LLM got a fixed text rendering of the record (`describe_policy`, `describe_claim`) plus the seven-step order, with non-payable lines pre-marked; the engine got the typed `PolicySpec` and `ClaimInput`. So Table 7.1 measures sheet reading, rule application and arithmetic, not extraction. The 11 flags: 3 accident carve-outs, 8 "calculus". Report error found: Opus 5.5 PAL without the 11 is 286/289 = 99.0%, not 100%. P57, P59 | `src/bima/models/deduction_a1.py`; `results/b3_analysis.json` → `test_excl`; N-RA-4 | Done | RA |
| B1 | RUN + DEFEND + CHANGE | Confirmed: on all 176 study claims the correct payout is within Rs 0.39 to 0.66 of B − D_hi, because one policy template fixes every uncertain deduction; +1% missed 71/72 on room-breach claims. Framed as intended (underpayment is the policyholder's risk), with the varied-policy result beside it (−1% flagged on 39/246). P35, P67, P69 | `results/gate_interval_position.json`; `results/gate_error_types_v1icu.json` | Done | RB |
| B2 | CHANGE | Neither bound is a sum: both walk the stage order. Eq. 3 is right as an inequality; its description is replaced by Eq. 3a/3b from `deduction_interval()`. P35 | `src/bima/eval/gate.py` lines 167 to 246 | Done | RB |
| B3 | RUN + DEFEND + CHANGE | The 4,000 controls are 20 more seeds of the first generator (one template), not dev/test/stress; all 4,000 and 560 claims distinct (4,560 distinct), so the Wilson bounds stand at claim level. After the P2 and P2b fixes the gate has 0 false alarms on 7,220 controls including the 300 varied test claims (was 24/300). P67, P84 | `results/gate_interval_position.json` → `controls`; `results/gate_v2_comparison_v1icu.json` | Done | RB |
| B4 | RUN + CHANGE | Design committed first (`ac95fd5`); structural error types on the 300 test claims, now 21 in the engine's current order (T21: the earlier cap-first order). Caught: paid repudiations 25/25, wrongful repudiations 246/246, prior SI use 10/10. Missed: sub-limit 54/54, proportionate deduction 62/62, co-pay before deductible 48/56, cap first 16/18. Gate v2 (recomputation check, not the reported gate) catches all 21. P01, P67, P81, P84, P88, P94 | `results/gate_error_types_v3.json`; `results/gate_error_types_v2gate_v3.json`; cap first `results/gate_error_types_v1icu.json` | Done | RB, AV3 |
| C1 | CHANGE | Paragraph at the start of 7.2: LLMs are evaluated to test the design choice and to supply payouts with known errors for the gate. P53 | P53 | Done | RC |
| C2 | RUN (look-up) + CHANGE | The 7.5 drafts are the September B4 study: Haiku 4.5 and Gemini 2.5 Flash-Lite via OpenRouter, chain-of-thought, temperature 0, 100 claims of the first generator; not the 7.2 models or claims, and not chosen for their error rate. 7.5 and Table 7.2 now lead with miss and false-alarm rates. P70, P73 | `runs/b4_scaled/results.json` (`providers`, sha256 `b83a953699823f1a`); `scripts/run_b4_scaled.py` l. 189-217 | Done | RC |
| C3 | RUN + CHANGE | Engine timed locally: 0.08 ms per claim, 0.25 ms with parsing and gate (median of 10 passes; a re-run gave 0.09 / 0.25 ms). LLM cost per claim = run cost / 300 (US$0.0003 to US$0.0395; Rs 0.03 to Rs 3.72 at Rs 94.04). LLM latency not measured: the B3 runs went through Message Batches (0 of 11 row files store a time); the only stored per-call timings are the 22 Oct pilot's (3 claims, standard API): medians 6.1 s (Haiku 4.5) to 10.8 s (Opus 5.5). Timed sub-run not run (no API credit; owner). Local models: 1.2 to 37 s per claim (RSLM). P62, P103 | `results/cost_latency_per_claim.json`; `results/llm_latency_stored_runs.json`; `results/cost_latency_per_claim_rerun_amisc.json`; `results/b3_local_slm.json` | Done (timed sub-run closed by owner: not run) | RC, RP, AMISC, RSLM |
| C4 | DEFEND + RUN + CHANGE | The runs hold 22 of 24 test cells; the table showed 6. Fable 5.2 CoT run (RP, $10.38); Fable 5.2 structured JSON "not run (no API credit)" in Table 7.1, the text and Table A.1. Full grid in Table 7.1 on v2_wait with v3 beside. P57, P59, P92 | RC "C4 cell inventory"; `results/b3_review_grid.json`; `results/b3_review_grid_v3.json` | Done (structured arm closed by owner: not run) | RC, RP, AMISC |
| D1 | RUN + CHANGE | No IRDAI document held prescribes the stage order. All 30 readable assessment-order clauses (Care, Niva Bupa) take the deductible before the sum insured, 28 the co-pay too. Owner decision (§5.1): the wording order for every policy. Engine default changed (tests first; cap first stays reachable as `stage_order("cap_first")`); keys_v3 beside v1 and v2 (B3 test 18/300, dev 5/60, hard 20/100, B7 5/200 higher); every stored run re-scored at $0. Examiner's case: Rs 7,00,000 on any policy. Section 7.2 and C3 lead with v2_wait (the order the models and authors were given), v3 beside (owner's split). Gate ICU-head defect found and fixed (silent-bug entry 31). P30, P33, P34, P35, P57 to P62, P84, P104 | `results/b3_rekey_order.json`; `data/benchmarks/b3/keys_v3.json`; `results/review_rd.json`; `src/bima/engine/claims.py`; `tests/test_engine_stage_order.py` | Done | RD, AV3 |
| D2 | DEFEND + CHANGE | Circular IRDAI/HLT/REG/CIR/151/06/2020 now held and quoted with pages (clauses 4 to 7 p. 1, clause 8 p. 2). Engine default kept (listed as superseded in the 2024 Health MC; 2020 standard product spares medicines only); the warning quotes clause 4 and gives the payable with diagnostics spared. Parser reads spared heads from the 20 wordings with the 2020 definition (18 of 110); RD's 30 of 110 corrected to 25. Clause 7 (ICU): the engine never scales the ICU charge; for a silent record it scales an ICU stay's associated charges and warns; owner decided not to make clause 7 the default. P34, P84, P91 | `results/review_areg.json`; `src/bima/engine/claims.py` (`IRDAI_151_*`); `tests/test_proportionate_norms_151.py` | Done | RD, AREG |
| D3 | CHANGE | Claim input `hospital_differential_billing` (yes / no / unknown): demo claim Rs 1,48,275 (yes, unknown + warning naming Rs 71,750), Rs 2,12,850 (no); the gate interval covers both. The warning and the paper cite clause 6 (p. 1) of the circular; 17 of 110 standalone products repeat it. P49 | `tests/test_engine_differential_billing.py`; `results/review_areg.json`; `results/review_rd.json` | Done | RD, AREG |
| D4 | RUN + CHANGE | Realistic variant: associated charges at the room ratio 0.5 in the eligible room: bill Rs 169,250, insurer Rs 148,275 in both rooms, policyholder Rs 20,975. Caption caveat. P51 | `results/review_rd.json` → `fig_7_2` | Done | RD |
| D5 | RUN + CHANGE | Annexure I has 146 items (68/37/23/18); the table has 145, ambulance applied by its own rule. List I optional, II-IV subsumed; the engine deducts all four with a reason per list. A consumables rider is not handled (24 of the 110 standalone products offer one). P20, P25, P31, P32, P84 | `results/review_rd.json` → `d5_*` | Done (rider stated as a limitation) | RD |
| E1 | RUN + CHANGE | 15,305 = 3,254 health + 11,441 life + 610 other (508 miscellaneous, 57 fire, 40 motor, 5 none). P21, P22 | `results/review_award_lines.json` | Done | RA |
| E2 | DEFEND + CHANGE | Of 205 distinct PDFs: 130 parsed (69 wordings, 61 CIS), 72 outside health indemnity by content, 3 no text; the 3 travel documents were never part of the gap. The 130 carry 96 distinct UINs (7 none). The 4 Care Health documents stay "unclassified" (owner §5 item 6); P23 says only that 4 of the 21 unclear documents are from a health insurer. P20, P23 | `results/v1_step1_parse.json`; `results/spec_product_lines.json` | Done | RA, AMISC |
| E3 | RUN + CHANGE | The 7 missing bugs (22-27, 29) added to `REVERTS` (`0cc01df`); AV3 added entry 31 (gate ICU-head defect, `e033788`); each caught on its own. Paper: "31 numbered silent failures, each re-introduced and caught". P65, P78, P80, P96 | `scripts/verify_silent_bugs.py` (31 entries) | Done; lead fills 31 after the full harness run | RA, AV3 |
| E4 | CHANGE | Stress-set results added: no configuration 100%; highest Sonnet 5.5 CoT 99% [94.6, 99.8] in the prompt's order, 79% [70.0, 85.8] in the current order; only 3 models run. P57 | `results/b3_rescore_medical.json`, `results/b3_rescore_v3.json` → `headline.*.stress` | Done | RA, AV3 |
| E5 | DEFEND + CHANGE | Two different 200-claim sets: B7 (seed 20261120; 600 images, 200 letters) and A4 (seed 20261112; 60 dev / 140 test). Table 4.1 gains the A4 row. P20, P76 | `results/b7_benchmark.json`; `results/a4_claims_eval_text_medical.json` | Done | RA |
| E6 | DEFEND + CHANGE | The 176 are the payable part of a separate 200-claim gate-study set (24 Excl01 repudiations), not of the 300. Repudiations are checked exactly (non-zero payout flagged): T03 25/25, T04 246/246. P20, P67 | `results/gate_interval_position.json`; `results/gate_error_types_v1icu.json` | Done | RB |
| E7 | CHANGE | Second Gemini-judge row added (Gemini 2.5 Flash-Lite drafts, current order: missed 64%, false alarm 56%, before 50%, after 22%). P71, P73, P74 | `results/b4_rescore_v3.json` → `arms.google/llm_judge@google.v3` | Done | RA, AV3 |
| E8 | DEFEND + CHANGE | Two different sets: the 22 Oct holdout (single-policy generator, seed 20261231, 9,000 rows) and the 11 Nov B3 test set (varied-policy generator, seed 20261111). P56 | `reports/holdout_design.md`; `reports/B3_design.md` | Done | RA |
| E9 | CHANGE | The 7.5 judge is Haiku 4.5 (`anthropic/claude-haiku-4.5`, OpenRouter, temperature 0); Haiku 5.5 is not involved. pass^3 defined at first use. P42, P57, P71, P73 | `runs/b4_scaled/results.json` → `providers` | Done | RA |
| E10 | RUN + CHANGE | Table of model IDs as sent, API and version, temperature, effort, max_tokens per run (Table A.2). 4.4 and the limitation now say what is not recorded (returned snapshot string, default effort, September commits). P27, P84, P93 | `reports/review/model_ids_table.md` | Done | RA |
| F1 | DEFEND + CHANGE | The demo ranks precedents with BM25 only; the 5.6 sentence claiming RRF was wrong. BGE-M3 v. RRF +0.023 [−0.003, +0.050], not established, on an unvalidated proxy. Retrieval moves to Appendix B. P40, P95 | `src/bima/api/models.py` L253-271; HEADLINE B1-1, B1-4, B1-5 | Done | RF |
| F2 | DEFEND + CHANGE | Two things: a rule-based clarity score, and the B6 flags shown only as "possible" (macro-F1 0.347 [0.229, 0.435], below zero-shot Sonnet 5.5 0.393; no supported threshold, 0 shown as a flag). InLegalBERT and Legal-BERT with the same recipe score lower (0.283, 0.264). P40, P41, P95 | `results/b6_gold_scores.json`; `results/b6_legal_encoders.json`; N-B6-8b, N-B6-11b, N-B6-12b, N-B6-16 | Done | RF, RENC |
| F3 | DEFEND + CHANGE | Shown only on the appeal screen as "Model estimates: not a decision", with caveats and a sensitivity list; letter unchanged by it (tests). Time split: raw models at or below the test-years majority; isotonic-calibrated LightGBM 0.963. Moved to Appendix B. P95 | `reports/A5_appeal.md` 6.3; `tests/test_appeal_estimates.py`; `results/b8_b2_time_split.json` | Done | RF |
| F4 | RUN + CHANGE | Git cannot show the corrections came only from dev failures: the split, the untuned run (test rows included) and the corrections were committed together (`bb0d1cd`). Every test failure kind but one also occurs on dev; the exception (1 case in 200) had no correction aimed at it; C152 left unfixed. Wording: "corrections made using the development set; the test set was scored both times". P76 | `results/review_f4_failure_kinds.json`; commits `bce03dc`, `bb0d1cd` | Done | RF |
| F5 | DEFEND + CHANGE | Acknowledged: parser precision (45/50), the silver set and the redaction labels rely on models; the 7.5 finding is narrower (LLM judges where a deterministic check exists). Table 7.3 and Limitation 2 name the labeller. P76, P84 | HEADLINE V1-3b, N-R6-1, N-R6-10, P-1 | Done | RF |
| F6 | DEFEND + CHANGE | Offline: typed or PDF-text bills by rules, photos by local OCR + rules (204/600 as run); no language model runs offline; Hindi/Hinglish questions by a template path (40/50, then 18/50). Vision reader, model replies and voice need keys. P41 | `src/bima/bills/reader.py`; `src/bima/assistant/explain.py`; `docs/LAPTOP_SETUP.md` | Done | RF |
| F7 | DEFEND + CHANGE | No spec was built by hand: the rule-based parser produced all 130. Validation: executability, field precision 45/50, silver set P 0.741, R 0.514, F1 0.607 (21 policies). The B3 claims use generated policies, so parser errors do not enter Table 7.1. P76, P82, P84 | `scripts/parse_health_wordings.py`; N-R6-8b, N-R6-10 | Done | RF |
| F8 | RUN (existing) + CHANGE | Best prompted arm now 3-shot Opus 5.5 0.793; every fine-tuned encoder below it after BH; "fine-tuning beats prompting" not supported. Kept because the demo runs offline on a CPU. P95 | `results/a3_v3.json`; N-A3-8, N-A3-9 | Done | RF |
| F9 | DEFEND + CHANGE | Contamination can be neither shown nor excluded (Qwen2.5-3B p = 0.0105; SmolLM3 replication p = 0.102); affects only award-based components; the settlement claims were generated in 2026. P95 | HEADLINE C1, C2, C6, C6b, N-B8-5 | Done | RF |
| G1 | RUN + CHANGE | McNemar + BH reported: between models within method, 50 pairs, 43 (v1) / 45 (v2_wait) / 45 (v3) significant; with the Fable 5.2 CoT arm, 55 pairs, 46 / 48 / 48. Within model across methods (post hoc) 15 / 14 of 31. P57 | `results/review_b3_stats.json`; `results/b3_review_grid.json`; `results/b3_review_grid_v3.json` | Done | RA, RP, AV3 |
| G2 | RUN + CHANGE | Wilson CIs on every Table 7.1 row, prompt's order and current order; "best" dropped everywhere. Fable 5.2 v. Opus 5.5 PAL p_BH 0.13 (v2_wait and v3), 0.65 (v1); direct p_BH 0.0006 (0.008 v1). P01, P57, P59, P60, P88, P104 | same | Done | RA, RP, AV3 |
| G3 | RUN + CHANGE | Sonnet 5.5 low v. medium not significant after BH (31 v. 16, p_BH 0.072 v1; 0.106 v2_wait); both far below default (p_BH < 1e-6); 0 thinking tokens at both. P61 | `results/review_b3_stats.json` → `effort_direct` | Done | RA |
| H1 | CHANGE | "All data used are public" replaced by what the data is and where personal data is handled. P19 | P19 | Done | RF |
| H2 | CHANGE + DEFEND | Source described neutrally (123 live, 346 Internet Archive; Mediclaim books located by requesting file names that follow the site's pattern). The repository does not support the datasheet's "robots.txt checked first, rate-limited" (6 parallel requests, no delay); the paper does not repeat it. P21. Datasheet, Hugging Face card, datasheet copy and manifest now carry the owner's wording (six parallel requests, no delay, robots.txt not checked at the time) and the robots.txt status (404 on 28 Nov 2026); Ethics P86 states both | `src/bima/acquisition/cio_probe.py`; `data/manifests/cio_books_manifest.csv`; `docs/AWARD_CORPUS_DATASHEET.md`; Hub revision `484d3b4` (`results/review_ahf_hf_card.json`, HEADLINE N-B9-3) | Done (AHF) | RF (wording also RJ), AHF |
| H3 | CHANGE | Name and policy-number counts moved from 4.1 to Ethics. P21, P86 | P21, P86 | Done | RF |
| H4 | CHANGE | Abstract and Conclusion lead with the engine and the gate; "best" removed; the judge summary replaced by measured rates (CoVe detected 82% to 87% in the current order). P01, P88 | `results/b4_rescore_v3.json`; `results/cost_latency_per_claim.json` | Done | RC, AV3 |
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
| I1 | CHANGE + DEFEND | The only component that decides its own next step is the orchestrator (chooses tools, records profile values, asks follow-ups; at most 5 tool rounds); it failed its pre-specified criteria in three tests, so the template path ships. Evidence for Indian users is synthetic Hindi/Hinglish sets and 30 real voice clips; no user study. New 7.7. Title fixed by the owner (§4): "Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims". P77, P101 | HEADLINE N-A1-1, N-A1-4, N-A1-6, N-A1-16, N-A1-19, N-A1-21 to 27, N-A1-15, N-V-1 to N-V-4 | Done | RF, AMISC |
| I2 | CHANGE | New 2.7: Bima Bharosa (from the PPI Master Circular 2024, p. 135, local copy) and Insurance Samadhan (home page, robots.txt allows `/`). P16, P91 | `data/manual/irdai/regulations/Master_Circular_on_Protection_of_Policyholders_Interests_2024.pdf` p. 135 | Done | RF |
| I3 | CHANGE | Ethics rewritten: collection, supervisor's permission, publisher's rights not cleared, Hugging Face release, masking, takedown contact, licence statement, redactor recall 0.835 and what the shipped index holds. P86 | `docs/PERMISSIONS.md`; `results/b9_upload.json`; `results/review_i3_bm25_index_tokens.json` | Done | RF |
| I4 | RUN + CHANGE | Figure 1.1 kept only with figures that have a page in a repository document: 32,655 health complaints (CIO Annual Report 2024-25, Statement H2, p. 40), all lines 53,102 (p. 34) in the caption. 3.26 crore, 8%, 53,184 and 71% dropped (all 98 CIO pages OCR'd and 7,505 documents searched; none has them). Reference [1] (IRDAI Annual Report) deleted; later citations renumbered. P03, P106 | `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json`; `data/raw/cio_awards/annualreports__AnnualReport2024-2025.pdf` | Done | RF, AMISC, AFIG |
| I5 | CHANGE | Code availability statement (private repository, on request, release tag v1.2), author contributions (code written by coding agents under the authors' direction), AI-assistance statement, "our" declaration and Acknowledgement fixes as suggested wording; pages 1 to 6 are not part of this review (owner's note). P97 to P100, P102 | `git remote -v`; `OWNER_ANSWERS_28NOV.md` §4 | Done; lead fills v1.2 | RF, RJ, AMISC |
| J-term | CHANGE + DEFEND | Every term of the examiner's J table replaced where it appears, plus about 20 more found in the full pass (demo claim, holdout, planted-mutant, FA, oracle, rule inventory, ...); standard terms kept and defended (metamorphic relation, mutation testing, held-out set, silver-standard, LLM-as-a-judge, pass^k, exchangeability test, design effect, Wilson interval). Section 5 table | RJ E05 to E89 → P-blocks | Done | RJ |
| J-def | CHANGE | Policy specification, consistency gate and fact lock each defined once (P29, P37, P38); plain prose elsewhere (5 PolicySpec uses, 4 gate names unified). | P08, P09, P24, P28, P29, P36 to P38 | Done | RJ |
| J-pat | CHANGE + DEFEND | "X, not Y": 17 counted, 12 rewritten, 3 limitation sentences kept, 2 kept as real contrasts (decision support in 2.1; Eq. 3 as a consistency test). Aphorism, personified abstractions, set-up-then-twist, self-conscious framing, repeated hedges (the synthetic-reference caveat now 4 times, not 7), diary lines and sweeping summaries rewritten. No banned vocabulary, em dashes or rhetorical questions remain. | P02, P04 to P07, P12, P13, P34, P69, P70, P80, P89, P90 | Done | RJ |
| J-cur / J-num | CHANGE | "Rs." → "Rs" (14 occurrences); decimals → percentages in 7.2; Fig 4.1 ticks. RJ's Indian → international conversions are dropped: the owner chose Indian grouping for the text and the figures (28 Nov), so every NEW line uses it (Rs 2,61,000; Rs 1,48,275). | P22, P42, P46 to P51, P56 | Done | RJ; owner |
| J-model | CHANGE | Provider or partial names → model names (Haiku 4.5, Gemini 2.5 Flash-Lite, Haiku 5.5, Sonnet 5.5, Opus 5.5) in 18 figure and table labels, 2 table cells and 5 sentences. | P54, P55, P70, P71, P73, P74, P76 | Done | RJ |
| J-head | CHANGE | Question heading 7.2 and four more headings (2.6, 4.4, 7.4, 7.8) made descriptive. | P14, P26, P52, P66, P78 | Done | RJ |
| J-decl / J-ack | CHANGE | "my" → "our"; "Regards" removed; two generic phrases replaced; kept as suggested wording (the front matter is not part of this review). | P97, P98 | Done (suggestions for the owner) | RJ |
| J-cite | CHANGE | pass^3 defined with τ-bench's pass^k; self-consistency and chain-of-verification cited; author lists checked against arXiv (28 Nov), venues as the owner gave them; final numbers [25] to [27] after [1] is deleted. | P42, P71, P73, P91, P106 | Done | RJ, AMISC |
| O1a | RUN + CHANGE | Full grid (23 cells run + Fable 5.2 structured "not run (no API credit)") on v1, v2_wait, v2_both, v3, v3_both with Wilson, catastrophic, MAE, cost; McNemar + BH (50 and 55 pairs); Fable 5.2 PAL v. direct paired p = 1.0; Fable 5.2 CoT paid run (295/300 v1, 298/300 v2_wait, 280/300 v3, $10.38); models appendix. P57, P59, P60, P92, P104 | `results/b3_review_grid.json`; `results/b3_review_grid_v3.json`; `results/b3_review_fable52_llm_cot.json`; design `62e63b1` | Done (structured arm closed by owner: not run) | RP, AV3 |
| O1b | RUN + CHANGE | Cost-and-benefit table (Table 7.1b) in the prompt's order with the current order beside, PAL effect per model with cost multiple, two local-model rows, and the two non-circular measures (manual verification; gate on drafts, B4-u as upper bound only). P62 | `results/cost_latency_per_claim.json`; `results/cost_latency_per_claim_v3.json`; `results/b3_local_slm.json` | Done | RC, RP, AV3, RSLM |
| O1c | CHANGE | 5.6 names every encoder, the GBM arms, the small LMs used for contamination and the local instruction-tuned models; the legal-encoder result is in Appendix B. P40, P95 | N-A3-1, N-A3-2, L-R2a to c, B2-1, B2-2, C6, C6b, N-B8-5, N-B6-16 | Done | RF, RENC, RSLM |
| O1c-1 | RUN | Local open instruction-tuned models, 4-bit, greedy, same prompts, 300 test claims (design `9d5a0ce`): Qwen2.5-7B-Instruct PAL 38/300 = 12.7% [9.4, 16.9] (10.3% current order), direct 3.3%; Mistral-7B-Instruct-v0.3 1.0% / 0.0%; Phi-3.5-mini direct 0.3%, PAL 2.0% [0.9, 4.3] (6/300) (all 300 claims; 7/300 on v3); identical on v1 and v2_wait; Llama-3.1-8B and Gemma-2-9B gated. P40, P62, P88, P92, P103 | `results/b3_local_slm.json`; `reports/review/RSLM.md` | Done; Phi-3.5 PAL completion running (2.0% [0.9, 4.3] (6/300)) | RSLM |
| O1c-2 | RUN | InLegalBERT and legal-bert fine-tuned with the B6 recipe (design `32ef972`), scored on the 186 adjudicated human test clauses: macro-F1 0.283 [0.186, 0.359] and 0.264 [0.161, 0.349] against 0.347 [0.229, 0.435] for ModernBERT-large; neither found any of 7 hidden-limitation positives; ModernBERT-large stays. P40, P95 | `results/b6_legal_encoders.json`; `reports/review/RENC.md` | Done | RENC |
| O1c-3 | DEFEND | GBM for settlement not run: settlement is rule arithmetic, not a learned mapping; one sentence if asked (viva). | addendum §1c item 3 | Done (no run, by decision) | assembler |
| X1 | CHANGE | +50% is 161/176 and +100% 171/176, not "all at +50% and above"; text fixed and Figure 7.5 redrawn with eight bars, y-axis capped at 100% (`scripts/make_report_figures.py`; the v3 gate study gives the same counts). P67, P68 | `results/gate_interval_position_v1icu.json`; `results/gate_interval_position_v3.json`; `docs/paper/end_sem/figures/fig_7_5_gate_perturbations.pdf` | Done | RB, AFIG |
| X2 | CHANGE | See F8. | see F8 | Done | RF |
| X3 | CHANGE | All "single reader" lines rewritten (7.2, Discussion, Limitation): C3 and C4 were worked by both authors independently and by hand, then adjudicated; C4 kappa 0.488 to 0.893, 34 of 36 disputes adjudicated. P58, P83, P84 | `results/b3_handcalc.json`; `results/b6_gold.json` | Done | RA, AMISC |
| X4 | CHANGE | See F2. | see F2 | Done | RF |
| X5 | CHANGE | 4.1 and Ethics rewritten for the public release (with H2, H3, I3). P21, P86 | `results/b9_upload.json` | Done | RF |
| X6 | CHANGE | 4.3 says ambulance is a separate engine rule; 36/300 test and 12/100 stress claims affected, reported with and without them. Merged with D5. P25, P57 | `results/engine_rule_impact.json` | Done | RA, RD |
| X7 | CHANGE | Test count and bug reverts restated as "3,662 (full sharded suite at 887b018, 0 failed, 2 skipped; ruff clean)" and "31" (31 entries in `REVERTS`). P65 | lead; HEADLINE G8b, N-RA-7 | Done; lead fills 3,662 (full sharded suite at 887b018, 0 failed, 2 skipped; ruff clean) and 31 | RA |
| X8 | RUN + CHANGE | See E1. | see E1 | Done | RA |
| X9 | CHANGE | See E7. | see E7 | Done | RA |
| X10 | CHANGE | See E4. | see E4 | Done | RA |
| X11 | CHANGE | New 7.7 on the assistant, Hindi, voice and the fact lock as a detector; orchestrator did not pass, template ships. P77 | as I1; N-A1-19, N-C7-1 | Done | RF |
| X12 | CHANGE | Wrongful-deduction row: 115/116 found, none flagged wrongly (0/434), F1 0.996 [0.986, 1.000]; unchanged in the engine's current order (E5c); the addendum's 122/123 and E5's 116/117 superseded. P76 | `results/a4_wrongful_f1_medical.json`; `results/a4_claims_eval_text_wording.json`; HEADLINE E5b, E5c | Done | RA, AV3 |
| X13 | CHANGE | Key sets: Table 7.1 leads with the medical match in the prompt's order (v2_wait), with the current order (v3) and the 282 unmoved claims beside; keyword match (v1) and the sub-limit readings in Table A.4; moved claims listed in the caption and `results/b3_rekey_order.json`. P34, P57, P59, P104 | `data/benchmarks/b3/keys_v2.json`; `data/benchmarks/b3/keys_v3.json`; `results/b3_rescore_medical.json`; `results/b3_rescore_v3.json` | Done | RA, AV3 |
| X14 | RUN (look-up) + CHANGE | See C2. | see C2 | Done | RC |

**Other items answered in the same round (not examiner IDs).**

| Item | Action | What was done | Evidence | Status | File |
|---|---|---|---|---|---|
| RN1-A8 laptop zip | RUN + CHANGE | Clean unpack in a fresh venv with only the demo requirements: doctor passes, `verify_bundle.py` passes, every endpoint answers; two crashes (httpx, pymupdf imports) fixed with tests | `tests/test_demo_minimal_install.py`; commits `074b11f` to `09e4c8d` | Done; tag v1.2 | S1 |
| RN1-A3 market flags on the 110 | RUN | 16/110 [0.092, 0.223] v. 18/123; no flag on the 110 moves; after AREG's re-parse 18/110 [0.106, 0.244], 26 flags (current; the screen's market since `3f2704e`) | `results/a3_market_flags_110.json` | Done | S1 |
| RN1-L9 2020 guideline line | CHANGE | "proportionate" does not occur in 194/07/2020; written into REGULATORY_FINDINGS §5 and A0b §5 | `77f6167` | Done | S1 |
| RN1-B7 letters re-priced | RUN | 7 of 200 letters change; F1 back to v1 on 5 of 6 arms | `results/b7_letters_v2_medical.json` | Done | S1 |
| RN1-C3 claim 00003 | CHANGE + RUN | Confirmed at 45,000.00 under the medical sub-limit (owner); engine v. adjudicated 40/40 on v2_wait and v2_both; in the engine's current order 37/40 (AV3); the disease reading is settled (owner) | `results/b3_handcalc.json` | Done | S1 |
| Gate P2 and P2b fixes | CHANGE + RUN | Zero-payout check (`b91aec1`) and ICU excess (`742a22d`), tests first; v1 false alarms 0/7,220 | `results/gate_v2_comparison_v1icu.json` | Done | RB |
| Gate v2 | RUN | Built as `gate(..., version=2)`, not the product gate (Option A) | `results/gate_v2_comparison.json` | Done | RB |

**28 Nov: owner's answers and decisions, and what they changed (`OWNER_ANSWERS_28NOV.md`, `OWNER_NOTE_HANDCHECKS.md`).**

| ID | Action | What was done | Evidence | Status | File |
|---|---|---|---|---|---|
| OWN-1 Hand checks | CHANGE | C3 and C4 described as "both authors worked the items independently and by hand, then adjudicated their differences"; the owner's statement L2 is the record and no further statement is needed; the only limitation kept is rule design; the disease reading is settled. P01, P58, P62, P84, P88, P100; viva 1 and 7 | `OWNER_NOTE_HANDCHECKS.md`; `docs/PERMISSIONS.md` §8 | Done | AMISC; final assembly |
| OWN-2 API credit | CHANGE | No more paid calls: Fable 5.2 structured JSON "not run (no API credit)"; LLM latency not measured, pilot medians quoted; grid and cost scripts re-run on what exists (identical outputs) | `results/llm_latency_stored_runs.json`; `results/cost_latency_per_claim_rerun_amisc.json` | Done (closed by owner: not run) | AMISC |
| OWN-3 Circular 151/06/2020 | RUN + CHANGE | Circular held (2 pp., SHA-256 `8b786b22…`), clauses 3 to 9 quoted with pages; engine warnings cite clauses 4, 6 and 7; ICU-stay carve-out field; parser reads spared heads from 20 wordings; new reference [28]. P34, P49, P84, P91 | `results/review_areg.json`; `docs/REGULATORY_FINDINGS.md` §5a | Done | AREG |
| OWN-4 Front matter | CHANGE | Title fixed; Figure 1.1 one box (32,655, p. 40), reference [1] deleted and citations renumbered; AI-assistance statement; repository private with tag v1.2; references [25] to [27] checked against arXiv | P03, P91, P99, P101, P102, P106 | Done; lead fills v1.2 | AMISC, AFIG |
| OWN-5.1 Wording order | RUN + CHANGE | Wording order the engine's default for every policy; keys_v3; every stored run re-scored on v3 at $0; split by section applied (7.2 and C3 lead with v2_wait, v3 beside) | `reports/review/OWNER_AV3.md`; HEADLINE N-AV3-1 to N-AV3-7 | Done | AV3; final assembly |
| OWN-5.2 A3 on the 110 | RUN + CHANGE | The Terms-to-watch market is the 110 standalone hospitalisation specs: 18 of 110 flagged [0.106, 0.244], 26 flags (after AREG's re-parse; 16 of 110 before) | `results/a3_market_flags_110.json`; `3f2704e` | Done | S1, AMISC, AREG |
| OWN-5.3 Datasheet | CHANGE | Owner's collection wording in the datasheet and on the Hub (revision 484d3b4); robots.txt 404 (28 Nov). P86, P99 | `results/review_ahf_hf_card.json` | Done | AHF |
| OWN-5.4 Names (N3) | DEFEND | The release stays as published for now (owner, 28 Nov); the paper states what it keeps and why. P86 | `docs/AWARD_CORPUS_DATASHEET.md` | Done (closed by owner) | AHF; owner |
| OWN-5.5 Matcher vocabulary | CHANGE | No change; the four unmatched terms are a limitation. P84 | `reports/A2_awards_engine_check.md` | Done (closed by owner) | AMISC |
| OWN-5.6 Care documents | DEFEND | The 4 Care Health documents stay unclassified; P23 as written | `results/spec_product_lines.json` | Done (closed by owner) | AMISC |
| OWN-6 Clause 7 default | DEFEND | Not applied to records silent on ICU stays (owner, 28 Nov); the engine warns with the amount without the deduction; sensitivity 16/300 test keys (cap first). P34, P84 | `results/review_areg.json` → `icu_clause_7` | Done (closed by owner) | AREG; owner |
| OWN-7 Number format | CHANGE | Indian grouping and "Rs" in every NEW line and figure; RJ's international conversions dropped | section 2; `docs/paper/end_sem/figures/README.md` | Done | owner; final assembly |
| OWN-8 Figures | RUN + CHANGE | `scripts/make_report_figures.py` draws all 12 figures; Figure 7.4 v2_wait bars with v3 markers, Figure 5.2 in the wording order, Figure 7.6 on the v3 re-score, Figure 7.5 unchanged (the v3 gate study gives the same counts); options `--beside`, `--stage-keys`, `--b4-keys` with tests | `docs/paper/end_sem/figures/`; `tests/test_make_report_figures.py`; `0d51d5f`, `16b53f3` | Done | AFIG; final assembly |
| OWN-9 Gate ICU-head defect | CHANGE | Exposed by the wording order: an ICU stay billed on the room head got no room excess; fixed tests first; silent-bug entry 31 | `f269880`; `tests/test_gate_icu_on_room_head.py` | Done | AV3 |
| OWN-10 B7 letters in the wording order | RUN | The 4 B7 letters priced cap first (00124, 00151, 00158, 00170) are being re-priced; the payable-exact counts are final (470, 443). P76 | `results/b7_rescore_v3.json` | Done (N-B7-10) | AV3; lead |

**Counts.** 110 rows in the three tables above (the 77 examiner and addendum IDs, J as 8 rows by kind, O1c-1 to
O1c-3, the 7 other items and the 15 owner rows), each ID once. By status: Done 102, Done (closed by owner) 8. The six rows that waited on a placeholder (E3, I5, X7, OWN-4, O1c-1,
OWN-10) were completed by the lead on 28 Nov.

## 2. Paper changes

All edits are exact OLD → NEW text for the owner to apply to the report's source, ordered by report page and then by
position on the page. OLD is from the submitted PDF (pages 7 to 23); line-break hyphens are removed and "Rs." is
written "Rs. " where the PDF has a thin space. Each block names the findings it answers and the agent files it comes
from. **Merged** marks a block where two or more agents edited the same sentence; the merge note says what was taken
from whom. **Final assembly** marks a block changed after the owner's answers of 28 Nov: the owner's split by section
(Section 7.2 model accuracy and the manual check in the prompt's order, v2_wait, with the engine's current order, v3,
beside; the engine, the gate, Section 7.5 and the product in v3), the hand-check wording of `OWNER_NOTE_HANDCHECKS.md`,
Indian digit grouping, and the citation numbers after reference [1] is deleted (P106). Blocks P01 to P101 keep their
numbers; P102 to P106 are new. The edits of AV3 (AV3-1 to AV3-17), AREG, AMISC and RENC are in the blocks they
supersede (named in each block header).

**Numbering used in the new text (final, after [1] is deleted).** New references [23] Master Circular on Protection of
Policyholders' Interests 2024 and [24] Insurance Samadhan (RF's [24], [25]); [25] τ-bench, [26] self-consistency,
[27] chain-of-verification (RJ's [24] to [26]); [28] the June 2020 circular (AREG's [29]). Merge notes keep the
numbers the agents wrote. New body tables: Table 7.1b (cost and benefit). New appendices: Appendix A with Table A.1
(every model run on settlement; RP), Table A.2 (model identifiers and settings; RA's "Table A.1"), Table A.3 (gate on
structural errors) and Table A.4 (Table 7.1 against the other reference answers); Appendix B "Exploratory components";
Appendix C "Silent failures". New sections: 2.7 and 7.7; old 7.7 becomes 7.8.

**Placeholders:** filled by the lead on 28 Nov (see the header).

### Report page 7 (Abstract, Section 1, Figure 1.1)

**P01 · page 7, Abstract, third paragraph · H4, G2, B1, B4, A1, A3, J-pat, J-term · RC (H4a), RB, RP, RJ (E02, E03), AV3 (AV3-13), AMISC · merged; final assembly**
OLD: On 300 synthetic claims, the best language-model configuration reached 99.0% exact-match agreement with the engine-defined reference. The gate flagged all 704 injected underpayment perturbations and raised no false alarm on 4,000 correct-claim controls, whereas language-model judges either missed every error or rejected correct answers.
NEW: The engine and the gate were evaluated on synthetic claims. Both authors worked 40 test claims independently and by hand, then adjudicated their differences. In the rule order their sheets stated, the engine agreed with them within Rs 1 on all 40 when waiting-period disease lists are matched by disease group; in the engine's current order, which applies the deductible and the co-payment before the sum-insured cap, it agreed on 37, and the other three differ only by that order. The engine makes no API call and takes under 1 ms per claim. On claims sharing one policy template, the gate flagged all 704 injected underpayments and no correct payout among 4,000 further claims. On 300 claims with varied policies, its detection of 21 structural error types ranged from 0% to 100%. On settlements drafted by two language models, it flagged 84 of 105 incorrect drafts and none of 95 correct ones. Chain-of-verification flagged 82% to 87% of incorrect drafts but also 22% to 34% of correct ones, and a Haiku 4.5 judge flagged almost none. As a baseline, language models were also asked to compute the payable amount, with a prompt that stated the sum-insured cap first. On 300 test claims, scored in that order, the four highest-scoring configurations (Fable 5.2 with three prompting methods and Opus 5.5 with PAL) agreed with the reference on 98.0% to 99.7% of claims, at Rs 1.28 to Rs 3.72 per claim, and paired tests did not separate them. In the engine's current order they agreed on 92.0% to 93.7%; the difference comes from the 18 claims where the order changes the answer.
Merge note: RC's H4a is the base, with RB's gate clause and RP's last clause. Final assembly (28 Nov): the owner's split by section (model accuracy and the manual check lead with the rule order the models and the authors were given, v2_wait; the engine's current order, v3, beside); the hand-check wording of `OWNER_NOTE_HANDCHECKS.md`; the gate and Section 7.5 figures on v3 (AV3-13; `results/b4_rescore_v3.json`: 40/55 + 44/50 = 84/105, 0/95; CoVe detection 87.3% and 82.0%, false alarms 22.2% and 34.0%); 21 structural error types (T21 added, `results/gate_error_types_v3.json`). RJ's E02 and E03 are superseded. The sentence "These results measure agreement with a synthetic reference..." that follows stays.

**P02 · page 7, Abstract, last sentence · J-pat ("X, not Y") · RJ (E01)**
OLD: Bima Sahayak is therefore positioned as decision support for policyholders, not as an autonomous claim adjudicator.
NEW: Bima Sahayak is intended as decision support for policyholders; the claim decision remains with the insurer.

**P03 · page 7, Figure 1.1, the sentence before it, and reference [1] · I4, J-num · AMISC (supersedes RJ's E04), AFIG · final assembly**
OLD: Figure 1.1 summarises the scale of the issue in 2024-25, based on the IRDAI and Insurance Ombudsman annual reports [1, 2].
NEW: Figure 1.1 summarises health-insurance complaints to the Insurance Ombudsman in 2024-25, from the annual report of the Council for Insurance Ombudsmen [1].
OLD (figure, four boxes): 3.26 crore health claims handled | 8% rejected outright | 53,184 complaints to the Ombudsman | 71% complaints decided for the policyholder
NEW (figure): one box, "32,655 health-insurance complaints received by the Insurance Ombudsmen, 2024-25" (`docs/paper/end_sem/figures/fig_1_1_health_complaints.pdf`; value and page in `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json`).
OLD (caption): Figure 1.1: Health insurance claims and Ombudsman complaints in India, 2024-25.
NEW (caption): Figure 1.1: Health-insurance complaints to the Insurance Ombudsman in India, 2024-25 (Council for Insurance Ombudsmen, Annual Report 2024-25, Statement H2, p. 40). All lines of insurance together, 53,102 complaints were received (Statement L1G1H1, p. 34).
OLD (references): [1] Insurance Regulatory and Development Authority of India: Annual Report 2024-25.
NEW (references): delete [1]; it is cited only here. Every later reference number falls by one (P106).
Note: the owner chose the health figure (32,655, p. 40); 3.26 crore, 8%, 53,184 and 71% were dropped because no document on disk has them (AMISC searched all 98 OCR'd pages of the CIO report and 7,505 documents, 28 Nov). Figure drawn by `scripts/make_report_figures.py` (AFIG). RJ's "32.6 million" is withdrawn with the box. If more than one box is wanted, Statement H2's total row also prints 29,156 complaints disposed of, 6,129 awards for the complainant and 4,898 awards for the insurer.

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
The encoded rules draw on the Insurance Ombudsman Rules, 2017 [21] and the IRDAI Master Circular on Health Insurance Business [22].
Merge note: RF's structure (the two contamination sentences move to Appendix B, item 5; P71). RJ's heading (E14; RF had "2.6 Regulation", but the section also states the research gap) and RJ's "encoded rules" with citations in order (E16) are applied on top. RJ's E15 rewrite of the moved sentences is folded into Appendix B item 5.

**P15 · page 9, Section 2.6, last sentence · H5, J-pat · RF (H5), RJ (E17) · merged (identical NEW)**
OLD: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements; this describes our search, not proof that none exists.
NEW: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements.

**P16 · page 9, new subsection after 2.6 · I2 · RF**
INSERT after: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements
NEW: 2.7 Existing Routes for Policyholders in India
A policyholder can complain to the insurer or register the complaint on IRDAI's Bima Bharosa portal, with which insurers must integrate their own grievance systems and on which the complainant can track the complaint; an unresolved complaint can then go to the Insurance Ombudsman [23, p. 135]. Private claim-assistance services also exist. Insurance Samadhan, for example, represents a policyholder before the insurer's grievance officer, Bima Bharosa, the Ombudsman or a consumer court, for a registration fee and a success fee of 20% of the amount received plus GST [24]. Both routes act on a complaint after the insurer has decided. Their public descriptions do not say that they recompute the settlement from the policy wording and the itemised bill. Bima Sahayak addresses that step: it gives the policyholder a clause-linked computation and a check of the insurer's figure, which can then support a grievance or an appeal.
References to add: [23] Insurance Regulatory and Development Authority of India: Master Circular on Protection of Policyholders' Interests, 2024, Ref. IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 September 2024. [24] Insurance Samadhan: home page, https://www.insurancesamadhan.com/ (accessed 28 November 2026).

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

**P30 · page 13, Section 5.3, paragraph 1 · D1 · RD, AV3 · final assembly**
OLD: It applies eight stages in the order a third-party administrator uses (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause.
NEW: It applies eight stages in a fixed order (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause. No IRDAI document we hold prescribes this order; it follows the policy wordings that state one (see below).
Merge note: RD's text; Final assembly (28 Nov): "so it is a modelling choice" replaced by the source of the order now that the wording order is the engine's default for every policy (owner, `OWNER_ANSWERS_28NOV.md` §5 item 1).

**P31 · page 13, Figure 5.2 (box 2 and caption) · D5, J-pat · RD (D5), RJ (E26)**
OLD (figure label): (145)
NEW (figure label): (Annexure I)
OLD: The eight engine stages in fixed order. Order matters because the deductions do not commute.
NEW: The eight engine stages in fixed order.
Note: the non-commuting point is kept once, in the 5.3 text (P34).

**P32 · page 13, Table 5.2, row 2 · D5 · RD**
OLD (table cell): Removes bill lines on IRDAI's list of 145 items an insurer may not pay
NEW (table cell): Removes bill lines on IRDAI's Annexure I: optional items the policy does not cover (List I) and items subsumed into room, procedure or treatment charges (Lists II to IV); ambulance beyond the policy's own benefit

**P33 · page 13, Figure 5.2 (boxes 6 to 8) and Table 5.2 (rows 4 and 6 to 8) · D1, D2 · AV3 (AV3-2), AREG · supersedes P33; final assembly**
OLD (figure labels): 6 Sum- insured cap (+ bonus) 7 Deductible 8 Co-payment
NEW (figure labels): 6 Deductible 7 Co-payment 8 Sum-insured cap (+ bonus) (as drawn in `docs/paper/end_sem/figures/fig_5_2_engine_stages.pdf`)
OLD (table cell, row 4): Scales associated charges by the ratio of entitled to charged room rent, except exempt heads; warns when the policy does not name them
NEW (table cell, row 4): Scales associated charges by the ratio of entitled to charged room rent, except exempt heads and the ICU charge; warns, citing IRDAI's 2020 norm, when the policy does not name the exempt heads or is silent on ICU stays
OLD (table row 6): 6 Sum-insured cap Sum insured plus bonus
NEW (table row 6): 6 Deductible | Taken from the admissible amount (over the policy year for a super top-up)
OLD (table row 7): 7 Deductible Applied before co-payment
NEW (table row 7): 7 Co-payment | Applied to what remains
OLD (table row 8): 8 Co-payment Applied to what remains
NEW (table row 8): 8 Sum-insured cap | Sum insured plus bonus, less earlier use this policy year
Merge note: AV3-2 (the wording order is the engine's default for every policy, owner §5 item 1) and AREG's row 4 (clause 7 of the June 2020 circular). RD's top-up note in the old P33 is no longer needed.

**P34 · page 13, Section 5.3, paragraph after Table 5.2 · D1, D2, X13, J-pat · RD, RA (X13), RJ (E27), AV3 (AV3-1), AREG · supersedes P34; final assembly**
OLD: Order matters: applying co-payment before the sum-insured cap, or the deductible after co-payment, moves the answer by thousands of rupees. The order is therefore stated once and tested. It is still a modelling choice. Of 38 policies that force proportionate deduction, 29 (76%) never say which charges it spares, so the engine warns instead of guessing. All findings are outputs of the applied rule set, not a general statement of insurance practice.
NEW: Order matters because the deductions do not commute, so the order is stated once and tested. The engine applies the deductible and then the co-payment to the admissible amount and caps the result at the balance sum insured. This is the order the policy wordings state: all 30 assessment-order clauses we could read (Care and Niva Bupa wordings) apply the deductible before the claim is deducted from the sum insured, and 28 apply the co-payment first as well. A super top-up's deductible is counted over the policy year. The engine's first version capped the claim before the deductible and the co-payment. The language models in Section 7.2 and the authors' manual verification were given that earlier order, so Section 7.2 reports their agreement in both orders. On the 300 test claims the two orders give different reference answers for 18 claims, each higher in the wording order, by Rs 3,900 to Rs 1,00,000. When a policy record does not list the heads that a proportionate deduction spares, the engine spares pharmacy, consumables, implants and ambulance, and warns. The warning quotes IRDAI's June 2020 norm, under which pharmacy and consumables, implants and medical devices, and diagnostics may not be part of the associated medical expenses (clause 4, p. 1 [28]), and states what the claim would pay with diagnostics spared as well. The norm covers products filed from 1 October 2020 and renewals from 1 April 2021 (clause 8, p. 2). We keep the default because the 2024 Master Circular lists the norm as superseded, the 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only. Where a policy wording carries the 2020 definition, the parser reads the spared heads from it (20 of the 130 parsed documents, 18 of the 110 standalone products). The norm also forbids a proportionate deduction for ICU charges (clause 7, p. 1). The engine never scales the ICU charge itself. For an ICU stay above the ICU limit it scales the other associated charges, as the 2020 standard product does, unless the wording says that proportionate deduction does not apply to ICU charges (5 documents); it then warns and states the amount without the deduction. A disease named in a waiting-period list or a sub-limit is matched to the diagnosis by a fixed table of 34 ICD-10 (WHO 2019) disease groups, each term cited to its code. The literal word also still matches. All results in this report describe the applied rule set (Section 3).
Merge note: AV3-1 replaces RD's D1 sentences (owner §5 item 1: wording order for every policy; `results/b3_rekey_order.json`), with one sentence added for the owner's split (Section 7.2 and the manual check reported in both orders). AREG's D2 and clause-7 sentences replace RD's D2 sentences (`results/review_areg.json`); the owner decided not to apply clause 7 to records silent on ICU stays, so the warning stays. RA's X13 sentences and RJ's E27 last sentence are kept.

### Report pages 13 and 14 (Sections 5.4 to 5.7)

**P35 · pages 13-14, Section 5.4, Eq. 3 description · B2, B1, H6, D1 · RB, AV3 · final assembly**
OLD: and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and D_hi the sum of all deductions it could apply, each at its maximum, so the bound needs no model call. The first version checked only the upper bound and therefore caught no underpayment; the revised gate bounds the deduction from both sides.
NEW: and otherwise flags it for review (Figure 5.3). The deductions do not commute, so both bounds follow the engine's stage order. Let N be the non-payable items, E the room-rent excess (on the ICU charge for an ICU stay), A the sum insured still available, d the deductible, c the co-payment rate that applies to the claim and c_max the policy's co-payment rate whatever its condition. The upper end applies only the deductions the policy makes certain:
B − D_lo = min((1 − c) · max(B − N − E − d, 0), A). (3a)
The lower end sets each uncertain deduction to its largest effect. The proportionate deduction R is taken on every associated charge the policy does not exempt, and is assumed to apply unless the policy says it does not; the smallest sub-limit in the policy, S_min, is assumed to bind whatever the diagnosis; and a conditional co-payment is assumed to apply:
B − D_hi = min((1 − c_max) · max(min(B − N − E − R, S_min) − d, 0), A). (3b)
Each end is widened by Rs 0.50 for rounding, and no model call is needed. When the policy fixes all of these choices, B − D_hi equals the engine's payout, so any underpayment is flagged while an overpayment is flagged only above B − D_lo. This asymmetry is intended: for a policyholder, underpayment is the error that matters.
Note: RB's equations, written in the engine's current order (`src/bima/eval/gate.py`, `_late` with `wording_first`, since AV3's `d7078db`). In the earlier cap-first order the outer form is (1 − c) · max(min(·, A) − d, 0); the gate study of Section 7.4 gives the same counts in both orders (`results/gate_interval_position_v3.json`).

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

**P40 · page 14, Section 5.6 · O1c (text), F1, F2 · RF, RENC, RSLM · final assembly**
OLD: The prototype also contains an entailment encoder that judges whether an award passage supports a stated denial ground, a LightGBM model for exploratory appeal-outcome prediction, and a clause classifier with six operational labels (clear, vague, optional, undefined term, conflicting, hidden limitation). These are secondary components; their outputs are not legal checks or individual advice. Precedent retrieval combines BM25 with BGE-M3 using reciprocal rank fusion.
NEW: The prototype also contains three trained models, all outside the settlement path. An entailment classifier judges whether an award passage upholds, rejects or does not mention a stated denial ground. We fine-tuned five encoders for it: bert-base, Legal-BERT [12], InLegalBERT [13], InLegalBERT with an intermediate ContractNLI stage [10], and ModernBERT-large [15], and compared them with prompted language models. Four of these encoders (bert-base, Legal-BERT, InLegalBERT and ModernBERT), each with and without the ContractNLI stage, were also compared on life-insurance awards. An appeal-outcome model was compared across a majority baseline, logistic regression, LightGBM [16] on award metadata, and LightGBM with TF-IDF text features. A clause classifier (ModernBERT-large, with InLegalBERT as a second encoder) marks a policy clause as ambiguous, discretionary, using an undefined term, conflicting or hiding a limitation; it is fine-tuned on labels where two language models agreed. InLegalBERT and Legal-BERT, fine-tuned with the same recipe, scored lower on the human test set (Appendix B). The demo ships the InLegalBERT entailment model, LightGBM on metadata with isotonic calibration, and the clause classifier's precomputed flags, all of which run on a CPU. Precedent retrieval in the demo uses BM25 over 1,356 health awards; a dense retriever (BGE-M3 [17]) and a reciprocal-rank-fusion hybrid [18] were evaluated and not adopted (Appendix B). Small open language models (Qwen2.5-0.5B, Qwen2.5-3B and SmolLM3-3B-Base) were used for the contamination tests, and three open instruction-tuned models (Qwen2.5-7B-Instruct, Mistral-7B-Instruct-v0.3 and Phi-3.5-mini) were run locally on the settlement task (Section 7.2). The outputs of these models are not legal checks or individual advice.
Merge note: RF's text; Final assembly (28 Nov): the two placeholders filled from `reports/review/RENC.md` (`results/b6_legal_encoders.json`) and `reports/review/RSLM.md` (`results/b3_local_slm.json`).

**P41 · page 14, Section 5.7 · H13, F6, F2, J-term · RF (H13, F6, F2), RJ (E32) · merged**
OLD: The engine and checks are exposed through an offline laptop demonstration (React front end, Python router) that needs no internet connection, API keys or GPU. The built features are: reading a policy and the user's schedule, a pre-admission cost estimate using the PMJAY and CGHS schedules, a bill audit with proportionate deduction and exclusions, a claim reader and writer that fills the IRDAI claim form only from known data, appeal letters up to the Insurance Ombudsman with every amount taken from the engine, clause-clarity scores, a question-and-answer assistant in English, Hindi and Hinglish, and a porting advisor that only advises.
NEW: The engine and checks are exposed through a laptop demonstration (React front end, Python router). In its default offline mode it needs no internet connection, API key or GPU. Offline, a bill is read from typed text or a PDF text layer by rules, a photographed bill by local OCR and rules, and a question is answered by a template that places tool results into fixed English or Hindi sentences; no language model runs offline. With API keys, a vision model reads bill images, a language model phrases replies under the fact lock, and a speech service handles voice. Evaluated features: policy reading, the bill audit and claim reader, and appeal letters (Section 7.6); a pre-admission cost estimate from the PMJAY and CGHS schedules (30 of 30 synthetic users agreed with an independent calculator, and 30 of 30 manually verified cases agreed within Rs 1); and the question-and-answer assistant in English, Hindi and Hinglish (Section 7.7). Clause flags are shown only as "possible", because no flag reached the pre-specified precision (Appendix B). Built but not evaluated: the claim-form filler, which fills the IRDAI claim form only from known data; the porting advisor, which reports dates and waiting periods and makes no recommendation; and a rule-based clarity score for each policy.
Merge note: RF's text; RJ's E32 ("porting advisor that only advises") is superseded by RF's description.

### Report page 15 (Section 6, Figure 6.1, 6.1, 7.1)

**P42 · page 15, Section 6 · J-term, J-cur, J-pat, J-cite, E9 · RJ (E33)**
OLD: The primary metric is exact-match agreement with the engine-defined reference payout, where exact means within Rs. 1. This tests whether a system reproduces the applied calculation, not whether it agrees with an independent adjudicator.
NEW: The primary metric is agreement within Rs 1 with the engine-computed reference payout. It measures implementation agreement as defined in Section 3. For repeated runs we also report pass^3, the fraction of claims answered correctly in all three independent runs (the pass^k measure of Yao et al. [25]).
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
NEW: Figure 7.1 traces a worked example claim (billed Rs 2,61,000) through the engine.

**P47 · page 15, Section 7.1 · J-cur, J-num · RJ (E38)**
OLD: remove Rs. 4,500, 20,000, 71,750 and 16,475, leaving Rs. 1,48,275.
NEW: remove Rs 4,500, 20,000, 71,750 and 16,475, leaving Rs 1,48,275.

**P48 · page 15, Section 7.1 · J-cur, J-term ("visible penalty") · RJ (E39)**
OLD: A room Rs. 5,000 a day above its cap for four days costs Rs. 20,000 directly but triggers Rs. 71,750 of proportionate deduction, 3.6 times the visible penalty.
NEW: A room Rs 5,000 a day above its cap for four days costs Rs 20,000 in room-rent excess and triggers Rs 71,750 of proportionate deduction, 3.6 times the room-rent excess.

**P49 · page 15, Section 7.1 · D3, J-cur, J-term · RD (D3), AREG (supersedes RD's NEW), RJ (E40, E37 term) · final assembly**
OLD: In the eligible room the same policy pays Rs. 2,12,850 (Figure 7.2).
NEW: In the eligible room, with every other charge unchanged, the same policy pays Rs 2,12,850 (Figure 7.2). The Rs 71,750 assumes that the hospital bills associated services by room category. IRDAI's June 2020 norm does not allow a proportionate deduction where the hospital does not follow such differential billing (clause 6, p. 1 [28]), and 17 of the 110 standalone products repeat this in their own wording. The engine takes the hospital's practice as an input (yes, no or unknown; unknown keeps the deduction and states the amount at stake), and with "no" the worked example claim pays Rs 2,12,850. The gate's interval, Rs 1,48,274.50 to Rs 2,12,850.50, covers both answers.
Merge note: AREG's text (the circular is held, so clause 6 is cited directly); Indian grouping (owner, 28 Nov). Unchanged by the wording order: the sum-insured cap does not bind on this claim.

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
NEW: Figure 7.2: Who pays for the same treatment in an eligible room and in a more expensive room (policyholder share = billed − payable). The eligible-room bar keeps every associated charge as billed in the expensive room. If the hospital also bills doctor, operation theatre, investigation and nursing charges at the room ratio of 0.5, the eligible-room bill is Rs 169,250, the insurer pays Rs 1,48,275 in both rooms, and the policyholder pays Rs 20,975 in the eligible room.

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

**P57 · page 17, Section 7.2, test-set paragraph · A4, G1, G2, O1a, C4, E4, X6, X13, E9, D1, J-term · RA, RP, RJ (E49, E50), AV3 (AV3-4, adapted), AMISC · merged; final assembly**
OLD: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). The best configuration reached 99.0% exact match. A post-hoc audit marked 11 of the 300 answer keys as generator wording defects; without them Fable 5.2 and Opus 5.5 both score 100.0%, but because the audit came after the check the unadjusted score stays primary.
NEW: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). Each model received the policy and the claim as a short text sheet, with the policy terms, the claim facts and the itemised bill, in which non-payable lines were already marked. A system prompt listed the deduction order, with the sum-insured cap before the deductible and the co-payment. The engine received the same facts as typed fields. The task therefore measures reading a fixed-format sheet, applying the stated rules in order and doing the arithmetic. Extraction from policy wording and the identification of non-payable items are evaluated separately (Section 7.6). The reference answers were first computed with a literal keyword match of the specified-disease list (Appendix Table A.4). We later matched that list by cited ICD-10 disease group, which moves five test claims to repudiation, and made the engine apply the deductible and the co-payment before the sum-insured cap (Section 5.3), which raises the reference answer for 18 test claims. On those 18 claims almost every stored answer followed the order the prompt gave (944 of the 1,080 answers on such claims across all runs and sets; 6 gave the current reference). Table 7.1 therefore leads with the reference in the prompt's order, with the medical match, and gives the current order beside it, with the agreement on the 282 claims where the order makes no difference. In the prompt's order Fable 5.2 agreed with the reference on 99.7% of claims with direct answers [98.1, 99.9], on 99.3% with chain-of-thought and on 99.3% with PAL, and Opus 5.5 on 98.0% with PAL [95.7, 99.1]. In the current order the same configurations score 93.7% [90.3, 95.9], 93.3%, 93.3% and 92.0% [88.4, 94.6]; on the 282 claims both orders give 99.6%, 99.3%, 99.3% and 97.9%. Paired McNemar tests between models within each method (55 comparisons, Benjamini–Hochberg correction) were significant for 48 pairs in either order. They do not separate Fable 5.2 from Opus 5.5 with PAL (+1.3 points, adjusted p = 0.13) or with chain-of-thought (+2.0 points, adjusted p = 0.08), and Fable 5.2's three methods do not differ from one another (adjusted p = 1.0 for each pair). With direct answers Fable 5.2 is ahead of Opus 5.5 (+4.0 points, adjusted p < 0.001). With PAL, Opus 5.5 answered all 100 hard claims correctly in all three independent runs (pass^3, the fraction of claims answered correctly in all three independent runs: 100% [96.3, 100.0]; 86% [77.9, 91.5] in the current order). A post hoc audit found errors in the generated claim descriptions of 11 test claims, where the sheet left the engine's rule unstated or open to another reading. In 8 of them the sheet listed "calculus" and the diagnosis was cholelithiasis. In the other 3 the engine lifted a waiting period for an accident, which the sheet did not state. Without these claims (keyword match, post hoc), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL, and Opus 5.5 scores 99.0% [97.0, 99.7] with PAL. The unadjusted scores stay primary. Another 36 test claims carry an ambulance line that the frozen reference pays and the later ambulance rule would not (Section 4.3). Without them, Fable 5.2 (all three methods) and Opus 5.5 with PAL each score 100.0% [98.6, 100.0] in the prompt's order and 93.2% [89.5, 95.6] in the current order. On the 100-claim stress set, which has at least four interacting rules per claim and was run on Haiku 4.5, Sonnet 5.5 and Opus 5.5 only, no configuration reached 100%. The highest was Sonnet 5.5 with chain-of-thought, at 99% [94.6, 99.8] in the prompt's order (79% [70.0, 85.8] in the current order, where Sonnet 5.5 with direct answers ties). Fable 5.2 was not run with structured JSON, because the API account had no credit left (Appendix Table A.1).
Merge note: RA's text (input, audit, ambulance, stress) with RP's content (Fable 5.2 chain-of-thought arm, the 55-pair family, pass^3 definition). Final assembly (28 Nov): the owner's split: Section 7.2's model accuracy leads with v2_wait (the rules the models were given) and gives v3 beside it with the 282-claim figure (AV3-4 assumed v3 main and is adapted); the keyword-match figures move to Table A.4. Sources: `results/b3_review_grid.json`, `results/b3_review_grid_v3.json` (`grid`, `grid_unmoved`, `mcnemar_extended_family`: 48 / 48 / 48), `results/b3_rescore_v3.json` (`answers_on_order_moved_claims`, pass^3, stress), `results/b3_analysis.json` → `test_excl`. AMISC's "no API credit".

**P58 · page 17, Section 7.2, manual-verification sentence · A1, A3, X3, J-term · RA, RJ (E51), S1, AMISC, AV3 (AV3-5, adapted) · merged; final assembly**
OLD: In addition, 40 test claims were worked by hand without a model and the engine matched all 40 within Rs. 1 [91.2, 100.0], though with a single reader.
NEW: Both authors also worked 40 stratified test claims independently and by hand, without model assistance, from the same sheets the models received and without the engine's answers, and then adjudicated their differences. Their submitted figures agreed with each other on all 40 claims. Both read a waiting-period disease list as naming diseases: a diagnosis of cholelithiasis (gallstones) falls under "calculus". The sheets stated the rules in the order the models' prompt gave, with the sum-insured cap first. In that order, with the medical match, the engine agreed within Rs 1 with the adjudicated answer on 40 of 40 claims [91.2, 100.0], whether or not sub-limits are also matched medically; with the keyword match it agreed on 39 of 40 [87.1, 99.6], the difference being claim 00093. In the engine's current order it agreed on 37 of 40 [80.1, 97.4]: the three differences (claims 00345, 00817 and 00847) are claims where the order changes the answer, and both authors followed the sheet. The authors set the rules the engine follows, so this verification checks the arithmetic and the implementation of those rules, not whether the rules match insurer practice.
Merge note: Final assembly (28 Nov): the wording of `OWNER_NOTE_HANDCHECKS.md` ("both authors worked the items independently and by hand, then adjudicated their differences"; the one limitation kept is rule design; the disease reading is settled). The owner's split puts the manual check on v2_wait (the kit printed the cap-first order) with v3 beside (AV3-5 adapted). Sources: `results/b3_handcalc.json` (v2_wait, v2_both 40/40; v1 39/40), `results/b3_handcalc_v3.json` (37/40).

**P59 · page 17, Table 7.1 (replace the table and caption) · G2, O1a, C4, X13, E9, J-term · RP, RA, RJ (E52), AV3 (AV3-6, adapted), AMISC · merged; final assembly**
OLD (table): Configuration or finding Reported result Fable 5.2, PAL 99.0% [97.1, 99.7] Opus 5.5, PAL 98.3% Opus 5.5, PAL, pass3 on hard claims 99.0% Both, PAL, 11 flagged keys excluded (post hoc) 100.0% Sonnet 5.5, direct, low / medium effort 78.3% / 73.3% Haiku 4.5, direct 8.0% [5.4, 11.6]
OLD (caption): Table 7.1: Model-ladder results on the 300-claim stratified test set.
NEW (table): columns Model | Method | Agreement, prompt's order [95% CI] | Catastrophic | MAE (Rs) | Agreement, current order [95% CI] | Agreement on the 282 claims the order does not move | Cost per claim (US$). Rows:
Fable 5.2 | direct | 99.7% [98.1, 99.9] | 1 | 506 | 93.7% [90.3, 95.9] | 281 of 282 | 0.0136
Fable 5.2 | chain-of-thought | 99.3% [97.6, 99.8] | 2 | 560 | 93.3% [89.9, 95.6] | 280 of 282 | 0.0346
Fable 5.2 | structured JSON | not run (no API credit) | | | | | 
Fable 5.2 | PAL | 99.3% [97.6, 99.8] | 2 | 905 | 93.3% [89.9, 95.6] | 280 of 282 | 0.0395
Opus 5.5 | direct | 95.7% [92.7, 97.5] | 8 | 3,697 | 89.7% [85.7, 92.6] | 269 of 282 | 0.0063
Opus 5.5 | chain-of-thought | 97.3% [94.8, 98.6] | 3 | 1,769 | 91.3% [87.6, 94.0] | 274 of 282 | 0.0173
Opus 5.5 | structured JSON | 96.0% [93.1, 97.7] | 5 | 2,447 | 90.0% [86.1, 92.9] | 270 of 282 | 0.0149
Opus 5.5 | PAL | 98.0% [95.7, 99.1] | 3 | 1,889 | 92.0% [88.4, 94.6] | 276 of 282 | 0.0153
Sonnet 5.5 | direct | 97.7% [95.3, 98.9] | 5 | 1,385 | 91.7% [88.0, 94.3] | 275 of 282 | 0.0044
Sonnet 5.5 | chain-of-thought | 97.7% [95.3, 98.9] | 5 | 1,457 | 91.7% [88.0, 94.3] | 275 of 282 | 0.0091
Sonnet 5.5 | structured JSON | 97.7% [95.3, 98.9] | 7 | 3,043 | 91.7% [88.0, 94.3] | 275 of 282 | 0.0082
Sonnet 5.5 | PAL | 92.7% [89.1, 95.1] | 12 | 2,514 | 86.7% [82.3, 90.0] | 260 of 282 | 0.0067
Sonnet 4.6 | direct | 79.7% [74.8, 83.8] | 27 | 5,052 | 73.7% [68.4, 78.3] | 221 of 282 | 0.0057
Sonnet 4.6 | chain-of-thought | 77.0% [71.9, 81.4] | 30 | 7,334 | 71.0% [65.6, 75.8] | 213 of 282 | 0.0116
Sonnet 4.6 | structured JSON | 85.7% [81.2, 89.2] | 16 | 7,749 | 79.7% [74.8, 83.8] | 239 of 282 | 0.0078
Sonnet 4.6 | PAL | 74.0% [68.8, 78.6] | 47 | 6,148 | 69.0% [63.5, 74.0] | 207 of 282 | 0.0117
Haiku 5.5 | direct | 64.3% [58.8, 69.5] | 43 | 8,678 | 58.3% [52.7, 63.8] | 175 of 282 | 0.0004
Haiku 5.5 | chain-of-thought | 58.0% [52.3, 63.4] | 50 | 9,852 | 52.0% [46.4, 57.6] | 156 of 282 | 0.0007
Haiku 5.5 | structured JSON | 75.0% [69.8, 79.6] | 42 | 11,815 | 69.3% [63.9, 74.3] | 208 of 282 | 0.0006
Haiku 5.5 | PAL | 61.0% [55.4, 66.3] | 54 | 10,901 | 55.3% [49.7, 60.9] | 166 of 282 | 0.0008
Haiku 4.5 | direct | 8.0% [5.4, 11.6] | 196 | 61,617 | 8.0% [5.4, 11.6] | 23 of 282 | 0.0006
Haiku 4.5 | chain-of-thought | 68.7% [63.2, 73.7] | 54 | 13,724 | 63.0% [57.4, 68.3] | 189 of 282 | 0.0025
Haiku 4.5 | structured JSON | 16.7% [12.9, 21.3] | 183 | 45,529 | 16.3% [12.6, 20.9] | 49 of 282 | 0.0027
Haiku 4.5 | PAL | 70.0% [64.6, 74.9] | 51 | 17,281 | 64.0% [58.4, 69.2] | 192 of 282 | 0.0036
Sonnet 5.5 | direct, low effort | 77.3% [72.3, 81.7] | 29 | 5,276 | 71.3% [66.0, 76.2] | 214 of 282 | 0.0041
Sonnet 5.5 | direct, medium effort | 72.7% [67.4, 77.4] | 40 | 6,282 | 66.7% [61.2, 71.8] | 200 of 282 | 0.0042
NEW (caption): Table 7.1: Agreement within Rs 1 with the reference answers on the 300-claim stratified test set, by model and method (one run, default effort unless stated). The models' prompt stated the rules with the sum-insured cap before the deductible and the co-payment, so the first agreement column uses reference answers in that order, which is what the models were asked to apply; the specified-disease list is matched by cited ICD-10 disease group. The engine now applies the deductible and the co-payment first (Section 5.3). The "current order" column scores the same answers against that reference, which differs on 18 claims, and the last agreement column gives the 282 claims where the two orders agree (the count is the same in both). Catastrophic (prompt's order): more than 10% off the reference, or no parseable answer. Cost per claim: run cost divided by 300 at the Message Batches price. Fable 5.2 chain-of-thought was run on 28 November 2026 with the same prompts and settings as the other arms; Fable 5.2 with structured JSON was not run because the API account had no credit left. Appendix Table A.4 gives the original keyword-match reference answers and the readings with sub-limits also matched medically.
Merge note: Final assembly (28 Nov): rows generated from `results/b3_review_grid_v3.json` (`grid.v2_wait`, `grid.v3`, `grid_unmoved.v3`; the script checked that `grid_unmoved.v2_wait` gives the same counts) and the effort rows from `results/review_b3_stats.json` and `results/review_b3_stats_v3.json` (214 and 200 of 282 as AV3 recounted). This supersedes RP's 24-row table with keyword and medical columns (the keyword column moves to Table A.4, P104) and AV3-6 (which led with v3). The old row "Both, PAL, 11 flagged keys excluded (post hoc) 100.0%" stays dropped (Opus 5.5 is 99.0%, N-RA-4).

### Report page 18 (Figure 7.4, Sections 7.2 to 7.4)

**P60 · page 18, Figure 7.4 · G2, O1a, J-term · RA, RP, RJ (E53), AFIG, AV3 (AV3-7, adapted) · merged; final assembly**
OLD (figure bars): Fable 5.2, PAL 99.0% Opus 5.5, PAL 98.3% Opus 5.5, PAL, pass^3 on hard claims 99.0% Both PAL, 11 keys excluded (post hoc) 100.0% Sonnet 5.5, direct, low effort 78.3% Sonnet 5.5, direct, medium effort 73.3% Haiku 4.5, direct 8.0%
NEW (figure): `docs/paper/end_sem/figures/fig_7_4_test_set_grid.pdf`, drawn by `scripts/make_report_figures.py` (default `--keys v2_wait --beside v3`): (a) every model and method at default effort, bars in the prompt's order with Wilson 95% intervals, a marker and a bracketed value for the current order, and "not run" for Fable 5.2 structured JSON; (b) direct answers at each reasoning effort (Opus 5.5, Sonnet 5.5, Haiku 5.5), drawn the same way. The "Both PAL, 11 keys excluded" bar and the pass^3 bar are dropped.
OLD (figure axis): Exact match on 300 stratified claims (%)
NEW (figure axis): Agreement within Rs 1 on 300 stratified claims (%)
OLD: Figure 7.4: Exact-match agreement with the engine reference on the 300-claim test set.
NEW: Figure 7.4: Agreement within Rs 1 with the reference answers on the 300-claim test set, with Wilson 95% intervals. Bars: reference answers in the rule order the models' prompt stated (sum-insured cap first; medical match), which is what the models were asked to apply. Markers and bracketed values: the engine's current order (deductible and co-payment first), which changes the reference for 18 claims. (a) Every model and prompting method at default effort; Fable 5.2 was not run with structured JSON (no API credit). (b) Direct answers at each reasoning effort. Table 7.1 gives the 282 claims the order does not move, and Appendix Table A.4 the original keyword-match reference.
Merge note: Final assembly (28 Nov): the full grid replaces the eight bars (owner §4; AFIG), drawn on the owner's split with the new `--beside` option (`0d51d5f`, tests in `tests/test_make_report_figures.py`). README: `docs/paper/end_sem/figures/README.md`.

**P61 · page 18, Section 7.2, effort paragraph · G3, H9, J-term · RA (G3), RC (H9), AV3 (AV3-8, adapted) · merged; final assembly**
OLD: Reasoning effort mattered for Sonnet 5.5: direct answers fell to 73.3% at medium and 78.3% at low effort, where it used no thinking tokens. Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.
NEW: Reasoning effort mattered for Sonnet 5.5. At its default setting it answered 97.7% of claims correctly with direct answers. At low and medium effort it produced no thinking tokens and fell to 77.3% and 72.7% (in the current order 91.7% at default, 71.3% and 66.7%).¹ Both falls are significant (adjusted p < 0.001; McNemar, Benjamini–Hochberg over the seven effort comparisons, in either order). Low and medium effort do not differ after correction (31 against 17 discordant claims, adjusted p = 0.11). Opus 5.5 did not change with effort (95.7% to 97.3%, all adjusted p > 0.3).
Footnote ¹: At low effort Opus 5.5 and Haiku 5.5 still produced thinking tokens (65,777 and 2,85,505 over 300 claims). The effort setting of every run is listed in Table A.2.
Merge note: RA's G3 text with RC's H9 footnote. Final assembly (28 Nov): v2_wait leads, v3 in brackets (`results/review_b3_stats.json`, `results/review_b3_stats_v3.json` → `effort_direct`; low v. medium p_BH 0.106 in both); the keyword parentheticals move to Table A.4.

**P62 · page 18, end of Section 7.2: new paragraphs and Table 7.1b · C3, O1b, A1, A3 · RC, RP, AMISC, AV3 (AV3-9, adapted), RSLM · insert; final assembly**
INSERT after: Reasoning effort mattered for Sonnet 5.5
NEW (paragraph): Table 7.1b compares each configuration with the engine on the 300 test claims. Cost per claim is the run's API cost divided by 300, at Message Batches prices, which are half the standard per-token price. The engine runs locally and makes no API call. It took 0.08 ms per claim on a desktop CPU (median of 10 passes over the 300 claims), or 0.25 ms including parsing the policy specification and running the gate. Language-model latency was not measured on the test runs, because they were submitted through the asynchronous batch interface, which reports no time per request. The only per-call timings we hold come from a pilot on 3 other synthetic claims through the standard interface (22 October 2026, 6 requests in parallel): a median of 6.1 s per call for Haiku 4.5, 6.8 s for Haiku 5.5, 7.6 s for Sonnet 5.5 and 10.8 s for Opus 5.5 (12 calls each, all four methods); Fable 5.2 was not in the pilot. In the rule order the models were given, the four highest-scoring configurations (Fable 5.2 with direct answers, chain-of-thought and PAL, and Opus 5.5 with PAL) were 0.3 to 2.0 points below the engine; in the engine's current order they were 6.3 to 8.0 points below it, the extra gap coming from the 18 claims where the order changes the answer. They cost Rs 1.28 to Rs 3.72 per claim and made one to three catastrophic errors each in the prompt's order (10 to 12 in the current order). PAL changed agreement by +62.0 points for Haiku 4.5 and +2.3 points for Opus 5.5. It lowered agreement for Fable 5.2 (−0.3), Sonnet 5.5 (−5.0), Sonnet 4.6 (−5.7) and Haiku 5.5 (−3.3), and it cost 1.5 to 6.1 times as much per claim as direct answers; in the current order the changes are +56.0, +2.3, −0.3, −5.0, −4.7 and −3.0 points. The engine removes the arithmetic from the model at no API cost.
NEW (paragraph): Two further measures do not depend on the engine's own reference. Both authors worked 40 test claims independently and by hand, then adjudicated their differences. In the rule order their sheets stated, the engine agreed with the adjudicated answers within Rs 1 on 40 of 40 claims when disease lists are matched by disease group, also when sub-limits are matched the same way, and on 39 of 40 under the original keyword reading, where the authors read gallstones as falling under a "calculus" waiting period. In the engine's current order it agreed on 37 of 40; the three differences come from the order alone. When the gate screened LLM-drafted settlements (Section 7.5), it flagged 84 of 105 incorrect drafts and none of 95 correct ones.
NEW (table): Table 7.1b, columns: Configuration | Agreement, prompt's order / current order (%) | Gap to engine, prompt's order / current order (points) | Catastrophic errors, prompt's order / current order | MAE, prompt's order / current order (Rs) | Cost per claim (US$ / Rs) | Seconds per claim. Rows:
Engine | 100.0 / 100.0 | 0.0 / 0.0 | 0 / 0 | 0 / 0 | 0 / 0 | 0.00008 (0.00025 with parsing and gate)
Fable 5.2, direct | 99.7 / 93.7 | 0.3 / 6.3 | 1 / 10 | 506 / 2,195 | 0.0136 / 1.28 | not measured
Fable 5.2, chain-of-thought | 99.3 / 93.3 | 0.7 / 6.7 | 2 / 11 | 560 / 2,249 | 0.0346 / 3.25 | not measured
Fable 5.2, PAL | 99.3 / 93.3 | 0.7 / 6.7 | 2 / 11 | 905 / 2,594 | 0.0395 / 3.72 | not measured
Opus 5.5, PAL | 98.0 / 92.0 | 2.0 / 8.0 | 3 / 12 | 1,889 / 3,578 | 0.0153 / 1.44 | not measured
Sonnet 5.5, direct | 97.7 / 91.7 | 2.3 / 8.3 | 5 / 14 | 1,385 / 3,074 | 0.0044 / 0.41 | not measured
Haiku 5.5, structured JSON (highest for Haiku 5.5) | 75.0 / 69.3 | 25.0 / 30.7 | 42 / 50 | 11,815 / 13,504 | 0.0006 / 0.06 | not measured
Haiku 4.5, direct | 8.0 / 8.0 | 92.0 / 92.0 | 196 / 194 | 61,617 / 62,104 | 0.0006 / 0.06 | not measured
Qwen2.5-7B-Instruct, PAL (local, 4-bit) | 12.7 / 10.3 | 87.3 / 89.7 | 234 / not computed | 70,069 / not computed | 0 / 0 (no API call; electricity not measured) | 30.4
Qwen2.5-7B-Instruct, direct (local, 4-bit) | 3.3 / 3.3 | 96.7 / 96.7 | 249 / not computed | 69,870 / not computed | 0 / 0 (no API call; electricity not measured) | 1.2
NEW (caption): Table 7.1b: Agreement, errors and cost per configuration on the 300-claim synthetic test set (run 0, default effort; every API configuration is in Table 7.1). Agreement is within Rs 1 of the reference answers, first in the rule order the models' prompt stated (sum-insured cap first; medical match), then in the engine's current order (deductible and co-payment first), which changes the reference for 18 claims. The engine's 100% is agreement with its own reference, so the gap is a gap to the applied rule set, not to a correct settlement. A catastrophic error is an answer more than 10% from the reference, an unparsed answer, or a payment on a repudiated claim. MAE is the mean absolute error over parsed answers. Cost is the API cost per claim at Message Batches prices (half the standard price), converted at Rs 94.04 per US$ (ECB reference rate, 12 November 2026). Engine time is the median over 10 passes on one desktop CPU. Language-model latency was not measured on these runs (batch interface); pilot timings are in the text. The two local rows ran in batches of 8 on one 16 GB GPU shared with another job, so their seconds are upper values.
Merge note: RC's paragraph and table, updated from `results/cost_latency_per_claim.json` (RP's re-run, `c87c701`) and `results/cost_latency_per_claim_v3.json` (AV3). Final assembly (28 Nov): AMISC's latency sentences (`results/llm_latency_stored_runs.json`: medians 6.05, 6.75, 7.55, 10.8 s; "not recorded" → "not measured"); the owner's split (v2_wait first, v3 second, AV3-9 adapted); the hand-check wording of `OWNER_NOTE_HANDCHECKS.md`; the gate on drafts on v3 (84/105, 0/95, `results/b4_rescore_v3.json`); the two local rows from `results/b3_local_slm.json` (RSLM; v3 agreement for Qwen PAL 31/300 computed by RSLM inline from `keys_v3.json`, other v3 cells of the local models not computed).

**P63 · page 18, end of Section 7.2: award paragraph · A2 · RAW, AMISC · insert; final assembly**
INSERT after: Reasoning effort mattered for Sonnet 5.5
NEW: Because these reference answers come from the engine, we also ran it on real health Ombudsman awards. A seeded random sample of 80 awards was drawn under a pre-specified analysis plan committed before any award was read: 30 from all 3,254 health awards and 50 from the 581 whose text mentions a deduction. Each award was read and classified once, by a single annotator, a coding agent working under the authors' direction, which recorded a verbatim quote for every value; a script confirmed that every quote occurs in the award text. There was no second annotator, so no agreement figure exists for the classes. Only 11 awards stated enough to recompute the disputed deduction: 1 of the 30 corpus-wide awards (3.3% [0.6, 16.7]) and 10 of the 50 deduction awards (20.0% [11.2, 33.0]). Of the rest, 17 turned on a question of fact or medical judgement, 19 gave amounts without the rule, rates or bill heads, 13 rested on a rule the engine does not encode, chiefly reasonable and customary charges, 10 were procedural, settled or closed, 8 were corpus records that merge several awards, and 2 allowed only a waiting-period check. On the 11, the engine agreed within Rs 1 with the insurer's figure in 5 (45.5% [21.3, 72.0]) and with the Ombudsman's figure in 5 (45.5% [21.3, 72.0]); the insurer and the Ombudsman agreed in 4. The disagreements came from inputs the awards do not state, Ombudsman discretion such as ex gratia payments, engine rules that differ from the clause as applied, a later policy version in the library, and gaps in the non-payable item matcher (Section 9, limitation 3). No award states a policy UIN, and 67 of the 80 concern public-sector Mediclaim versions that are not in the library. The awards therefore cannot serve as a reference set for the engine.
Note: the last paragraph of 7.2, after P62 and P103. Final assembly (28 Nov): AMISC's amendments: the record says agent RAW read the awards (`reports/review/A2_design.md` l. 4-6; `data/manual/a2_awards/extraction.json`), so "was read by hand" is replaced; no second reader (owner §1). `scripts/a2_awards_engine_check.py` gives the same output in both stage orders (AV3).

**P64 · page 18, Section 7.3 · J-term, J-pat (diary) · RJ (E54)**
OLD: Ten of the thirteen relations have a planted-mutant test that catches them; the remaining three (MR2, MR8, MR11) do not yet.
NEW: For ten of the thirteen relations, a test confirms that the relation detects a deliberately seeded fault (a mutant); the other three (MR2, MR8 and MR11) have no such test.

**P65 · page 18, Section 7.3 · E3, X7, J-term · RA (E3, X7), RJ (E55); lead · merged; final assembly**
OLD: Re-introducing each known silent bug into the code was caught 23 of 23 times, and all 1,952 tests pass.
NEW: Each of the 31 numbered silent failures (Section 7.8) was re-introduced into the code one at a time by a script, and the test suite caught all 31. All 3,662 (full sharded suite at 887b018, 0 failed, 2 skipped; ruff clean) tests pass.
Merge note: RA's text with RJ's term. The lead fills 31 from one full `python scripts/verify_silent_bugs.py` (31 entries in `REVERTS` since AV3 added entry 31, the gate's ICU-head defect) and 3,662 (full sharded suite at 887b018, 0 failed, 2 skipped; ruff clean) from the final suite.

**P66 · page 18, heading 7.4 · J-head, J-def · RJ (E56)**
OLD: 7.4 Verification-Gate Evaluation
NEW: 7.4 Evaluation of the Consistency Gate

**P67 · page 18, Section 7.4, first paragraph (and two new paragraphs) · B1, B3, B4, E6, X1, H6, J-pat, J-term · RB, RJ (E57), AV3 (AV3-10) · merged; final assembly**
OLD: The perturbation experiment changed 176 correct payouts by −100%, −50%, −10% and −1%, giving 704 underpayment perturbations. The first, one-sided gate caught none; the two-sided version caught all 704. On the overpayment side it caught 105 of 176 perturbations at +1%, 109 at +10% and all at +50% and above (Figure 7.5). No false alarms occurred among 560 correct claims in one control and among 4,000 correct-claim checks in a larger one (upper bounds 0.68% and 0.096%); these are notes on synthetic controls, not deployment guarantees.
NEW: The perturbation experiment used 200 synthetic claims from the first claim generator (seed 11), which pairs every bill with one policy template: a 10% co-payment, a room cap of 1% of the sum insured, proportionate deduction with stated exempt heads, and no sub-limit or deductible. These are separate from the 300 test claims of Section 7.2. Of the 200 claims, 24 are repudiated under the pre-existing-disease waiting period. Their payout is 0, which a percentage change cannot alter, and the gate checks them exactly: a repudiated claim must pay 0. The remaining 176 correct payouts were changed by −100%, −50%, −10% and −1%, giving 704 underpayments, and the gate flagged all 704. Overpayments were flagged on 105 of 176 claims at +1%, 109 at +10%, 161 at +50% and 171 at +100% (Figure 7.5). On this template the policy fixes every deduction that Eq. 3b treats as uncertain, so the lower end of the interval lies within Rs 0.66 of the correct payout on all 176 claims. The worked example claim of Section 7.1 uses the same policy terms and behaves the same way: its interval is Rs 1,48,274.50 to Rs 2,12,850.50 and its correct payout is Rs 1,48,275. The gate raised no false alarm on the correct payouts of 560 and 4,000 further claims from the same generator and template (seven and twenty seeds, all claims distinct; Wilson 95% upper bounds 0.68% and 0.096%). These controls cover one policy template and five combinations of engine stages. All of these results are the same in the engine's earlier and current stage orders; the structural-error results below use the current order.
Scalar perturbations do not resemble real errors, so we also applied 21 structural errors to the 300 test claims, whose policies vary (Appendix Table A.3; analysis plan committed before the run). Each error was applied to the engine's inputs or stage order, and the resulting payout was checked by the gate against the original policy and claim. The gate flagged every paid repudiated claim (25 of 25), every wrongful repudiation (246 of 246) and every payout that ignored earlier use of the sum insured (10 of 10). It flagged none of the 54 missed sub-limits, none of the 62 missed proportionate deductions, 8 of 56 payouts that applied the co-payment before the deductible and 2 of 18 that applied the sum-insured cap before the deductible and the co-payment (the engine's earlier order). On these policies the median interval is 52% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims. It flagged none of the 300 correct payouts. The gate is therefore a consistency check that is tight only where the policy fixes every deduction.
A tighter variant of the gate takes every deduction that the policy and the claim fix exactly as the engine does: sub-limits whose condition matches the diagnosis, proportionate deduction when the policy names its exempt heads, and a co-payment whose condition the claim decides. On these synthetic policies every such choice is fixed, so its interval reduces to the engine's payout, within the Rs 0.50 rounding allowance, on all 176 study claims and all 246 payable test claims. It then flags all 21 structural error types, including 54 of 54 missed sub-limits and 62 of 62 missed proportionate deductions, and 55 of 55 and 50 of 50 incorrect drafts in Section 7.5, with no false alarm on 7,220 correct payouts. It achieves this by recomputing the engine's rules from the same policy record with the same disease matcher, so it cannot detect an error in those shared rules. We therefore report the interval gate as the design and treat the tighter variant as a recomputation check.
Merge note: RB's text (fixed v1 gate, Option A paragraph as decided by the owner). Final assembly (28 Nov): AV3-10's numbers for the gate side of the owner's split (`results/gate_error_types_v3.json`, `results/gate_error_types_v2gate_v3.json`; the October-generator figures are unchanged, `results/gate_interval_position_v3.json`, `results/gate_v2_comparison_v3.json`); "20" → "21" structural errors; the median width is 52.1% on v3 (51.6% cap first), still "52%". RJ's E57 is superseded (RB removes the "X, not Y" clause and states the scope positively). "The demo claim" → "The worked example claim of Section 7.1" (RJ's term). RB's "Appendix Table X" is Table A.3. "52%" is RB's rounded median (51.6% after the P2b fix, `results/gate_error_types_v1icu.json`).

### Report page 19 (Figure 7.5, Sections 7.4 and 7.5, Table 7.2)

**P68 · page 19, Figure 7.5 · X1 · RB**
OLD (figure): seven bars, the last labelled "≥ +50%" at 176/176 (100%)
NEW (figure): eight bars: −100%, −50%, −10%, −1% each 176/176 (100%); +1% 105/176 (59.7%); +10% 109/176 (61.9%); +50% 161/176 (91.5%); +100% 171/176 (97.2%). Optional second series (room-cap breach claims, n = 72): 72, 72, 72, 72, 1, 5, 57, 67. y-axis capped at 100% (RJ).
OLD: Figure 7.5: Share of perturbed payouts flagged by the two-sided gate.
NEW: Figure 7.5: Share of perturbed payouts flagged by the two-sided gate (176 payable claims, one policy template).
Note: final assembly (28 Nov): drawn by `scripts/make_report_figures.py` (`docs/paper/end_sem/figures/fig_7_5_gate_perturbations.pdf`) from `results/gate_interval_position_v1icu.json` → `summary.caught.<pct>.all`, the source the review settled; the script checks that `results/gate_interval_position_v3.json` (engine's current order) gives the same counts, and it does.

**P69 · page 19, paragraph after Figure 7.5 · X1, B1, J-term, J-pat · RB, RJ (E58, E59) · merged**
OLD: On 105 of the 176 payable claims the interval collapses to a single payout within a few paise. Where a claim breaches the room-rent cap, the median interval is 15.3% of the bill wide, and small overpayments slip through (98.6% of +1% overpayments are missed on those claims). This is the central trade-off: wider bounds lower false alarms but also reduce sensitivity to modest mismatches.
NEW: On 105 of the 176 payable claims the interval is no wider than the Rs 1 rounding allowance. On the 72 claims that breach the room-rent cap, the median interval is 15.3% of the bill wide, and 71 of 72 overpayments of +1% (98.6%) are not flagged. A wider interval lowers the false-alarm rate and also lowers sensitivity to small overpayments.
Merge note: RB's text; RJ's E58 and E59 are superseded (same fixes).

**P70 · page 19, Section 7.5, first paragraph · C2, X14, E9, J-model, J-pat · RC, RJ (E60, E61), AV3 (AV3-11) · merged; final assembly**
OLD: Settlements drafted by LLMs for 100 claims were checked by the gate and by LLM-based checkers (Table 7.2, Figure 7.6). The gate flagged 38 of 53 wrong Anthropic drafts (71.7%) and 42 of 48 wrong Google drafts (87.5%), with no false flags among the 99 correct drafts tested. The gains of 38 and 42 points describe a detect-and-replace pipeline, not the gate's standalone precision, and are an upper bound because the replacement is the engine's own answer.
NEW: Section 7.2 measures whether a language model can compute the payout. This section measures whether a checker detects a payout that is incorrect (Table 7.2, Figure 7.6). The drafts come from the September 2026 study, not from the models of Section 7.2. Haiku 4.5 and Gemini 2.5 Flash-Lite each drafted a settlement with chain-of-thought at temperature 0 for 100 synthetic claims from the earlier claim generator. Because the gate is part of the product, its reference answers here follow the engine's current stage order (Section 5.3), which changes the answer for 2 of the 100 claims; both models drafted the earlier order's amount on those 2. The drafts agreed with the reference on 45% and 50% of claims, which leaves 55 and 50 incorrect drafts on which to measure detection. The gate flagged 40 of 55 incorrect Haiku 4.5 drafts (72.7%, 95% interval [59.8, 82.7]) and 44 of 50 incorrect Gemini 2.5 Flash-Lite drafts (88.0% [76.2, 94.4]). It flagged none of the 95 correct drafts (0 of 45 and 0 of 50; upper bounds 7.9% and 7.1%). Replacing each flagged draft with the engine's answer raised agreement by 40 and 44 points. This is an upper bound, because the replacement is the reference answer itself. In the earlier order the gate flagged 38 of 53 and 42 of 48 incorrect drafts and none of 99 correct ones.
Merge note: RC's text. Final assembly (28 Nov): the gate side of the owner's split uses v3 (AV3-11; `results/b4_rescore_v3.json`, which reproduces the September summaries in v1); one sentence says why, and the earlier-order figures are kept in the last sentence.

**P71 · page 19, Section 7.5, checker sentence · E7, X9, E9, J-model, J-pat, J-cite · RA (E7, E9), RJ (E62), AV3 (AV3-12) · merged; final assembly**
OLD: LLM checkers did worse: chain-of-verification flagged 25% to 37% of correct drafts, a Haiku judge flagged nothing, and a Gemini judge lowered accuracy by 27 and 29 points.
NEW: The LLM-based checkers performed worse. Chain-of-verification [27] flagged 22% to 34% of correct drafts. A Haiku 4.5 judge flagged none of the 100 Haiku 4.5 drafts and 1 of the 100 Gemini 2.5 Flash-Lite drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 26 points on Haiku 4.5 drafts and by 28 points on its own drafts.
Merge note: RA's content with RJ's wording. Final assembly (28 Nov): v3 figures (AV3-12; `results/b4_rescore_v3.json`: CoVe false alarms 10/45 and 17/50; Gemini judge 45% → 19% and 50% → 22%). In the earlier order: 26% to 37%, 27 and 29 points.

**P72 · page 19, Section 7.5 · H10, J-term · RB (H10), RJ (E63) · merged**
OLD: This agrees with documented position, verbosity and self-preference effects in LLM judges [9, 10]. A line-item gate variant that appeared to add 48 points was withdrawn because it falsely flagged 98% to 100% of correct drafts.
NEW: This is consistent with the position, verbosity and self-preference biases reported for LLM judges [8, 9].
Merge note: RB cut the second sentence (kept once, in Table 7.4); RJ reworded the first.

**P73 · page 19, Table 7.2 (columns, rows, one new row, caption) · C2, E7, X9, E9, J-model, J-term, J-cite · RC (C2), RA (E7, E9), RJ (E64), AV3 (AV3-12) · merged; final assembly**
OLD (table header): Checker Before After Missed FA
NEW (table header): Checker | Missed | False alarm | Before | After
OLD (table row label): Gate, Google drafts
NEW (table row): Gate, Gemini 2.5 Flash-Lite drafts | 12% | 0% | 50% | 94%
OLD (table row label): Gate, Anthropic drafts
NEW (table row): Gate, Haiku 4.5 drafts | 27% | 0% | 45% | 85%
OLD (table row label): Self-consistency
NEW (table row): Self-consistency [26], Gemini 2.5 Flash-Lite drafts | 42% | 54% | 50% | 60%
OLD (table row label): Chain-of-verification
NEW (table row): Chain-of-verification [27], Haiku 4.5 drafts | 13% | 22% | 45% | 57%
OLD (table row label): Judge: Claude Haiku
NEW (table row): Judge: Haiku 4.5, Haiku 4.5 drafts | 100% | 0% | 45% | 45%
OLD (table row label): Judge: Gemini, Anthropic drafts
NEW (table row): Judge: Gemini 2.5 Flash-Lite, Haiku 4.5 drafts | 65% | 58% | 45% | 19%
ADD ROW: Judge: Gemini 2.5 Flash-Lite, Gemini 2.5 Flash-Lite drafts | 64% | 56% | 50% | 22%
OLD (caption): Table 7.2: Checker comparison on 100 drafted claims. "After" is the flag-and-replace pipeline; "Missed" is the share of incorrect drafts passed and "FA" the share of correct drafts flagged.
NEW (caption): Table 7.2: Checkers on 100 synthetic claims drafted with chain-of-thought by Haiku 4.5 and Gemini 2.5 Flash-Lite (OpenRouter, temperature 0, September 2026). "Missed" is the share of incorrect drafts passed and "False alarm" the share of correct drafts flagged. "Before" and "After" give agreement with the reference before and after each flagged draft is replaced by the engine's answer, which is an upper bound. The reference answers follow the engine's current stage order, which changes 2 of the 100 claims (Section 7.5); in the earlier order every cell is within 3.3 points of these values.
Merge note: RC's column order and caption, RA's added row and route, RJ's labels. Final assembly (28 Nov): every cell from `results/b4_rescore_v3.json` → `arms.<arm>.v3` (AV3-12); the caption says why and bounds the change (largest: chain-of-verification false alarms 25.5% → 22.2%).

### Report page 20 (Figure 7.6, Section 7.6, Table 7.3, new 7.7, 7.8)

**P74 · page 20, Figure 7.6 · J-model, E7 · RJ (E65), RA (E7), AFIG · final assembly**
OLD (figure label): Gate (Google drafts)
NEW (figure label): Gate (Gemini 2.5 Flash-Lite drafts)
OLD (figure label): Gate (Anthropic drafts)
NEW (figure label): Gate (Haiku 4.5 drafts)
OLD (figure label): Judge: Claude Haiku
NEW (figure label): Judge: Haiku 4.5 (Haiku 4.5 drafts)
OLD (figure label): Judge: Gemini (Anthropic drafts)
NEW (figure label): Judge: Gemini 2.5 Flash-Lite (Haiku 4.5 drafts)
ADD (figure bar): Judge: Gemini 2.5 Flash-Lite (Gemini 2.5 Flash-Lite drafts)
NEW (figure): `docs/paper/end_sem/figures/fig_7_6_checkers.pdf`, drawn by `scripts/make_report_figures.py` from `results/b4_rescore_v3.json` (the values of Table 7.2); self-consistency and chain-of-verification bars also name their drafts; panel b axis "Share of drafts (%)"; both axes capped at 100%.
Merge note: Final assembly (28 Nov): Figure 7.6 follows Table 7.2 onto the engine's current order (new `--b4-keys` option, default v3, `16b53f3`).

**P75 · page 20, Section 7.6 · H12, J-term · RF (H12), RJ (E66) · merged**
OLD: Auxiliary components were evaluated but are not relied on for the principal claims, since several rest on weak or synthetic evaluation sets (Table 7.3).
NEW: Table 7.3 reports the components the product relies on beyond the engine and the gate. All bills, letters and claims are synthetic. Labels made by a model are marked as such. The award-based models are reported in Appendix B.
Merge note: RF's text; RJ's E66 is superseded (RF moves the weak components out of the table).

**P76 · page 20, Table 7.3 (replace) · H12, F4, F5, F7, X12, E5, J-term, J-model · RF, RA (E5, X12), RJ (E67), AV3 (AV3-17) · merged; final assembly**
OLD (table): Policy parsing Field precision 46/50 = 0.92 [0.81, 0.97] (model-judged); against a reviewed silver set (25 policies, 15 fields) precision 0.752, recall 0.529 Bill reading 600 bill images, payable exact: Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204 Claim reader 140 test claims: 26 exact before eight dev-set fixes, 140 after
NEW (table rows):
Policy parsing (130 policies, rule-based parser, no manual correction) | Field precision 45/50 = 0.90 [0.79, 0.96], judged by a language model against the source page. Against a silver-standard set (21 hospitalisation policies, 15 fields; two language-model annotators, disagreements decided by one author): precision 0.741, recall 0.514, F1 0.607 [0.542, 0.670]
Bill reading (600 synthetic bill images) | Payable amount within Rs 1 (engine's current order): Gemini 2.5 Flash-Lite 470, Haiku 5.5 462, OCR plus rules 204 as run; OCR plus rules 443 after three corrections written from these failures (post hoc). Wrongful-deduction F1 on the 200 settlement letters, re-priced in the current order: vision Gemini 2.5 Flash-Lite 0.723 [0.636, 0.801], OCR plus rules 0.600 [0.510, 0.693], vision Sonnet 5.5 0.759 [0.681, 0.826], equal to the medical-key values on every arm (N-B7-10)
Claim reader (140 synthetic test claims of a separate 200-claim set, text) | Payable amount within Rs 1: 26/140 before corrections made using the 60-claim development set, 140/140 after (the test set was scored both times)
Wrongful-deduction detection | 140 synthetic test claims, 122 settlement letters: 115 of 116 wrongful deductions found and none flagged wrongly (0 of 434 correct deductions called unsupported); F1 0.996 [0.986, 1.000]
Appeal letters (450 drafts by Haiku 5.5, Sonnet 5.5 and Opus 5.5) | Real errors in first drafts, by one author's reading: Haiku 5.5 1/150, Sonnet 5.5 0/150, Opus 5.5 0/150; all 12,163 figures traced to the fact record; of 30 delivered letters read by one author, 16 fine, 8 with a wrong argument, 6 with a wrong fact
The rows Entailment, Outcome model, Retrieval, Clause flags and Contamination move to Appendix B (P95).
OLD (caption): Table 7.3: Headline figures for supporting components (synthetic data; several labels come from models or rules).
NEW (caption): Table 7.3: Supporting components the product relies on (synthetic data; labels made by language models or rules are marked).
Merge note: RF's table; RA's E5 phrase "of a separate 200-claim set" and RA's X12 row (RF had put the wrongful-deduction result inside the claim-reader row; it is now one row, RA's, so it is not stated twice); RJ's E67 terms ("judged by a language model", "silver-standard", model names, "all 12,163 figures traced to the fact record") applied; RJ's caption wording merged with RF's. RJ's cell edits for the five moved rows are folded into Appendix B. Final assembly (28 Nov): AV3-17's bill-reading counts in the engine's current order (`results/b7_rescore_v3.json`; 204 is the 16 Nov figure, not re-scored); the claim-reader and wrongful-deduction rows are unchanged in that order (E5c); vision Gemini 2.5 Flash-Lite 0.723 [0.636, 0.801], OCR plus rules 0.600 [0.510, 0.693], vision Sonnet 5.5 0.759 [0.681, 0.826], equal to the medical-key values on every arm (N-B7-10) is filled by the lead from the re-priced letters. The OLD table runs on to the five moved rows and RJ checked each cell separately (E67).

**P77 · page 20, new Section 7.7 after 7.6 · X11, I1 · RF · insert**
INSERT after: Auxiliary components were evaluated but are not relied on for the principal claims
NEW: 7.7 Policy Assistant in English, Hindi and Voice
The assistant was evaluated on generated dialogues and questions, with each analysis plan fixed before the sets were scored. About half of the dialogues and 50 of the explainer questions in each test are in Hindi or Hinglish, and no real user took part. In the first test (50 dialogues and 350 explainer questions, three samples each), Haiku 5.5 and Sonnet 5.5 filled the household profile with slot accuracy 0.970 and 0.964, against 0.659 for the template path; on the Hindi and Hinglish dialogues the figures were 77/81, 75/81 and 49/81. On 50 Hindi and Hinglish explainer questions, answers matched the parsed policy field in 145/150 and 146/150 samples, against 40/50 for the template. A third test with newly generated wordings scored lower for both paths (Haiku 5.5 0.523, template 0.432; Hindi 60/150 and 18/50). An audit traced the drop to the keyword router, which reached the intended policy field for 109 of 250 wordings. The model path did not meet all of its pre-specified criteria in any test (Haiku 5.5 and Sonnet 5.5 in the first, Haiku 5.5 in the second and third), so the template path is the default and the model path is optional. On model replies it was not designed from, the fact lock detected violations with F1 0.806 [0.731, 0.879] in the second test and 0.625 [0.500, 0.737] in the third. For voice, 30 real clips (15 English, 15 Hindi) were transcribed by a speech service (Sarvam saaras:v4) and passed to the offline explainer. After number words were normalised, the transcript led to the same answer as the typed question on all 130 parsed policies for 28 of 30 clips [0.79, 0.98], 14 of 15 in Hindi. A Whisper model adapted on synthetic insurance speech lowered the script word error rate from 0.191 to 0.058 but did not exceed the service on answers (27 against 28 of 30), so it is not used.
Note: inserted after Table 7.3 ("Claude Haiku 5.5" in RF's text shortened to the house name).

**P78 · page 20, Section 7.7 (becomes 7.8) · H11, E3, J-head, J-term, J-cur · RF (H11), RJ (E68 to E71) · merged**
OLD: 7.7 Withdrawn Findings and Silent Bugs Several early findings were wrong and are kept as withdrawn (Table 7.4). Thirty "silent" bugs were also numbered, each producing a plausible wrong number rather than an error. An unknown sum insured treated as Rs. 0 underpaid 66 of 76 specifications, and for a time the engine ignored a policy's own exclusions. In every case nothing crashed; a separate check found the fault.
NEW: 7.8 Withdrawn Findings and Silent Failures
Four early findings were withdrawn after validation (Table 7.4). 31 silent failures (defects that produced plausible incorrect outputs without raising errors) were found and fixed: all but the last during development, before the reported numbers were produced, and the last during this revision, when the change of stage order exposed it in the gate. Each was found by a separate check, not by a crash. Appendix C lists them with the check that found each one, and Section 7.3 reports the test that re-introduces them.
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
NEW: The highest-scoring LLM configurations agree closely with the synthetic reference, but verification is still needed. Agreement measures whether a model reproduces the applied rules. Auditability means that a reviewer can trace each deduction to the policy evidence behind it, and a high agreement score does not provide it. The 31 silent failures in Section 7.8 each produced a plausible but incorrect amount, which is why each amount needs to be traceable to its rule.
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

**P84 · page 21, Limitations 1 to 6 · A2, F7, F5, B3, B4, D1, D2, D5, A3, X3, E10, H16, J-term · RAW, RF, RD, RB, RA, RJ (E77, E78), AV3 (AV3-3), AREG, AMISC · merged; final assembly**
OLD: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available.
NEW: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available. Ombudsman awards do not fill this gap: in a sample of 80 health awards, 11 stated enough to recompute one disputed deduction, none stated a policy UIN, and 67 concerned public-sector Mediclaim versions not in the library.
OLD: 2. Policy-field extraction was reviewed by model annotators and one person, and recall on the reviewed set is only 0.529. Award labels come from rules.
NEW: 2. The 130 policy specifications were produced by the parser without manual correction. Against a silver-standard set made by two language-model annotators and reviewed by one author, the parser's recall is 0.514 and F1 0.607. Field precision and the redaction reference labels were judged by language models. Award labels come from rules.
OLD: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review.
NEW: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review. The stage order follows the policy wordings that state one (deductible, co-payment, then the sum-insured cap); no IRDAI document we hold prescribes it, and a policy that caps first would pay less on claims that exceed the sum insured. The engine has no input for a cover of List I items (a consumables or "claim shield" cover, offered in 24 of the 110 standalone products' texts), so with such a cover it under-pays by the value of those lines. When a policy record is silent on ICU stays, the engine scales the associated charges of an ICU stay above the ICU limit, which IRDAI's 2020 norm does not permit for the products it covers; it warns and states the amount without the deduction (in the earlier stage order, 16 of the 300 test reference answers would be higher under that norm). Non-payable items are recognised from a fixed vocabulary: in the award sample four bill terms that correspond to IRDAI List I items were not matched ("MRD charges", "N-95 mask", "Respirometer" and "Food charges"), so the engine paid them. The vocabulary was not changed, because the synthetic bill generator draws from the same table.
ADD (new item 4, after item 3): 4. The consistency gate's interval is tight only when the policy fixes every deduction. On the 300 varied test policies its median width is 52% of the bill and it missed most structural errors.
(Old items 4, 5 and 6 become 5, 6 and 7.)
OLD: 5. Hand checks used a single reader, so no inter-rater agreement exists.
NEW: 6. Manual verification of the engine covers 40 claims, which both authors worked independently and by hand and then adjudicated their differences. The authors also set the rules the engine follows, so the verification checks the arithmetic and the implementation of those rules, not the rule design. The classification of the 80 sampled awards (Section 7.2) had a single annotator, a coding agent.
OLD: 6. Exact model identifiers, API versions and decoding settings are incomplete, and no user study has tested whether policyholders understand the explanations or decide better.
NEW: 7. No user study has tested whether policyholders understand the explanations or make better decisions. Table A.2 lists the model identifier sent, the API version and the decoding settings of every run; the model snapshot returned by each API, and the effort level the newer Claude models used when none was sent, were not recorded.
Merge note: items 1 RAW, 2 RF, 4 RB, 7 RA/RF as assembled. Final assembly (28 Nov): item 3: AV3-3 replaces RD's order sentence; AREG's clause-7 sentence (owner: clause 7 not applied to silent records, warning kept; its 16 of 300 was computed in the cap-first order, `results/review_areg.json` → `icu_clause_7`); AMISC's matcher sentences (owner §5 item 5). Item 6: the wording of `OWNER_NOTE_HANDCHECKS.md` (only the rule-design limitation stays) and AMISC's single-annotator sentence.

### Report pages 21 and 22 (Section 10)

**P85 · page 21, Section 10 · J-term ("vague cases") · RJ (E79)**
OLD: Vague cases should go to a human reviewer.
NEW: Ambiguous cases should be referred to a human reviewer.

**P86 · page 22, Section 10, second paragraph · X5, I3, H3 · RF, AHF (owner items 5.3, 5.4; supersedes RF's NEW) · merged**
OLD: The award corpus contains personal data. The application shows award text only after redaction, which on 50 held-out awards reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against model-written reference labels. Any release requires written permission, a recorded redaction process, a takedown contact, a licence statement and legal review, and must respect India's Digital Personal Data Protection Act, 2023.
NEW: The award corpus contains personal data. Complainant names appear in 12,791 records and policy numbers in 5,472, and many awards state a medical condition, which is sensitive personal data under India's Digital Personal Data Protection Act, 2023. The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time. A request for https://www.cioins.co.in/robots.txt on 28 November 2026 returned HTTP 404 (not found), so the site publishes no robots.txt file. The Council publishes the awards but states no reuse licence, and no position from the Council was obtained; a university's permission covers our use, not the publisher's rights. Our academic supervisor gave permission to use and release the corpus, and the written permission is attached to this report. The corpus was released on Hugging Face on 28 November 2026 (dakshchpra12/bima-sahayak-ombudsman-awards, revision 484d3b4) under the statement "No licence granted; research use only", with a datasheet that excludes uses such as profiling or contacting any named person. The release keeps complainant names, phone numbers, addresses and email addresses as printed in the published awards, beside the medical conditions those awards describe; by pattern, which over-counts, phone numbers occur in 2,386 records, address blocks in 5,838 and email addresses in 392. Keeping them was the project owner's decision (decision N3, 11 November 2026), made with the supervisor's permission, to release the awards as the Council published them; no pseudonymisation was applied, and the owner decided on 28 November 2026 to keep the release as published for now. Before release, 12-digit groups in the shape of an Aadhaar number (37 occurrences in 24 records) and PAN-shaped strings (8 in 7 records) were masked by pattern; numbers written in other forms are not caught. Removal requests can be sent to dc163@snu.edu.in, and removed records are listed in the next version's changelog. Inside the application, precedents are shown by citation (case number, centre, year and outcome), and award excerpts are shown only after automatic redaction. On 50 held-out awards the redactor reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against reference labels written by language models, so about one personal span in six can remain in an excerpt. The shipped precedent index stores citation fields and the word counts of each award, which include name tokens, but no readable award text.
Merge note: AHF's paragraph (`reports/review/OWNER_AHF.md`, AHF-1) supersedes RF's NEW: the owner's collection text and the robots sentence are added, what the release keeps and why (N3) replaces "Names, phone numbers, addresses and email addresses were kept as printed in the published awards.", and the revision is 484d3b4 (data files unchanged since the 8f55e58 release; HEADLINE N-B9-3). RF's takedown and licence sentences are unchanged. "The project owner" may be replaced by the owner's name. Final assembly (28 Nov): the last clause of the N3 sentence states the owner's decision (release stays as published for now).

### Report page 22 (Section 11)

**P87 · page 22, Section 11, first sentence · J-term, C1 · RJ (E83)**
OLD: This report presented Bima Sahayak, a policy-grounded framework for LLM-assisted health-insurance claim settlement.
NEW: This report presented Bima Sahayak, a policy-grounded framework that supports policyholders with health-insurance claims, in which language models assist with reading and explanation.

**P88 · page 22, Section 11, results sentence · H4, G2, B4, A1, J-pat · RC (H4b), RB, RP, RJ (E80), AV3 (AV3-14, adapted), RSLM · merged; final assembly**
OLD: On synthetic data the best configuration agreed with the reference on 99.0% of claims, and the gate detected every named underpayment perturbation while LLM judges failed as checkers.
NEW: On synthetic claims the engine agreed with both authors' adjudicated manual calculations on 40 of 40 test claims in the rule order their sheets stated (37 of 40 in its current order, the other three differing only by that order) and computed each claim in under 1 ms without an API call. On claims sharing one policy template the gate detected every injected underpayment perturbation, while on varied policies it missed most structural errors. It flagged 84 of 105 incorrect LLM-drafted payouts without a false flag. The LLM judges missed almost every incorrect draft (Haiku 4.5) or flagged most correct ones (Gemini 2.5 Flash-Lite). The most accurate language-model configurations agreed with the engine's reference on 98.0% to 99.7% of claims in the rule order their prompt gave (92.0% to 93.7% in the engine's current order), and paired tests did not separate them. Open models run locally at up to 7.6 billion parameters agreed on at most 12.7%.
Merge note: RC's H4b with RB's and RP's clauses. Final assembly (28 Nov): the owner's split (AV3-14 adapted), the gate on drafts on v3 (84/105) and one sentence from RSLM (`results/b3_local_slm.json`).

**P89 · page 22, Section 11 · J-pat · RJ (E81)**
OLD: The experiments also show where the work is weak:
NEW: The experiments also show three limitations:

**P90 · page 22, Section 11 · J-pat · RJ (E82)**
OLD: Our conclusion is deliberately modest. Deterministic computation
NEW: Deterministic computation

### References (new entries)

**P91 · References (new entries) · J-cite, I2, D2, D3 · RF, RJ (E87, E88), AMISC, AREG · final assembly**
NEW: [23] Insurance Regulatory and Development Authority of India: Master Circular on Protection of Policyholders' Interests, 2024, Ref. IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 September 2024.
NEW: [24] Insurance Samadhan: home page, https://www.insurancesamadhan.com/ (accessed 28 November 2026).
NEW: [25] Yao, S., Shinn, N., Razavi, P., Narasimhan, K.: τ-bench: A benchmark for tool-agent-user interaction in real-world domains. In: International Conference on Learning Representations (ICLR) (2025). arXiv:2406.12045.
NEW: [26] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., Zhou, D.: Self-consistency improves chain of thought reasoning in language models. In: International Conference on Learning Representations (ICLR) (2023). arXiv:2203.11171.
NEW: [27] Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., Weston, J.: Chain-of-verification reduces hallucination in large language models. In: Findings of the Association for Computational Linguistics: ACL 2024 (2024). ACL Anthology 2024.findings-acl.212; arXiv:2309.11495.
NEW: [28] Insurance Regulatory and Development Authority of India: Modified Guidelines on Product Filing in Health Insurance Business: Norms on Proportionate Deductions, Ref. IRDAI/HLT/REG/CIR/151/06/2020, 11 June 2020.
Note: Final assembly (28 Nov): the numbers printed above are the final ones (after [1] is deleted, P106). Author lists of the τ-bench, self-consistency and chain-of-verification entries were checked against their arXiv pages on 28 Nov (AMISC); venues and years are the owner's. The circular entry is AREG's (its [29]); the PDF is held at `data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf` (SHA-256 `8b786b22…e938ec`).

### New appendices

**P92 · Appendix A, Table A.1: every language model run on settlement · O1a, H8, O1c · RP, AMISC, RSLM · final assembly**
NEW: the table "Appendix Table A.1: Every language model run on settlement computation" in `reports/review/RP.md` (ten studies, 17 Sep to 28 Nov 2026), with one row added for the local runs ("28 Nov 2026 | B3 test, 300 claims | Qwen2.5-7B-Instruct, Mistral-7B-Instruct-v0.3, Phi-3.5-mini (local, 4-bit, greedy) | direct, PAL | Section 7.2, Table 7.1b") and its "Not run" line changed to: "Not run: Opus 4.5 and Fable 5.2 at low effort on B3 (refused by the pre-set spending cap, 12 Nov); Fable 5.2 structured JSON on B3: not run (no API credit; the account was out of credit on 28 Nov and was not topped up); Llama-3.1-8B-Instruct and Gemma-2-9B-it locally (gated weights, access not granted)."
Merge note: AMISC's "not run" wording; Final assembly (28 Nov): RSLM's row and its gated-model note (`reports/review/RSLM.md`).

**P93 · Appendix A, Table A.2: model identifiers, API versions and decoding settings · E10, H16 · RA**
NEW: the first table of `reports/review/model_ids_table.md` ("Settlement and verification experiments in the report"), with its transport notes as the table note.

**P94 · Appendix A, Table A.3: gate detection of structural errors · B4, D1 · RB, AV3 (AV3-15) · final assembly**
NEW: the 21-row table from `results/gate_error_types_v3.json` (fixed v1 gate with the ICU-head fix, engine's current order; T17 and T18 restated against the new order; T21 "sum-insured cap before the deductible and the co-payment (the earlier order)" added), columns: error, claims where the payout changed, flagged, miss rate [Wilson 95%]. Caption: "Table A.3: Gate detection of structural errors on the 300 test claims (synthetic bills, varied synthetic policies). Reference: the current engine, in its current stage order (Section 5.3). A claim counts for an error only if the error changes its payout by more than Rs 1."
Merge note: Final assembly (28 Nov): the gate is on the engine's side of the owner's split, so AV3-15's v3 table replaces RB's cap-first table (`results/gate_error_types_v1icu.json`, kept).

**P95 · Appendix B: Exploratory components · H12, H5, F1, F3, F8, F9, X2, X4, O1c · RF, RJ (E15); placeholders for RENC**
NEW: Appendix B. Exploratory Components
These components use the award corpus or clause labels. They are shown in the demo only as estimates, or not at all, and no principal claim rests on them. Award labels (outcome, denial ground) come from rules applied to the award text.
1. Entailment (794 test examples from five held-out award books, 229 awards; macro-F1). Fine-tuned encoders: ModernBERT-large 0.727 [0.690, 0.761], bert-base 0.699, InLegalBERT 0.696, Legal-BERT 0.695, InLegalBERT with ContractNLI 0.685. Prompted: 3-shot Opus 5.5 0.793 [0.754, 0.830], 3-shot Sonnet 5.5 0.790, 3-shot Haiku 5.5 0.745. Every fine-tuned encoder scored below 3-shot Opus 5.5 after Benjamini-Hochberg correction (ModernBERT-large −0.067 [−0.115, −0.019]), so the pre-specified hypothesis that fine-tuning beats prompting is not supported. The demo uses a fine-tuned InLegalBERT model because it runs on a CPU without API calls. On life-insurance awards, the ContractNLI stage changed the score by −0.025 to +0.050 across the four encoders, in both directions.
2. Outcome prediction (2,308 health awards from 20 award books; because awards from the same book are correlated, the effective sample size is about 111, with a design effect of 21 to 30). Accuracy with cross-validation grouped by book: LightGBM with TF-IDF 0.847 [0.757, 0.911], LightGBM on metadata 0.834, logistic regression 0.789, majority class 0.466. On a time split (test years 2013 and 2014, 573 awards) the share of complaints allowed fell from 63% to 15%. Uncalibrated models scored at or below the test-years majority class (0.846); after isotonic calibration on the last training year, LightGBM on metadata scored 0.963 [0.948, 0.977]. The shift most likely reflects which award books fall in which year. In the demo the model's estimate is shown beside an appeal letter with its caveats and its sensitivity to inputs unrelated to the merits; it does not change the letter.
3. Retrieval (200 queries from 4 documents; graded relevance from shared denial grounds, never checked by a person; nDCG@10). Random 0.288, BM25 0.350, BGE-M3 0.459, reciprocal rank fusion 0.435; BGE-M3 minus fusion +0.023 [−0.003, +0.050], not established. The demo uses BM25, which runs on the laptop without an embedding model.
4. Clause flags (186 clauses in the human test set, labelled by both authors and adjudicated; macro-F1 over four flags). The classifier scored 0.347 [0.229, 0.435]; a zero-shot Sonnet 5.5 baseline scored 0.393 [0.298, 0.469]; no arm is distinguishable from another. No flag reached a precision of 0.80 in grouped cross-validation, so every flag is shown only as "possible". On the two models' agreement labels (silver-standard) the classifier scored 0.840, which measures agreement with models, not with people. InLegalBERT and Legal-BERT, fine-tuned with the classifier's recipe (the same silver training data, hyperparameters and epoch selection on silver labels, five seeds, mean probability at a threshold of 0.50), reached macro-F1 0.283 [0.186, 0.359] and 0.264 [0.161, 0.349] on the same 186 clauses; neither found any of the seven hidden-limitation clauses, and on the other three flags the three models were within 0.12 F1 of each other. The paired bootstrap differences from ModernBERT-large were −0.064 [−0.117, −0.002] and −0.083 [−0.154, −0.012]; with 7 to 22 positives per flag they give no reason to replace it.
5. Contamination. Published awards may have appeared in the pretraining data of the language models, and no date split isolates them, because every award predates the models (0 of 6 cut-offs usable). We ran exploratory contamination tests based on the black-box method of Oren et al. [20]. An exchangeability test was significant on Qwen2.5-3B (p = 0.0105), not on Qwen2.5-0.5B (p = 0.21), and not on the pre-specified replication with SmolLM3-3B-Base (p = 0.102). A guided-completion test found no sign of memorisation in Haiku 4.5 (−0.0051 ROUGE-L [−0.0084, −0.0018]) and a small positive gap in Gemini 2.5 Flash-Lite (+0.0073 [+0.0002, +0.0143]). We conclude that contamination of the award corpus can be neither shown nor excluded. It can affect only the components in this appendix: the settlement claims were generated for this project in 2026 by our own generator. None of these tests covered the models in Section 7.2.
Merge note: final assembly (28 Nov): RENC's result in item 4 (`results/b6_legal_encoders.json`, design `32ef972`); the misplaced placeholder in item 1 (entailment) removed. RF's appendix ("Appendix X"), with RJ's E15 wording for the moved contamination sentences ("pretraining data of the language models", "based on the black-box method of Oren et al. [21]") and RJ's "silver-standard".

**P96 · Appendix C: Silent failures · H11, E3 · RF, RA**
NEW: a table of the 31 defects (number, what went wrong, effect, the check that found it, whether the re-introduction harness covers it). Source rows: `docs/EXPLAINED.md` (bug table from line 699) and `scripts/verify_silent_bugs.py` `REVERTS`. Coverage column: every entry is in `REVERTS` (31 since AV3 added entry 31, the gate's ICU-head defect, 28 Nov; RA's E3 table gives the 7 entries added on 28 Nov, 22 to 27 and 29). The lead fills 31 after the full harness run.

### Front matter and title (suggested wording; pages 1 to 6 are not part of this review)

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

**P99 · Code and data availability (new statement, after the Conclusion or before the References) · I5 · RF, AHF (AHF-2), AMISC · final assembly**
NEW: Code and data availability. The source code, the analysis plans, the result files with their run metadata (code version, seed and input hashes) and the tests are in the GitHub repository https://github.com/dakshbillcut/bima-sahayak, release tag v1.2, which is private at the time of submission; access is available to the examiners on request. The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision 484d3b4), for research use only. Policy wordings and award PDFs are not redistributed; the repository lists their source URLs and SHA-256 hashes.
Note: the lead fills v1.2 (v1.2).

**P100 · Author contributions (new statement; draft from the records) · I5, A3 · RF, AMISC · final assembly**
NEW: Daksh Chopra directed the project and ran the experiments. The code was written by coding agents under the authors' direction and reviewed by them. Daksh Chopra also made the manual verification of the pre-admission estimates (C2), the review of the policy-reading silver-standard set (C1) and the appeal-letter review (C7). Daksh Chopra and Amey Gautam each worked the 40 reference claims (C3) and labelled the 300 policy clauses (C4) independently and by hand, then adjudicated their differences. [Owner: add who wrote which report sections, and Amey Gautam's other contributions.]
Merge note: Final assembly (28 Nov): AMISC's correction of who wrote the code, with the hand-check wording of `OWNER_NOTE_HANDCHECKS.md`.

**P101 · Title · I1, J-term · RF, RJ (E89), owner (§4) · final assembly**
OLD (front matter, examiner's quotation): End-to-End Agentic AI ... for Bharat
NEW: Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims
Note: the owner's decision ("Agentic" and "for Bharat" dropped). Change it wherever the title is printed.

### New blocks added in the final assembly (28 Nov)

**P102 · AI assistance statement (new; after the Acknowledgement or beside P99) · I5 · AMISC (owner §4)**
NEW: AI assistance. The code and the experiments were built with Claude Code agents, directed and reviewed by the authors. The text of this report was drafted with AI assistance and checked by the authors. Labels or readings produced by language models in the evaluation are identified where they are reported.

**P103 · page 18, Section 7.2, new paragraph on local open models (after P61, before P62) · O1c · RSLM · insert**
INSERT after: Reasoning effort mattered for Sonnet 5.5
NEW: We also ran three open instruction-tuned models locally on one 16 GB GPU, quantised to 4 bits, with the same prompts, greedy decoding and the same 300 test claims (analysis plan committed before the runs). Qwen2.5-7B-Instruct agreed with the reference on 12.7% [9.4, 16.9] of claims with PAL and 3.3% [1.8, 6.0] with direct answers in the prompt's order (10.3% and 3.3% in the engine's current order). Mistral-7B-Instruct-v0.3 reached 1.0% with PAL and 0.0% with direct answers, and Phi-3.5-mini 0.3% with direct answers and 2.0% [0.9, 4.3] (6/300) with PAL. Most PAL programs from these models failed to run (132 of 300 for Qwen2.5-7B-Instruct and 257 of 300 for Mistral-7B-Instruct-v0.3). Llama-3.1-8B-Instruct was planned, but access to its gated weights was not granted. These runs make no API call; a direct answer took 1 to 2 seconds per claim and a PAL answer 28 to 37 seconds on the shared GPU, and electricity was not measured. At this size, a model that runs offline does not compute these settlements; the engine does, with no model.
Note: RSLM's paragraph (`reports/review/RSLM.md`; `results/b3_local_slm.json`, design `9d5a0ce`), placed after the effort paragraph that P61 rewrites (RSLM anchored it on a sentence P61 removes). The local models saw the keyword-wording prompt; their scores are the same with the keyword and the medical match. Phi-3.5-mini PAL was completed on all 300 claims: 6/300 = 2.0% [0.9, 4.3] (7/300 on v3).

**P104 · Appendix A, new Table A.4: Table 7.1 against the other reference answers · X13, G2, A4, D1 · AV3 (AV3-16, adapted), RP, RA · insert after Table A.3**
NEW (table): columns Model | Method | Keyword match, prompt's order (the submitted report) [95% CI] | Catastrophic (keyword match) | Sub-limits also matched medically, prompt's order [95% CI] | Sub-limits also matched medically, current order [95% CI]. Rows:
Fable 5.2 | direct | 98.7% [96.6, 99.5] | 4 | 98.7% [96.6, 99.5] | 92.7% [89.1, 95.1]
Fable 5.2 | chain-of-thought | 98.3% [96.2, 99.3] | 5 | 98.3% [96.2, 99.3] | 92.3% [88.8, 94.8]
Fable 5.2 | structured JSON | not run (no API credit) | | | 
Fable 5.2 | PAL | 99.0% [97.1, 99.7] | 3 | 98.3% [96.2, 99.3] | 92.3% [88.8, 94.8]
Opus 5.5 | direct | 95.3% [92.3, 97.2] | 9 | 94.7% [91.5, 96.7] | 88.7% [84.6, 91.8]
Opus 5.5 | chain-of-thought | 97.0% [94.4, 98.4] | 4 | 96.3% [93.5, 97.9] | 90.3% [86.5, 93.2]
Opus 5.5 | structured JSON | 96.3% [93.5, 97.9] | 4 | 95.0% [91.9, 97.0] | 89.0% [85.0, 92.1]
Opus 5.5 | PAL | 98.3% [96.2, 99.3] | 2 | 97.0% [94.4, 98.4] | 91.0% [87.2, 93.7]
Sonnet 5.5 | direct | 97.3% [94.8, 98.6] | 6 | 96.7% [94.0, 98.2] | 90.7% [86.8, 93.5]
Sonnet 5.5 | chain-of-thought | 96.7% [94.0, 98.2] | 8 | 96.7% [94.0, 98.2] | 90.7% [86.8, 93.5]
Sonnet 5.5 | structured JSON | 98.0% [95.7, 99.1] | 6 | 96.7% [94.0, 98.2] | 90.7% [86.8, 93.5]
Sonnet 5.5 | PAL | 92.3% [88.8, 94.8] | 13 | 92.0% [88.4, 94.6] | 86.0% [81.6, 89.5]
Sonnet 4.6 | direct | 78.7% [73.7, 82.9] | 30 | 79.3% [74.4, 83.5] | 73.3% [68.1, 78.0]
Sonnet 4.6 | chain-of-thought | 76.3% [71.2, 80.8] | 32 | 76.7% [71.6, 81.1] | 70.7% [65.3, 75.5]
Sonnet 4.6 | structured JSON | 84.7% [80.2, 88.3] | 19 | 84.7% [80.2, 88.3] | 78.7% [73.7, 82.9]
Sonnet 4.6 | PAL | 73.0% [67.7, 77.7] | 50 | 73.7% [68.4, 78.3] | 68.7% [63.2, 73.7]
Haiku 5.5 | direct | 65.3% [59.8, 70.5] | 40 | 64.0% [58.4, 69.2] | 58.0% [52.3, 63.4]
Haiku 5.5 | chain-of-thought | 57.7% [52.0, 63.1] | 51 | 57.7% [52.0, 63.1] | 51.7% [46.0, 57.3]
Haiku 5.5 | structured JSON | 76.7% [71.6, 81.1] | 37 | 74.3% [69.1, 79.0] | 68.7% [63.2, 73.7]
Haiku 5.5 | PAL | 61.3% [55.7, 66.7] | 52 | 60.7% [55.0, 66.0] | 55.0% [49.3, 60.5]
Haiku 4.5 | direct | 8.0% [5.4, 11.6] | 195 | 8.0% [5.4, 11.6] | 8.0% [5.4, 11.6]
Haiku 4.5 | chain-of-thought | 70.0% [64.6, 74.9] | 49 | 68.7% [63.2, 73.7] | 63.0% [57.4, 68.3]
Haiku 4.5 | structured JSON | 17.0% [13.2, 21.7] | 180 | 16.3% [12.6, 20.9] | 16.0% [12.3, 20.6]
Haiku 4.5 | PAL | 71.7% [66.3, 76.5] | 46 | 70.7% [65.3, 75.5] | 64.7% [59.1, 69.9]
Sonnet 5.5 | direct, low effort | 78.3% [73.3, 82.6] | | |
Sonnet 5.5 | direct, medium effort | 73.3% [68.1, 78.0] | | |
NEW (caption): Table A.4: Agreement within Rs 1 on the 300 test claims against the other reference answers. The keyword match is the specified-disease list matched as a literal word, in the rule order the models' prompt gave (the reference of the submitted report). The other two columns also match sub-limits by disease group, in the prompt's order and in the engine's current order; the models' sheets stated a keyword test for sub-limits, so three claims (00003, 00275 and 00352) count against models that followed the sheet. Excluding the 11 claims flagged after the run (keyword match, n = 289), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL and Opus 5.5 with PAL scores 99.0% [97.0, 99.7]. Paired tests on the keyword match: 43 of 50 and 46 of 55 pairs significant; Opus 5.5 PAL pass^3 on hard claims 99%.
Note: AV3-16 put v1 and v2_wait here because it made v3 main; under the owner's split v2_wait is in Table 7.1 with v3, and this table holds v1, v2_both and v3_both (`results/b3_review_grid_v3.json`; effort rows on the keyword match from `results/review_b3_stats.json`, other readings of the effort rows not tabulated).

**P105 · page 12, Figure 5.1 caption (greyscale figure) · AFIG**
OLD: Figure 5.1: Architecture of Bima Sahayak. Dark: deterministic code; orange: language-model steps; green: verification.
NEW: Figure 5.1: Architecture of Bima Sahayak. Dark: deterministic code; dashed outline: language-model steps; grey with a heavy outline: verification.
Note: the redrawn figure is greyscale (`docs/paper/end_sem/figures/fig_5_1_architecture.pdf`, AFIG); the rest of the caption stays.

**P106 · Every citation number in the text (reference [1] deleted) · I4, J-cite · AMISC, final assembly**
NEW (instruction): after deleting reference [1] (P03), renumber the reference list so that [2] becomes [1], [3] becomes [2], and so on to [23], which becomes [22]; change every citation in the unchanged text the same way (for example [2] → [1], [5] → [4], [9, 10] → [8, 9], [21] → [20], [22] → [21], [23] → [22]). The new references are [23] to [28] (P91).
Note: every NEW line in this section already uses the final numbers; merge notes and agents' files keep the numbers they were written with (RF's [24], [25], RJ's [24] to [26] / our former [26] to [28], AREG's [29]).

### OLD strings checked against the extracted text

Every OLD and INSERT-anchor string above (153) was searched in `report_pages_7-23.txt` after normalising line-break
hyphens, quotes, dashes and the PDF's minus glyph, and ignoring spaces and hyphens (the extract drops many spaces).
**134 were found; 19 were not**, all for layout reasons or because the text is not in pages 7 to 23. None is a
misquotation. Checked by the assembly script on 28 Nov.

| Block | OLD | Why not in the extract |
|---|---|---|
| P03 | 3.26 crore health claims handled / 8% rejected outright / 53,184 complaints to the Ombudsman / 71% complaints … | descriptive OLD for the figure's four boxes; the extract interleaves the box texts ("3.26 crore 53,184 71% / 8% / health claims complaints to ..."); Figure 1.1, report page 7 |
| P20 | Executable PolicySpecs 130 (110 standalone hospitalisation) Structured policy records | table cells wrap across lines in the PDF, so the extract interleaves cells of adjacent columns; text on report page 10 |
| P20 | 18 exclusions, 145 non-payable items, 46 definitions | table cells wrap across lines in the PDF, so the extract interleaves cells of adjacent columns; text on report page 10 |
| P33 | 6 Sum- insured cap (+ bonus) 7 Deductible 8 Co-payment | figure box labels split over two lines and interleaved with box 5 ("6 Sum- / 5 Sub-limits insured cap 7 Deductible 8 Co-payment"); "(+ bonus)" is a separate line; Figure 5.2, report page 13 |
| P35 | and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and… | the extract sets the subscripts of D_lo and D_hi on the next line; sentence on report pages 13-14 |
| P44 | Design file committed | figure labels wrap inside the boxes and the extract interleaves boxes; Figure 6.1, report page 15 |
| P44 | Paid model call or training run | figure labels wrap inside the boxes and the extract interleaves boxes ("Design file Paid model call / committed or training run"); Figure 6.1, report page 15 |
| P44 | Result file + provenance stamp | figure labels wrap inside the boxes and the extract interleaves boxes; Figure 6.1, report page 15 |
| P44 | Marked withdrawn, kept | figure labels wrap inside the boxes and the extract interleaves boxes; Figure 6.1, report page 15 |
| P44 | holds / wrong | figure labels wrap inside the boxes and the extract interleaves boxes; Figure 6.1, report page 15 |
| P50 | Amount (Rs.) | rotated y-axis label, extracted reversed; Figures 7.1 and 7.2, report page 16 |
| P51 | Amount (Rs.) | rotated y-axis label, extracted reversed; Figures 7.1 and 7.2, report page 16 |
| P51 | Room Rs. 5,000/day above cap | category label split over two lines in Figure 7.2, report page 16 |
| P68 | seven bars, the last labelled "≥ +50%" at 176/176 (100%) | descriptive OLD for a figure (bar list), not quoted text; Figure 7.5, report page 19 |
| P97 | my ideas in my own words | front matter (pages 1 to 6) is not in the supplied PDF; OLD is the examiner's quotation |
| P98 | Regards, Daksh Chopra Amey Gautam | front matter, as above |
| P98 | patience, understanding and steady support, which sustained us through every stage | front matter, as above |
| P98 | shape Bima Sahayak from an initial idea into a carefully evaluated research prototype | front matter, as above |
| P101 | End-to-End Agentic AI ... for Bharat | title page, as above |

**Edit counts.** 106 edit blocks (P01 to P106). Superseded or rewritten in the final assembly (28 Nov): P01, P03,
P30, P33, P34, P35, P40, P49, P57 to P63, P65, P67, P68, P70, P71, P73, P74, P76, P78, P80, P84, P86, P88, P91, P92,
P94, P95, P96, P99, P100, P101 (36 blocks); new: P102 to P106 (5). Every NEW line is in Indian digit grouping and uses
the final citation numbers. AV3-1 to AV3-17 are in P34 (AV3-1), P33 (AV3-2), P84 (AV3-3), P57 (AV3-4), P58 (AV3-5),
P59 (AV3-6), P60 (AV3-7), P61 (AV3-8), P62 (AV3-9), P67 (AV3-10), P70 (AV3-11), P71 and P73 (AV3-12), P01 (AV3-13),
P88 (AV3-14), P94 (AV3-15), P104 (AV3-16) and P76 (AV3-17), each adapted to the owner's split where it concerns model
accuracy or the manual check. AREG's edits are in P33, P34, P49, P84 and P91; AMISC's in P03, P57, P58, P59, P62,
P63, P84, P91, P92, P99, P100, P101 and P102; RENC's in P40 and P95; RSLM's in P40, P62, P88, P92 and P103; AFIG's in
P60, P74 and P105.

## 3. New evidence

Every new or recomputed result from the review round. Provenance is as stamped in each file (`_provenance`), or as
the owning agent recorded it. All claims, bills and letters are synthetic. Total paid spend: **$10.38** (RP, cap
`R_review`); everything else $0, including every run added on 28 Nov after the owner's answers.

| Result | Path | Provenance (as stamped) | Cost (USD) | File |
|---|---|---|---|---|
| Fable 5.2 chain-of-thought on the 300 test claims: v1 295/300 = 0.983 [0.962, 0.993], v2_wait 298/300 = 0.993 [0.976, 0.998], v2_both 0.983; catastrophic 5 / 2; MAE Rs 2,334 / 560; 300 calls, 0 errors; batch turnaround 130 s (not per-call latency) | `results/b3_review_fable52_llm_cot.json`; rows `runs/b3_review/review_fable52_llm_cot/rows.jsonl` (gitignored) | design `62e63b1` committed before the call; run 2026-11-28T01:46Z, batch `msgbatch_019qbrvMrXk2woCNFQ1Lj3uv`; input `test.json` 9208db34f26c436e; no seed (models unpinned) | 10.38 | RP |
| Full test grid, 23 cells × 3 readings, with and without ambulance; McNemar families (50 and 55 pairs); PAL v. direct within model; Fable 5.2 method pairs | `results/b3_review_grid.json`; `reports/review/RP_tables.md` | `scripts/b3_review_grid.py`, commit `87c7864`; inputs keys_v2 27cde50b2621498c, rows main 74485d06, others d3d2b0da, others_sonnet46 d5a501be, reserve_fable52 aa7d0d58, review CoT 64bd89de | 0 | RP |
| Cost, tokens and engine time per claim, 28 arms (22 default + 5 effort + Fable 5.2 CoT); PAL effect per model; INR rate | `results/cost_latency_per_claim.json` | `scripts/cost_latency_per_claim.py`, commit `b3384402349f` (dirty: untracked outputs), branch `lead/rpaid`, 2026-11-28T01:48:35Z, 10 timing passes; committed `c87c701`. Supersedes RC's first run (`eefd3db340a4`, 30 passes, committed `eb3902f`: engine 0.099 ms, 0.628 ms with parse and gate); current file: 0.082 ms and 0.247 ms | 0 | RC, RP |
| Prompt identity check: keyword sheet reproduces all 1,200 B3 test prompts of `3b15a9f` (sha256 ba93a492...948412); token counts 30/30 equal to stored | `tests/test_describe_b3.py`; `src/bima/models/deduction_a1.py` (`sheet="keyword_b3"`, `9ad011b`) | — | 0 | RP |
| Per-arm exact, Wilson, catastrophic, MAE, cost on v1 / v2_wait / v2_both; McNemar between models (50, pre-specified; reproduces `b3_analysis.json`), within model (31, post hoc), effort (7, post hoc); top-arm errors | `results/review_b3_stats.json` | `scripts/review_b3_stats.py`, git `458b9fce55cc` (dirty only by the untracked output), 2026-11-28T01:43:43Z; inputs keys_v2 27cde50b2621498c, b3_rescore_medical 48c26eb05ec4c12d, b3_analysis 3eca487d0e3b1bc6, answer-key audit e16ad83f3acdfc27, row files as listed in RA | 0 | RA |
| Award lines: 15,305 = 3,254 + 11,441 + 508 + 57 + 40 + 5 | `results/review_award_lines.json` | `scripts/review_award_lines.py`, git `458b9fce55cc`, 2026-11-28T01:43:42Z; inputs awards.jsonl ec1a909cc828aad9, awards_recent.jsonl a305f9ac4b954fda, award_dedup b4df83f27a1502e5 | 0 | RA |
| Model IDs as sent, transport, API version, temperature, effort, max_tokens per run (Table A.2) | `reports/review/model_ids_table.md` | read from result files and code | 0 | RA |
| Silent-bug harness: 7 entries added (22-27, 29), each caught by its selector, checked one by one; 30 entries in `REVERTS` (31 since AV3 added entry 31, `e033788`) | `scripts/verify_silent_bugs.py` (`0cc01df`); tests `86606e5`, `a0c57d2`, `e6a077d`, `2004f28` | full harness run by the lead (31) | 0 | RA |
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
| **Added in the final assembly (28 Nov, after the owner's answers)** | | | | |
| keys_v3 for B3 and B7 (wording order); moved claims; RD comparison (identical) | `data/benchmarks/b3/keys_v3.json`, `data/benchmarks/b7/keys_v3.json`, `results/b3_rekey_order.json` | `scripts/b3_rekey_order.py`; locked set hashes checked; v1/v2 recomputed cap first equal `keys_v2.json` on 660 claims | 0 | AV3 |
| B3 analysis and review grid on v1 to v3_both (282-claim cells, answers on order-moved claims, four McNemar families) | `results/b3_rescore_v3.json`, `results/b3_review_grid_v3.json`, `reports/review/AV3_tables.md` | `scripts/rescore_b3_v3.py`; v1/v2 reproduce `results/b3_rescore_medical.json` and `results/b3_review_grid.json`; run digests stamped | 0 | AV3 |
| Review families and effort on v3 | `results/review_b3_stats_v3.json` | `scripts/review_b3_stats.py --v3`; v1/v2 reproduce `results/review_b3_stats.json` | 0 | AV3 |
| Cost and agreement on v3 | `results/cost_latency_per_claim_v3.json` | `scripts/cost_latency_per_claim.py --v3`; v1/v2 arms equal the committed file | 0 | AV3 |
| C3 on v3 (37/40) | `results/b3_handcalc_v3.json` | `scripts/handcalc_v3.py`; v1/v2 reproduce `results/b3_handcalc.json` | 0 | AV3 |
| A4 text in both orders (counts unchanged) | `results/a4_claims_eval_text_wording.json`, `results/a4_claims_eval_text_cap_first.json` | `scripts/eval_a4_claims_order.py`, seed 20261112 | 0 | AV3 |
| A2 personal estimate and A6 portfolio in both orders | `results/a2_personal_eval_v3.json`, `results/a6_portfolio_eval_v3.json` and the `_cap_first` files | `scripts/eval_reference_order.py`; cap first reproduces the committed summaries | 0 | AV3 |
| B7 on v1 to v3_both (payable exact; F1 pending re-priced letters) | `results/b7_rescore_v3.json` | `scripts/rescore_b7_v3.py`, seed 20261127; `runs/b7/SHA256SUMS` checked | 0 | AV3 |
| Gate on the 300 test claims, wording order (v1 and v2 gate) | `results/gate_error_types_v3.json`, `results/gate_error_types_v2gate_v3.json` | `scripts/gate_error_types.py`, seed 20261128; `--order cap_first` reproduces the earlier files exactly | 0 | AV3 |
| Gate on the October generator, controls, demo intervals, B4 drafts (wording order) | `results/gate_interval_position_v3.json`, `results/gate_v2_comparison_v3.json` | `--order cap_first` reproduces the `_v1icu` files exactly, seed 11 | 0 | AV3 |
| Section 7.5 re-scored on v3 | `results/b4_rescore_v3.json` | `scripts/rescore_b4_v3.py`, seed 11; v1 reproduces the stored summaries of all 14 arms | 0 | AV3 |
| June 2020 circular: quotes and pages; clause 4 and 7 sensitivity; re-parsed wordings | `results/review_areg.json` | `scripts/review_areg_evidence.py`; inputs hashed (circular `8b786b22`) | 0 | AREG |
| Re-parse effect on the standard basket; A3 market on the 110 after the re-parse | `results/spec_change_areg_28nov.json`, `results/a3_market_flags_110.json` | `scripts/measure_spec_change.py`; `scripts/a3_market_on_110.py` | 0 | AREG, AMISC |
| LLM timings in stored run records (pilot medians; B3 none) | `results/llm_latency_stored_runs.json` | `scripts/llm_latency_stored_runs.py` (`d4ee3b1`), tests `tests/test_llm_latency_stored_runs.py` | 0 | AMISC |
| Cost and engine time re-run (identical agreement and cost; engine 0.089 / 0.252 ms) | `results/cost_latency_per_claim_rerun_amisc.json` | `scripts/cost_latency_per_claim.py` at `b5de90f` | 0 | AMISC |
| Figure 1.1 search (CIO report OCR, 7,505 documents) and arXiv author lists | not committed (scratchpad); value file `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json` | RapidOCR 1.4.4; arXiv abstract pages fetched 28 Nov, 2-s gap | 0 | AMISC, AFIG |
| Legal encoders on the B6 human test set | `results/b6_legal_encoders.json` | commit `80054d710389`, bootstrap seed 20261127; design `32ef972`; weights deleted after scoring (sha256 kept) | 0 (local GPU, 198 min) | RENC |
| Local open models on the B3 test claims | `results/b3_local_slm.json` | `scripts/run_b3_local.py`, seed 0, prompt commit `0f1b94f`; design `9d5a0ce`; Phi-3.5 PAL complete (300/300) | 0 (local GPU) | RSLM |
| Report figures (12, PNG and PDF, Indian grouping) | `docs/paper/end_sem/figures/` and its `README.md` | `scripts/make_report_figures.py` (defaults `--keys v2_wait --beside v3 --stage-keys v3 --b4-keys v3`); README lists every input's SHA-256 | 0 | AFIG; final assembly |
| Hugging Face revision 484d3b4, robots.txt 404 | `results/review_ahf_hf_card.json` | `scripts/review_ahf_hf_card_record.py` | 0 | AHF |

Paid spend in the review round stays **$10.38**; no API call was made after the owner's answers.

## 4. Viva answer sheet

The six priority questions first, then the next most likely. Each answer is 2 to 5 sentences with its evidence.

**1. What independent standard was the engine checked against?** None outside the project: the reference answers are the engine's output, so its 100% holds by construction, and the LLM scores measure agreement with our rule set (Section 3, implementation agreement). Three checks do not come from the engine code. Both authors worked 40 test claims independently and by hand, then adjudicated their differences; in the rule order their sheets stated the engine agreed on 40 of 40 (medical match), and in its current order on 37 of 40, the three differences coming from the order alone (`results/b3_handcalc.json`, `results/b3_handcalc_v3.json`). Every rule cites IRDAI text (18/18 exclusion codes, 145/146 annexure items plus the ambulance rule, the June 2020 circular's clauses with pages), and on 80 real Ombudsman awards the engine agreed with the insurer on 5 of the 11 that can be recomputed and with the Ombudsman on 5. The manual check is independent of the engine's arithmetic and implementation; the authors set the rules, so it does not test the rule design. (RA, RAW, AV3, AMISC)

**2. Why weren't the health awards used to test the engine?** After the review we did, under a design committed before any award was read (`reports/review/A2_design.md`). Of 80 sampled health awards only 11 state enough to recompute the disputed deduction (1 of 30 drawn from all 3,254, 10 of 50 drawn from awards that mention a deduction); the rest give amounts without the rule or bill heads (19), turn on fact or medical judgement (17), or rest on rules the engine does not encode, mainly reasonable and customary charges (13). No award states a UIN, and 67 of 80 concern 2005 to 2014 public-sector Mediclaim versions not in the library. On the 11, the engine matched the insurer in 5 and the Ombudsman in 5, and each gap has a named cause. One annotator, a coding agent, classified the awards with a verbatim quote per value that a script checked; there is no second annotator, so no kappa. (RAW, AMISC)

**3. Isn't the gate's lower bound just the engine's answer?** On the 176 claims of Section 7.4, yes: the lower end was within Rs 0.39 to 0.66 of the engine's payout on all of them, because their single policy template fixes every deduction the gate treats as uncertain (`results/gate_interval_position.json`; the same in the engine's current order, `results/gate_interval_position_v3.json`). That is why every −1% underpayment was flagged and 71 of 72 room-cap claims let a +1% overpayment through; the paper states this and frames it as intended, since underpayment is the policyholder's risk. It is not true in general: on the 300 varied test policies the median interval is 52% of the bill wide, a −1% underpayment is flagged on 39 of 246 claims, and missed sub-limits (0/54), missed proportionate deductions (0/62) and the earlier cap-first order (2/18) are mostly not caught (`results/gate_error_types_v3.json`). A tighter variant that catches all 21 error types collapses to the engine's payout, so we report it only as a recomputation check. (RB, AV3)

**4. Where does the stage order come from, and does it break on super top-ups?** No IRDAI document we hold prescribes an order, so the engine follows the policy wordings that state one: all 30 readable assessment-order clauses (Care and Niva Bupa) take the deductible, and 28 the co-payment, before the claim is deducted from the sum insured (`results/review_rd.json`). Since 28 Nov this is the engine's default for every policy: deductible, co-payment, then the sum-insured cap, with a super top-up's deductible counted over the policy year. The examiner's case (sum insured Rs 10 lakh, deductible Rs 5 lakh, bill Rs 12 lakh) gave Rs 5,00,000 in the old order and now pays Rs 7,00,000 on any policy. The old order is kept to reproduce the earlier keys; it changes 18 of 300 test answers, all upwards (`results/b3_rekey_order.json`). The language models and our manual check were given the old order, so Section 7.2 reports both: in the prompt's order Fable 5.2 agrees on 99.7%, in the current order on 93.7%, and on the 282 claims the order does not move the scores are identical; 944 of 1,080 stored answers on the moved claims follow the prompt. (RD, AV3)

**5. What does this cost per claim, and how fast is it?** The engine makes no API call; it takes 0.08 ms per claim on a desktop CPU, or 0.25 ms including parsing the policy specification and running the gate (median of 10 passes, `results/cost_latency_per_claim.json`). The language-model configurations cost US$0.0003 to US$0.0395 per claim at batch prices, Rs 0.03 to Rs 3.72 at Rs 94.04 per US$; standard interactive pricing doubles this, and PAL costs 1.5 to 6.1 times direct. We did not measure model latency on the test runs, because they went through the batch interface, which reports no time per request; the only per-call timings we hold are from a 3-claim pilot on 22 October, with medians of 6 to 11 s per call, which we quote only as an order of magnitude (`results/llm_latency_stored_runs.json`). Local 7B models cost nothing per call but took 1 to 2 s (direct) and about 30 s (PAL) per claim on a shared GPU and agreed on at most 12.7% (`results/b3_local_slm.json`). (RC, RP, AMISC, RSLM)

**6. Are 7.2 and 7.5 measuring the same thing?** No. 7.2 asks whether a model can compute the payout; 7.5 asks whether a checker detects a payout that is incorrect. They also use different models and claims: 7.2 uses the November models with four methods on the 300 B3 test claims, while 7.5 uses chain-of-thought drafts from the September study by Haiku 4.5 and Gemini 2.5 Flash-Lite on 100 claims from the earlier generator. The two sections also sit on different sides of the owner's split: 7.2 scores the models in the rule order they were given, and 7.5 checks the gate, part of the product, against the engine's current order, which moves 2 of the 100 claims (`results/b4_rescore_v3.json`). So 7.5 leads with detection (40 of 55 and 44 of 50) and false alarms (0 of 95), and the replacement gains are reported only as an upper bound. (RC, AV3)

**7. Who did the manual verification, and does that make it independent?** Both authors worked the 40 claims (and the 300 C4 clauses) independently and by hand, then adjudicated their differences; their submitted figures agreed on all 40 (`reports/B3_handcalc.md`). The engine's code was written by coding agents under our direction, so the check is independent of its arithmetic and implementation. We set the rules the engine follows, so it is not independent of the rule design; the paper keeps that as a limitation. For the clause labels the two of us disagreed on 30 of 300 clauses (kappa 0.488 to 0.893), which shows the label sets are not copies. (RA, AMISC)

**8. Is Fable 5.2 the best configuration, and what does it do without PAL?** No test supports "best". In the prompt's order Fable 5.2 scores 99.7% direct, 99.3% with chain-of-thought and 99.3% with PAL; its three methods differ by at most 2 claims (adjusted p = 1.0), and McNemar with Benjamini–Hochberg over 55 pairs does not separate it from Opus 5.5 with PAL (p = 0.13) or chain-of-thought (p = 0.08); with direct answers it is ahead of Opus 5.5 (p < 0.001). These comparisons are the same in the current order (`results/b3_review_grid_v3.json`). PAL costs 2.9 times direct for Fable 5.2. Structured JSON was not run: the API account had no credit left. (RA, RP, AV3)

**9. How does the gate do on realistic errors, and are the 4,000 controls independent?** The 4,000 are distinct claims (20 seeds × 200 from the first generator), so the 0.096% bound is right for claims, but they all use one policy template, so it says nothing about other policies. On 21 structural error types applied to the 300 varied test claims under a committed plan, the gate catches errors that cross a hard rule (paid repudiations 25/25, wrongful repudiations 246/246, sum-insured exhaustion 10/10) and misses errors inside the policy's uncertain band. After fixes made in this review (zero payouts, ICU excess, an ICU stay billed on the room head), it raises no false alarm on 7,220 correct payouts. This is why the engine computes the payout and the gate only checks consistency. (RB, AV3)

**10. What is agentic, and what evidence is there for Indian users?** One component decides its own next step: the orchestrator model chooses which tool to call, records profile values and asks follow-up questions (at most 5 tool rounds). It did not meet its pre-specified criteria in three tests, so the shipped default is the template path. Evidence for Indian users is synthetic Hindi and Hinglish dialogues and questions and 30 real voice clips (28 of 30 answered as typed, 14 of 15 in Hindi); there is no user study, which is why the title no longer says "Agentic" or "for Bharat". (RF)

**11. Could a model that runs offline on a laptop do this?** Not at 4 to 8 billion parameters. With the same prompts, greedy decoding and 4-bit weights on the same 300 claims, the best local configuration, Qwen2.5-7B-Instruct with PAL, agreed on 38 of 300 (12.7% [9.4, 16.9]); Mistral-7B-Instruct-v0.3 and Phi-3.5-mini were at 0% to 2%, and most of their PAL programs failed to run (`results/b3_local_slm.json`; Phi-3.5 PAL: 2.0% [0.9, 4.3] (6/300)). The deterministic engine runs on the same laptop with no model at all. (RSLM)

**12. Why ModernBERT-large for the clause flags, not a legal-domain encoder?** We trained InLegalBERT and Legal-BERT with the same recipe (same silver data, hyperparameters, epoch selection on silver labels, five seeds; design committed first). On the 186 adjudicated human test clauses they reached macro-F1 0.283 and 0.264, against 0.347 for ModernBERT-large, and neither found any of the 7 hidden-limitation clauses; with so few positives the differences are uncertain, but nothing favours the legal encoders (`results/b6_legal_encoders.json`). The same ordering held for entailment (ModernBERT-large 0.727, InLegalBERT 0.696, Legal-BERT 0.695). (RENC)

**13. Does the engine apply IRDAI's June 2020 norm on proportionate deductions?** Partly, and it says where it does not. The circular (clause 4, p. 1) keeps pharmacy and consumables, implants and devices, and diagnostics out of the associated medical expenses, for products filed from 1 October 2020 and renewals from 1 April 2021 (clause 8, p. 2); it is listed as superseded in the 2024 Health Master Circular. Where a wording carries the 2020 definition the parser reads it (20 of 130 documents); otherwise the engine spares pharmacy, consumables, implants and ambulance and its warning states the payable with diagnostics spared too. It never scales the ICU charge itself, and for a record silent on ICU stays it keeps the deduction and warns with the amount without it (owner's decision; `results/review_areg.json`). (AREG)

Further prepared answers, by finding: F1 to F9 and I2, I3 in `RF.md`; pass^3, "pre-registered", silent failures and the component names in `RJ.md`; the holdout set in `RA.md`; the differential-billing and Figure 7.2 questions in `RD.md` and `OWNER_AREG.md`; the laptop build and B7 letters in `S1.md`; the corpus collection and robots.txt in `OWNER_AHF.md`. If asked about GBM for settlement: settlement is rule arithmetic, not a learned mapping, so a gradient-boosted model is not a sensible baseline and was not run (addendum §1c).

## 5. Terminology table

RJ's full table (86 rows, unchanged order) with the other agents' rows merged in: where another agent changed the
same term, its file is added in the last column and, if its NEW differed, the row gives the merged choice. Rows
after RJ's are terms only other agents changed. One row is the assembler's (one pair of terms for the two key sets).

| # | Old | New | Reason | Changed by |
|---|---|---|---|---|
| 1 | hand checks; hand check | manual verification | Informal; "manual verification" is the usual term in evaluation sections. | RJ, RA, RF |
| 2 | worked by hand without a model | manually computed reference values, without model assistance | States what was produced (reference values) and how. | RJ, RA |
| 3 | single reader | both authors worked the items independently and by hand, then adjudicated their differences | Record N-C3-1b to 1d. If the case ever comes up: "single annotator; inter-annotator agreement could not be computed". | RJ, RA |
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
| 53 | ~~2,61,000 / 1,48,275 / 2,12,850 (Indian grouping) → 261,000 / 148,275 / 212,850~~ | **Indian grouping kept: Rs 2,61,000 / Rs 1,48,275 / Rs 2,12,850** | Superseded 28 Nov: the owner chose Indian digit grouping and "Rs" for the text and the redrawn figures (`OWNER_ANSWERS_28NOV.md` §4); RJ's conversions are dropped. | RJ; owner |
| 54 | 3.26 crore | ~~32.6 million~~ (dropped) | The box is dropped from Figure 1.1: no document on disk has the figure (owner §4, AMISC). | RJ; AMISC |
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
| 100 | the order a third-party administrator uses / a fixed order (stages 6 cap, 7 deductible, 8 co-payment) | the wording order: 6 deductible, 7 co-payment, 8 sum-insured cap | Owner decision 28 Nov; follows the wordings that state an order | AV3 |
| 101 | current reference answers (medical match) | Section 7.2 and C3: "the prompt's order" (v2_wait: cap first, medical match) with "the engine's current order" (v3) beside; engine, gate, 7.5: the current order | Owner's split by section, 28 Nov | AV3; final assembly |
| 102 | keyword match / medical match (Table 7.1 columns) | prompt's order / current order / 282 claims the order does not move; keyword match moves to Table A.4 | Same | final assembly |
| 103 | "IRDAI's June 2020 norm, as policy wordings reproduce it" | "IRDAI's June 2020 norm (clause n, p. n [28])" | The circular is now held and cited directly | AREG |
| 104 | "read by hand" (80 awards) | "read and classified once, by a single annotator, a coding agent working under the authors' direction" | The record says agent RAW read the awards | AMISC |
| 105 | "Daksh wrote the engine" | "the code was written by coding agents under the authors' direction" | Owner §1 | AMISC |
| 106 | "not run" (Fable 5.2 structured JSON) | "not run (no API credit)" | Owner §2 | AMISC |
| 107 | "not recorded" (LLM latency) | "not measured" | The batch interface reports no time per request; nothing was measured that could have been recorded | AMISC |
| 108 | manual, by the two authors working independently (AMISC's draft) | both authors worked the items independently and by hand, then adjudicated their differences | `OWNER_NOTE_HANDCHECKS.md` | owner |
| 109 | (number format, whole paper) | Indian digit grouping and "Rs" (Rs 2,61,000; Rs 1,48,274.50) in the text, tables and figures | Owner, 28 Nov; matches the figures drawn by `scripts/make_report_figures.py` | owner |

**Number format.** The owner chose Indian digit grouping and "Rs" for the paper (28 Nov). Every NEW line in section 2
uses it, the figures use it, and rows 53 and 54 of RJ's table are superseded. Numbers below 1,00,000 read the same in
both systems.

## 6. Blocked items

Status of every item that was in this list, after the owner's answers (`OWNER_ANSWERS_28NOV.md`) and note
(`OWNER_NOTE_HANDCHECKS.md`) of 28 Nov. RESOLVED: done with evidence. CLOSED BY OWNER: decided by the owner, nothing
left to do. OPEN: still to be done.

| # | Item | Status | How |
|---|---|---|---|
| 1 | The one rule (a sheet's disease words mean the disease) and the description of the hand checks | RESOLVED | Settled by the owner; both authors applied it when they adjudicated 00093 and 00003. The paper says "both authors worked the items independently and by hand, then adjudicated their differences" (P58, P62, P84, P100); the only limitation kept is rule design. A non-author reader: closed by owner (none). |
| 2 | API credit: Fable 5.2 structured JSON, timed latency sub-run | CLOSED BY OWNER | Not run (no API credit; no more paid calls). Table 7.1 marks the cell "not run (no API credit)"; latency "not measured" with the pilot medians (P57, P59, P62, P92). |
| 3 | Front matter | RESOLVED | Suggested wording kept (P97, P98, P100, P102); the pages themselves are not part of this review (owner's note). |
| 4 | Title | RESOLVED | "Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims" (P101). |
| 5 | Figure sources | RESOLVED | `scripts/make_report_figures.py` draws all 12 figures from result files, in Indian grouping, on the owner's split (P03, P22, P31, P33, P36, P44, P50, P51, P55, P60, P68, P74, P105). |
| 6 | Figure 1.1 sources | RESOLVED | 32,655 health complaints (CIO, p. 40); 53,184, 71%, 3.26 crore and 8% dropped; reference [1] deleted and citations renumbered (P03, P106). |
| 7 | CIO probe and datasheet wording; N3 | RESOLVED / CLOSED BY OWNER | Wording and robots.txt fixed on the Hub (revision 484d3b4). N3: the release stays as published for now (owner, 28 Nov; P86). |
| 8 | Repository availability | RESOLVED | Private, available to the examiners on request, release tag v1.2 (P99); the lead fills the tag. |
| 9 | References [25] to [27] | RESOLVED | Author lists checked against arXiv; venues and years as the owner gave them (P91). |
| 10 | The June 2020 circular | RESOLVED | Held and quoted with pages; cited as [28] (P34, P49, P84, P91). |
| 10b | Insurance Products Regulations 2024; Health MC 2024 English annexure | OPEN | Not supplied, so not checked. Whether the 2020 norm is carried into 2024 and A7's minimum-cover check stay "not checked". |
| 10c | Clause 7 as the default for records silent on ICU stays | CLOSED BY OWNER | Not applied; the warning stays (P34, P84). |
| 11 | Wording order as the default for all policies | RESOLVED | Yes (owner); keys_v3; split by section (P30, P33 to P35, P57 to P62, P104). |
| 12 | Second reader for the 80 awards | CLOSED BY OWNER | Single annotator (a coding agent), stated in P63 and P84. |
| 13 | The 4 Care Health documents | CLOSED BY OWNER | Stay unclassified; P23 as written. |
| 14 | Non-payable matcher vocabulary | CLOSED BY OWNER | No change; limitation in P84 item 3. |

**Still open.**
1. The IRDAI (Insurance Products) Regulations 2024 and the Health MC 2024 English annexure were not supplied, so
   whether the June 2020 norms were carried into the 2024 framework is not checked (item 10b).

Done by the lead on 28 Nov: the final suite, one full `python scripts/verify_silent_bugs.py` (31 of 31), tag v1.2,
the Phi-3.5-mini PAL cell completed (6/300) and the B7 letters re-priced in the wording order (N-B7-10).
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
  (00003 confirmed, letters re-priced; the disease reading was later settled by the owner).

AHF (owner items 5.3 and 5.4, 28 Nov, `lead/ahf`): HEADLINE N-B9-3 (Hub revision `484d3b4`) and a note on N-B9-2;
PAPER_FACTS release paragraph; LIMITATIONS item 30 rewritten; here P86 (AHF-1 merged), P99 (revision 484d3b4), the
H2 row, a §3 evidence row and §6 item 7 (Hub part resolved, N3 still open). `TASKS.md` row "Datasheet
"rate-limited" wording" is left for the lead to close.

Final assembly (28 Nov, `lead/final`): the records rows of OWNER_AV3, OWNER_AREG, OWNER_AMISC, RENC, AFIG and AHF's
leftovers were applied (HEADLINE section "Owner answers of 28 Nov 2026 applied", with a table of which reading is main
for each paper section; N-AV3-1 to N-AV3-7, N-C3-1f, E5c, E6b, G9c, G10c, G14, B4-1c, N-B7-9, N-AREG-1 to N-AREG-4,
V1-5d, N-C3-lat, N-B6-16, N-B6-17, RSLM-1; PAPER_FACTS §20e; LIMITATIONS Track A 19 to 21, Track B 36 and 37 and
updates; PROGRESS, TASKS, FEATURES, REPORT_FOR_REVIEW L3). AV3's proposal to mark the v2_wait rows superseded was not
applied, because of the owner's split. Statements that Amey's statement was pending were removed after
`OWNER_NOTE_HANDCHECKS.md`.
