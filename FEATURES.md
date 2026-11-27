# FEATURES — the completion contract

Every feature from the original brief, with its status. Nothing is dropped
silently: a row ends as **built**, **built (workaround)**, or **out of scope**
with a written reason that the reviewer has agreed.

Statuses: `built` · `built (workaround)` · `out of scope`. The voice and A1
step-5 rows were set by the lead on 28 Nov after `lead/voice` and
`lead/a1-evals` merged. The B6/C4 stream (`lead/b6`) merged into
`lead/integ` while this was prepared; its rows below are written from
`reports/B6_dicey_terms.md` on that branch.

Last updated: 28 November 2026 (lead/a8, A8 final pass part 1), checked against
the repository at `main` `2869933` plus the lead/a8 commits. Evidence names the
report and the `reports/HEADLINE_NUMBERS.md` row; where a feature has no
HEADLINE row, the report section is the evidence and the cell says so. Every
bill, schedule, letter, household and illustration measured is synthetic.

| # | Feature | Status | Evidence (report; HEADLINE) | Tag | Tests | Demo step |
|---|---|---|---|---|---|---|
| 1 | Vernacular voice input | **built.** Speech to text (Sarvam `saaras:v4`) and read-aloud (`bulbul:v4-flash`) through the server, English and Hindi, key never in the browser, every call charged to the shared ledger first (refused without one), honest fallback to the text box. On the 30 real clips the transcript led to the typed question's answer on 28/30 after the number-word fix (Wilson 0.79–0.98; was 24/30). Domain adaptation of whisper-medium on synthetic speech of common questions, evaluated on the held-out real clips: 24 → 27/30, script WER 0.191 → 0.058, the gain all on Hindi; it does not beat Sarvam + normaliser, so it is a research artefact, not shipped | `reports/A1_voice.md` (official re-score, 28/30), `reports/A1_voice_adapt.md`, `docs/MODEL_CARD_voice_adapt.md`; HEADLINE N-V-1..6 and the A1 voice rows | — | `test_api_voice.py`, `test_voice_ledger.py`, `test_assistant_numwords.py` | "A1 · Ask about a policy" (voice beat; figure marked for the lead) |
| 2 | Read the policy | **built**: 214 PDFs → 205 distinct → 130 parsed, 110 standalone hospitalisation (L6); field precision 46/50 = 0.92 [0.81, 0.97] (Claude-reviewed, not by hand); the user picks theirs by UIN or name, the schedule is read with page and line for each value, a wording PDF can be parsed in memory where `pymupdf` is installed. Schedule reader measured on synthetic schedules only | `reports/V1_step1_parse.md`, `reports/L6_library_restated.md`, `reports/A2_personal_estimate.md`; HEADLINE V1-1c, V1-3, N-SPEC-1 | `v0.4-my-policy` | `test_wording_spec.py`, `test_personal_policy.py`, `test_library_l6.py` | "A2 · My policy" |
| 3 | Read the bill | **built (synthetic bills only)**: text, text PDF, or a photo/scan read by Gemini 2.5 Flash-Lite (B7's recommended reader, online, ledgered) with OCR + rules as the offline fallback; lines confirmed by the user before anything is computed; reconciliation reported, never repaired. Text path: 140/140 test bills paid exactly (scored twice: before and after dev-set fixes). Images, no confirmation step: payout exact 16/20 clean, 16/20 scan, 14/20 poor. No real bill has been read | `reports/A4_claim_understander.md` §5, `reports/R7_synthetic_bill_reading.md`, `reports/B7_readers.md`; HEADLINE E5, N-A4-IMG, N-B7-2, N-B7-5 | `v0.5-my-claim` | `test_bill_lines.py`, `test_bill_reader.py`, `test_bill_vision.py`, `test_demo_claim.py` | "A4 · My claim", "A4b" |
| 4 | Predict deductions before admission | **built**: V0 (typed-in policy) and A2 (the user's own library policy plus schedule; skipped fields priced both ways; dated waiting-period flags), and the procedure picker from the published CGHS/PM-JAY schedules on the user's policy. 30/30 synthetic users exact against an independent calculator [0.89, 1.00] | `reports/V0_pre_admission_estimate.md`, `reports/A2_personal_estimate.md`, `reports/LEAD_product.md` §2; HEADLINE E6 | `v0.2-estimate`, `v0.4-my-policy` | `test_estimate.py`, `test_personal_estimate.py`, `test_mypolicy_procedure.py`, `test_demo_mypolicy.py`, `test_demo_product.py`, `test_demo_screens.py` | "A2 · My policy", "A2b", "V0 · Before admission" |
| 5 | Faster cashless pre-authorisation | **built (workaround)**: W2 pack (IRDAI Part C filled from the policy, nothing guessed; flags, checklist, expected amount), on the user's own policy from "My policy" (screen tab "On my policy") or on typed-in terms. A pack the patient hands over, not NHCX (out of scope below) | `reports/V0_pre_admission_estimate.md`, `reports/LEAD_product.md` §1; HEADLINE: no row (figures pinned by tests) | — | `test_preauth.py`, `test_api_mypolicy.py`, `test_demo_product.py` | "W2 · The pre-authorisation pack" |
| 6 | Fight denials: entailment, win chance, precedents | **built**: on the letter screen as **model estimates, never a decision**: past awards on the disputed grounds (Wilson intervals), the B2 outcome model's calibrated win chance with its sensitivity to non-merits inputs, and the A3 entailment model's reading of each offered precedent (precomputed, 458 of 460 offerable awards). Precedents stay BM25 (recorded decision: the dense retriever's lead was not tested) | `reports/A5_appeal.md` §6; HEADLINE N-A5-WIN, N-A5-ENT, B2-2, B1-1, N-B6-3 | — | `test_appeal_estimates.py`, `test_api_models.py`, `test_demo_appeal.py` | "A5 · Appeal" (model estimates) |
| 7 | Appeal letters up to the Ombudsman | **built**: rules from the primary source, eligibility in plain words, fact sheet (disputed v. conceded deductions), fact lock and argument check, both letters, Word and PDF (Noto Sans and Noto Sans Devanagari embedded, Hindi shaped by HarfBuzz), claim number read from the settlement letter, bill → claim → appeal with nothing retyped. Template by default; live model client wired (Haiku 5.5, pre-registered, passes P1–P6 on 46 letters). Fact lock as a detector micro F1 0.997 [0.994, 0.999]; claim number F1 1.000 (174/174). Owner's read of 30 model letters: 16 fine, 8 wrong argument, 6 wrong fact | `reports/A5_appeal.md`, `reports/A5_live_letters.md`, `reports/A5_letter_review.md`; HEADLINE N-A5L-1, N-A5-FL, N-A5-CN, N-C7-1 to N-C7-3 | `v0.6-appeal` | `test_appeal_*.py`, `test_api_claim_appeal.py`, `test_demo_appeal.py`, `test_eval_claim_number.py` | "A5 · Appeal" |
| 8 | Audit the bill, catch proportionate deduction | **built**: from the user's own bill and policy, each insurer deduction classified (consistent / not supported / unclear), the claim form filled from known data; the engine applies the policy's exclusions (all 18 IRDAI codes under test). Wrongful-deduction F1 0.996 [0.986, 1.000] (TP 116, FP 0, FN 1) | `reports/A4_claim_understander.md`, `reports/03_verification.md`, `reports/A0_engine_fixes.md`; HEADLINE E5, E5-F1 | `v0.1-demo`, `v0.5-my-claim` | `test_api_adjudicate.py`, `test_claim_audit.py`, `test_demo_smoke.py`, `test_engine_exclusions.py`, `test_engine_icu.py` | §1, §4, "A4 · My claim" |
| 9 | Underinsurance check | **built**: A6 health underinsurance in rupees on the household's `personal_basket` (CGHS 2020 rates × price level, sensitivity at 2× and 3×), you-pay ranges where two policies overlap (the IRDAI circular leaves the split open), gaps and waiting periods by member; life cover against an income multiple the user sets (no default, no rule cited). 100/100 synthetic households exact against an independent calculator [0.963, 1.000]; 411/411 basket claims | `reports/A6_my_policies.md`; HEADLINE N-A6-1 | — | `test_portfolio_check.py`, `test_portfolio_rules.py`, `test_demo_portfolio.py` | "A6 · My policies" |
| 10 | ULIP / endowment mis-selling and true cost | **built (workaround)**: A7 benefit-illustration parser and a manual form, IRR in each illustrated scenario (14/14 within 1e-7 of Excel's IRR), term plus index fund comparison and break-even term premium, charges breakdown, red flags tied to regulation or W5 award evidence, LifeSpec for 821 documents. Workaround: no real filled-in illustration was available, so the parser is measured on synthetic illustrations in IRDAI's layout only (126/126 round trip); mis-selling is sourced rules, not a model (out of scope below) | `reports/A7_ulip.md` (Evaluation), `reports/W5_misselling_research.md`; HEADLINE W5r-1, W5r-2, N-B4-L2 (LifeSpec); no A7 HEADLINE row | — | `test_ulip_*.py`, `test_demo_ulip.py` | "A7 · ULIP and endowment true cost" |
| 11 | Insurance Q&A copilot | **built**: A1 "Ask about a policy" (cited clause answers in English and Hindi, abstains when the policy is silent, engine scenarios at the user's sum insured) and "Find a policy" (conversation that fills a needs profile with each value's source, fit report on the 110 by a user-chosen criterion, no ranking by judgement, notice on every reply). Offline templates; model path (Haiku 5.5 / Sonnet 5.5) checked by the same lock, 18/18 pilot replies passed. Step-5 evaluations (pre-registered): shortlist and basket match an independent script (basket 100/100; eligibility "not eligible" F1 0.975 v. the script, 0.991 v. adjudicated truth); dialogues slot accuracy 0.97 with a model, 0.66 template; explainer field+Hindi accuracy 0.975 with a model, 0.740 template. Neither orchestrator model passes P1–P10 (both fail "describes the fit report"), so the template path stays the default and the model is opt-in | `reports/A1_advisor.md` §§1–3, `reports/A1_eval_prereg.md`, `docs/ADVISOR.md`; HEADLINE N-A1-1..15 | — | `test_api_assistant.py`, `test_assistant_*.py`, `test_advisor_*.py`, `test_demo_smoke.py`, `test_demo_screens.py` | "A1 · Find a policy", "A1 · Ask about a policy" |
| 12 | Portfolio dashboard | **built**: A6 "My policies": several policies per household, renewals with days left, premiums where known ("not stated" otherwise), overlaps, gaps, the health and life figures of row 9 | `reports/A6_my_policies.md`; HEADLINE N-A6-1 | — | as row 9 | "A6 · My policies" |
| 13 | Rebroking | **built (workaround)**: W4 porting advisor: the application window from the policy's own clause (page and quote), waiting periods served and left on the new policy, the restart on an increase, credits, the basket on both; no sale, no ranking. Portability clause in 68/110 wordings | `reports/W4_porting.md`; HEADLINE W4-1b, W4-2 | — | `test_porting.py`, `test_api_porting.py`, `test_porting_checklist.py`, `test_demo_screens.py` | "W4 · Switching and porting" |
| 14 | Comparison from AA / ABHA data | **built (workaround)**: A6 takes the user's own uploaded or pasted schedules, read in memory and never stored, in place of AA/ABHA (out of scope below). Upload reader F1 1.00 on its own three synthetic layouts; on a wording its patterns were not written for, health 0.36, life 0.46 (precision 1.00) | `reports/A6_my_policies.md`; HEADLINE N-A6-2 | — | `test_portfolio_documents.py` | "A6 · My policies" |
| 15 | Insurer scorecard | **built (workaround)**: W1 from published data only: insurers' own NL-37/NL-39 returns (L7 polite crawl, 18 insurers read, figures on 13 of 61 census cards), CIO Ombudsman statements, our award corpus, each figure with period, page and source; alphabetical, never ranked. Care and Star NL figures held back (their sites refused the crawler; listed for the owner to download by hand) | `reports/W1_scorecard.md`; HEADLINE W1-1b, W1-2b, W1-3 | — | `test_scorecard_*.py`, `test_api_scorecard.py`, `test_demo_screens.py` | "W1 · Insurer scorecard" |
| 16 | Problem clauses in policy wordings | **built (workaround)**: A3 "Terms to watch": (1) market comparison against the 123 in-patient policies (flag when worse than ≥ 75% of those stating the term); (2) the B6 clause model on every clause: every wording flag is shown as possible; none supported (on two people's labels, by grouped cross-validation, no kind reaches 0.80 precision; human test macro-F1 0.36, no better than the LLM pre-labels 0.35 or Sonnet 5.5 zero-shot 0.40); (3) Ombudsman dispute evidence per ground with redacted award excerpts; clarity detectors (V1). The workaround: the market comparison and the evidence carry the screen; the model only lists possibilities | `reports/B6_dicey_terms.md`, `docs/TERM_FLAGS.md`; HEADLINE N-B6-8, N-B6-11, N-B6-12, N-C4-1, N-B6-3, V1-6 | — | `test_terms_market.py`, `test_api_terms.py`, `test_scores.py`, `test_demo_screens.py` | "A3 · Terms to watch" |
| 17 | Score for every policy | **built**: on the 110 standalone hospitalisation products (L6): clarity 110/110, coverage 32/110 (78 state no room-rent rule, reported as not available, not zero), 11 distinct coverage scores; 130 stay "parsed" | `reports/L6_library_restated.md` §2, `reports/V1_scores.md`; HEADLINE V1-7c | — | `test_scores.py`, `test_library_l6.py`, `test_demo_screens.py` | "V1 · Policy scores" |
| 18 | Synthetic hospital bills | **built**: `bima.synth.bills`; B7's 200 cases, 600 images and 87 letters with injected wrongful deductions are generated from it | `reports/R7_synthetic_bill_reading.md`, `reports/B7_design.md`; HEADLINE N-B7-1 | `v0.1-demo` | `test_wording_and_synth.py` | — |
| 19 | Our own benchmarks | **built**: B3 stratified claim sets (300 test / 60 dev / 100 stress, hashed) with answer-key audit, A3 health v3 (5 test books), B7 claim-understander benchmark (200 cases); hand checks C1, C2, C3 and C7 imported (C3: engine v. two people's hand calculation 40/40 each), C4 (Daksh v. Amey kappa 0.49 to 0.89 on the five flags with more than one positive; 30 clauses on the adjudication list, the one human task left); F1 table across tasks | `reports/B3_results.md`, `reports/B2_A3_v3_results.md`, `reports/B7_design.md`, `reports/F1_TABLE.md`; HEADLINE N-B3-1 to N-B3-10, N-A3-1 to N-A3-10, N-B7-1, N-C3-1b, N-C2-1, N-R6-10, N-C4-1, N-C4-2 | `v0.1-demo` | across the suite | — |
| 20 | Deterministic engine and verification gate | **built**: engine exact on 150/150 A1 claims; the two-sided gate catches 704/704 under-payments (the old gate 0/704); thirteen metamorphic relations, ten with a planted-mutant test | `reports/03_verification.md`, `reports/A0_engine_fixes.md`; HEADLINE E1, E2, E3, G1 | `v0.1-demo`, `v0.3-engine-fixes` | `test_claims_engine.py`, `test_gate.py`, `test_metamorphic.py`, `test_demo_smoke.py` | §1 to §5 |
| 21 | Bima Sugam integration | **out of scope**: no public API exists | — | — | — | — |

---

## The November feature analysis (plan section 1.3), final

The seventeen rows of the 11 November plan, with where each ended.

| # | Feature | Plan said | Final |
|---|---|---|---|
| 1 | Advisor chatbot with voice | Not built | **Built** (rows 1, 11): Find a policy, Ask, voice; step-5 evaluated (template default, model opt-in); voice 28/30, adaptation evaluated and not shipped |
| 2 | Policy explainer Q&A | Not built | **Built** (row 11) |
| 3 | Flags for bad or dicey terms | Partial | **Built (workaround)** (row 16): market comparison and evidence; every model flag shown as possible, none supported (`reports/B6_dicey_terms.md`) |
| 4 | Personalised pre-hospitalisation estimate | Partial | **Built** (row 4), with the procedure picker |
| 5 | Pre-authorisation pack | Built (W2) | **Built (workaround)** (row 5); the pack screen now runs on the user's own policy |
| 6 | Claim understander and writer | Not built | **Built** (rows 3, 8); the form is Annexure 30 of the TPA Master Circular (2020) |
| 7 | Appeal writer | Core built | **Built** (rows 6, 7); contract text and `reports/A5_appeal.md` added |
| 8 | Claim audit | Built; exclusions unread | **Built** (row 8); fixed in A0 |
| 9 | Insurer scorecard | Built (W1) | **Built (workaround)** (row 15) |
| 10 | Porting advisor | Built (W4) | **Built (workaround)** (row 13) |
| 11 | "My policies" and underinsurance | Not built | **Built** (rows 9, 12, 14) |
| 12 | ULIP / endowment true cost | Not built | **Built (workaround)** (row 10) |
| 13 | Vernacular voice | Partial | **Built** (row 1): Sarvam + number-word normaliser, 28/30 on the real clips |
| 14 | Synthetic bills, benchmarks, models | Built, needs fixes | **Built** (rows 18, 19) |
| 15 | Market coverage | 214 health PDFs (133 parsed), 2,525 life PDFs, 251 CIS | **Built**: 130 parsed, 110 in the headline (L6); census coverage of IRDAI's lists is a floor, health 87/691 = 12.6% [10.3, 15.3] (HEADLINE N-B4-C1b) |
| 16 | Final demo and packaging | Not done; October zip | **In the lead's hands**: `DEMO_SCRIPT.md` covers the five capabilities and every screen, each step pinned by a test; every nav screen has a render check; the laptop zip now carries the data every screen reads (a scratch build unpacks and answers all 39 fixture requests). The final zip, its clean-unpack check and the tag follow the last merges |
| 17 | Blocked by licence or registration | Out of scope | **Out of scope** (table below) |

---

## Not in the numbered list, but delivered

| Item | Status | Where |
|---|---|---|
| Laptop demo: one unzip, one command, works offline | **built; final zip pending the lead** (rebuilt after the last merges, then `scripts/verify_bundle.py`) | `scripts/make_bundle.py`, `scripts/verify_bundle.py`; `tests/test_doctor.py` checks the zip carries every runtime file |
| React + Vite frontend the owner can redesign | **built** | `web/`, with `UI_BRIEF.md`, `API_CONTRACT.md` (generated by `scripts/make_api_contract.py`, pinned by `tests/test_api_contract.py`), fixtures |
| Offline trained models on CPU | **built** | `models/`, hash-verified; entailment, outcome, BM25; `scripts/fetch_models.py` (GitHub login) |
| Setup guide for a non-technical reader | **built** | `docs/LAPTOP_SETUP.md` |
| `doctor.py`: diagnose and fix | **built** | `scripts/doctor.py` |
| Demo script with asserted figures | **built** | `DEMO_SCRIPT.md`; every step names its test (`tests/test_demo_*.py`) |
| Award corpus published | **built** | Hugging Face, public, ID numbers masked (HEADLINE N-B9-2) |
| Permissions and licence record | **built** | `docs/PERMISSIONS.md` (the owner's confirmation of 26 Nov 2026, decision L4) |

---

## Out of scope, with reasons

| Feature | Why |
|---|---|
| Bima Sugam integration (#21) | No public API exists. The input layer is kept pluggable so one can be added without rework. |
| NHCX cashless pre-auth (inside #5) | NHCX connects hospitals, insurers and TPAs — not patient-facing apps. W2 builds the pack a patient hands over instead. |
| Account Aggregator data (inside #14) | Only a regulated Financial Information User may receive AA data. A6 takes uploads instead. |
| ABHA / ABDM records (inside #14) | Needs ABDM registration, NHA approval and a security audit; hospital bills are not a standard ABDM record type. A6 takes uploads instead. |
| Rebroking with a sale (inside #13) | Needs an IRDAI broker or agent licence. W4 advises and never sells. |
| Insurer cashless speed and rejection reasons (inside #15) | Rejection reasons: not collected insurer-wise by IRDAI (Lok Sabha Unstarred Question 1146, 24 July 2026). Cashless speed: not found in the disclosures read, and no official statement either way. W1 shows what *is* published and states each gap's source. |
| Lapse and mis-selling prediction with ML (inside #10) | No labelled Indian dataset exists. W5 and A7 use sourced rules instead, each with its regulation or award evidence. |
| Real hospital bill reading (#3) | Zero real bills, and D8 says synthetic only. Every bill result is on synthetic bills and says so. |
| C5, C6, C8 hand checks | Dropped by the owner (L13); reported as limitations. |
