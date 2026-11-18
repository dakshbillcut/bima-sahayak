# FEATURES — the completion contract

Every feature from the original brief, with its status. Nothing is dropped
silently: a row ends as **built**, **built (workaround)**, or **out of scope**
with a written reason that the reviewer has agreed.

Statuses: `built` · `built (workaround)` · `in progress` · `not started` ·
`out of scope`

Last updated: 16 November 2026 (Track A, after A5 and A3).
Every row below was checked against the repository at `be1bb37`, not copied
from the plan. Where the two disagreed the repository won; the disagreements
are in the second table and in `PROGRESS.md`.

| # | Feature | Status | Planned as | Tag | Tests | Evaluation | Demo step |
|---|---|---|---|---|---|---|---|
| 1 | Vernacular voice input | **in progress**: server wiring to Sarvam only (`src/bima/api/voice.py`); its docstring says the endpoint and model name are unverified; no speech out; no Hindi tests | A1 (Sarvam) | — | `test_api_models.py` (fallback paths) | — | — |
| 2 | Read the policy | **built**: 133 PolicySpecs (123 in-patient), field precision 0.92 [0.81, 0.97]; since A2 the user picks theirs by UIN or name, the schedule is read with page and line for each value, and a wording PDF can be parsed in memory where `pymupdf` is installed. Schedule reader measured on synthetic schedules only | V1 step 1, A2 | `v0.4-my-policy` | `test_wording_spec.py`, `test_personal_policy.py` | `reports/V1_step1_parse.md`, `reports/A2_personal_estimate.md` | "A2 · My policy" |
| 3 | Read the bill | **built (synthetic bills only)**: text, text PDF, or OCR with deskew; lines confirmed by the user before anything is computed; reconciliation reported, never repaired. On synthetic bills as text: 3,508/3,508 lines and 140/140 reconciled after fixes found on a dev set (untuned: 0/140 reconciled). Image results in the report. No real bill has been read | R7, A4 | `v0.5-my-claim` | `test_bill_lines.py` (49), `test_bill_reader.py` (10) | `reports/R7_synthetic_bill_reading.md`, `reports/A4_claim_understander.md` | "A4 · My claim" |
| 4 | Predict deductions before admission | **built**: V0 (generic, typed-in policy) and A2 (the user's own policy from the library plus their schedule: sum insured, bonus, deductible, co-pay, room limit, dates, claims already made; skipped fields priced both ways; dated waiting-period flags). 30/30 synthetic users exact against an independent calculator | V0, A2 | `v0.2-estimate`, `v0.4-my-policy` | `test_estimate.py` (22), `test_personal_estimate.py` (81), `test_api_mypolicy.py`, `test_eval_a2.py` | `reports/V0_pre_admission_estimate.md`, `reports/A2_personal_estimate.md` | "Before admission", "A2 · My policy" |
| 5 | Faster cashless pre-authorisation | **built (workaround)**: W2, IRDAI Part C filled from the policy, nothing guessed; flags, checklist, expected amount. Since A2 also on the user's own policy (`/api/mypolicy/preauth`; endpoint only, the pack screen still posts the typed-in policy) | W2 (pack, not NHCX) | — | `test_preauth.py` (23), `test_api_mypolicy.py` | in `reports/V0_pre_admission_estimate.md` and the pack itself | "Pre-authorisation pack" |
| 6 | Fight denials: entailment, win chance, precedents | **in progress**: three model endpoints served offline; not yet surfaced in a letter screen | A3/B2/B1, surfaced in A5 | — | `test_api_models.py` | A3, B2, B1 in `reports/` | — |
| 7 | Appeal letters up to the Ombudsman | **built**: rules from the primary source, eligibility in plain words, fact sheet (disputed v. conceded deductions), fact lock, both letters, Word and PDF, Appeal screen, bill -> claim -> appeal with nothing retyped, precedents offered (BM25) and cited only when the user adds them. 450 model letters: first drafts rejected 2/150 Haiku 5.5, 0/150 Sonnet 5.5, 0/150 Opus 5.5 under the fixed lock (5/150 each as run, 13 of 15 were lock errors); every delivered letter clean, 12,163/12,163 figures traced. Ships the template; a live model client is not wired (owner's choice). Owner's reading of 30 letters (C7) pending | V2, A5 | `v0.6-appeal` | `test_appeal_*.py`, `test_api_claim_appeal.py` | `reports/A5_appeal.md`, `results/a5_letters_eval.json` | "A5 · Appeal" |
| 8 | Audit the bill, catch proportionate deduction | **built**; since A4 from the user's own bill and policy, with each insurer deduction classified (consistent / not supported / unclear) and the claim form filled from known data; since A0 the engine also applies the policy's exclusions (all 18 IRDAI codes under test) | engine + gate | `v0.1-demo` | `test_api_adjudicate.py`, `test_demo_smoke.py`, `test_engine_exclusions.py`, `test_engine_icu.py` | `reports/03_verification.md`, `reports/A0_engine_fixes.md` | §1, §4 |
| 9 | Underinsurance check | **not started** | A6 | — | — | — | — |
| 10 | ULIP / endowment mis-selling and true cost | **not started** (W5 research done: `reports/W5_misselling_research.md`) | A7 | — | — | — | — |
| 11 | Insurance Q&A copilot | **not started** | A1 | — | — | — | — |
| 12 | Portfolio dashboard | **not started** | A6 | — | — | — | — |
| 13 | Rebroking | **built (workaround)**: porting advisor, route and screen registered (`85485ce`) | W4 (advisor, no sale) | — | `test_porting.py`, `test_api_porting.py` | `reports/W4_porting.md` | — |
| 14 | Comparison from AA / ABHA data | **not started** | A6 (upload); AA and ABHA themselves out of scope | — | — | — | — |
| 15 | Insurer scorecard | **built (workaround)**: route and screen registered (`85485ce`); Care and Star NL figures held back for the owner | W1 (published data) | — | `test_scorecard_*.py`, `test_api_scorecard.py` | `reports/W1_scorecard.md` | — |
| 16 | Problem clauses in policy wordings | **built, provisional**: A3 Terms to watch. (1) market comparison against the 123 in-patient policies, 13 terms, flag when worse than >= 75% of those stating the term (18 of 123 flagged); (2) B6 ModernBERT-large (mean of 5 seeds) on every clause, thresholds set for 0.80 precision on **silver** labels (ambiguous 0.63, others 0.50), marked provisional, one config value to change after C4; (3) Ombudsman dispute evidence per ground with redacted award excerpts. Screen, and inside My policy. Clarity detectors as before | V1, A3, B6 | — | `test_terms_market.py` (11), `test_api_terms.py` (5), `test_scores.py` | `docs/TERM_FLAGS.md`, `results/a3_thresholds.json` | "A3 · Terms to watch" |
| 17 | Score for every policy | **built**: clarity 133/133, coverage 35/133 (98 state no room rule, reported as not available) | V1 | — | `test_scores.py` (23) | `reports/V1_scores.md` | "Policy scores" |
| 18 | Synthetic hospital bills | **built** | `bima.synth.bills` | `v0.1-demo` | `test_wording_and_synth.py` | — | — |
| 19 | Our own benchmarks | **built**; November: B3 stratified claim sets (300 test / 60 dev / 100 stress, hashed) with answer-key audit, A3 health v3 (5 test books), B7 claim-understander benchmark (200 cases), six human kits ready | A1, A2, A3, B1, B2, B3, B4, B7, phases 4/6/7 | `v0.1-demo` | across the suite | `reports/00`–`08`, `reports/B3_results.md`, `results/a3_v3.json`; working paper `docs/paper/` | — |
| 20 | Deterministic engine and verification gate | **built**; thirteen metamorphic relations since A0 (was nine); ten of them kill a planted mutant in `test_metamorphic.py` (MR2, MR8, MR11 have no mutant test) | `bima.engine.claims`, `bima.eval.gate` | `v0.1-demo` | `test_claims_engine.py`, `test_gate.py`, `test_metamorphic.py` | `reports/03_verification.md`, `reports/A0_engine_fixes.md` | §1, §4 |
| 21 | Bima Sugam integration | **out of scope** | no public API exists | — | — | — | — |

---

## The November feature analysis (plan section 1.3), verified

The seventeen rows of the 11 November plan, each checked against the code.
"Agrees" means the plan's status and description match the repository.

| # | Feature | Plan says | Repository says | Task |
|---|---|---|---|---|
| 1 | Advisor chatbot with voice | Not built | **Agrees.** Nothing conversational exists. `api/voice.py` is speech-to-text only, endpoint unverified | A1 |
| 2 | Policy explainer Q&A | Not built | **Agrees** | A1 |
| 3 | Flags for bad or dicey terms | Partial | **Agrees.** Four clarity detectors and two scores; no market comparison | A3 |
| 4 | Personalised pre-hospitalisation estimate | Partial: "for a policy picked from the parsed library" | **Differed** (V0 read nothing from the library). **Built in A2**, including the library connection | A2 ✔ |
| 5 | Pre-authorisation pack | Built (W2) | **Agrees.** A2 added the personal-policy endpoint; the pack screen is not yet switched to it | A2 ✔ (endpoint) |
| 6 | Claim understander and writer | Not built | **Agreed; built in A4.** The plan's "IRDAI's standard health claim form" turned out to be Annexure 30 of the TPA Master Circular (2020), not the standardisation guidelines | A4 ✔ |
| 7 | Appeal writer | Core built: "two endpoints" | **Agrees, with two gaps the plan does not list:** the endpoints are missing from `web/API_CONTRACT.md` (their fixtures exist), and there is no `reports/V2_*` | A5 |
| 8 | Claim audit | Built; exclusions unread; four relations missing | **Was right; fixed** on `slice/A0-engine-fixes` | A0 |
| 9 | Insurer scorecard | Built (W1) | **Agrees** | Track B |
| 10 | Porting advisor | Built (W4) | **Agrees** | A1 |
| 11 | "My policies" and underinsurance | Not built | **Agrees** | A6 |
| 12 | ULIP / endowment true cost | Not built | **Agrees** | A7 |
| 13 | Vernacular voice | Partial | **Agrees** | A1 |
| 14 | Synthetic bills, benchmarks, models | Built, needs fixes | **Agrees** (Track B's rows) | Track B |
| 15 | Market coverage | 214 health PDFs (133 parsed), 2,525 life PDFs, 251 CIS | **Agrees**, counted on disk in the original checkout's `data/raw` | Track B |
| 16 | Final demo and packaging | Not done; October zip | **Agrees.** `dist/bima-laptop.zip` is dated 14 October | A8 |
| 17 | Blocked by licence or registration | Out of scope | **Agrees** | none |

---

## Not in the numbered list, but delivered

| Item | Status | Where |
|---|---|---|
| Laptop demo: one unzip, one command, works offline | **built** | `dist/bima-laptop.zip`, verified by `scripts/verify_bundle.py` |
| React + Vite frontend the owner can redesign | **built** | `web/`, with `UI_BRIEF.md`, `API_CONTRACT.md`, fixtures |
| Offline trained models on CPU | **built** | `models/`, hash-verified; entailment, outcome, BM25 |
| Setup guide for a non-technical reader | **built** | `docs/LAPTOP_SETUP.md` |
| `doctor.py`: diagnose and fix | **built** | `scripts/doctor.py` |
| Demo script with asserted figures | **built** | `DEMO_SCRIPT.md`, asserted by `tests/test_demo_smoke.py` |
| Permissions and licence record | **built** | `docs/PERMISSIONS.md` — **incomplete by design**, see below |

---

## Rows at risk, flagged early as the plan requires

The November plan has no dates and cuts nothing without asking. What can
still slip is anything that waits on something Track A cannot produce:

- **A1's voice evaluation** needs 30 clips recorded by the owner.
- **A5's 30-letter read** and the hand checks in **A2's 30 synthetic users**
  need the owner's time.
- **Live LLM evaluations (A1, A4, A5)** need the Anthropic key and the new
  caps in `src/bima/llm/budget.py`, which Track B owns (`NEEDS-B` in
  `TASKS.md`). Until then those features ship on templates and cached
  responses, which is their offline path anyway.

---

## Out of scope, with reasons

| Feature | Why |
|---|---|
| Bima Sugam integration (#21) | No public API exists. The input layer is kept pluggable so one can be added without rework. |
| NHCX cashless pre-auth (inside #5) | NHCX connects hospitals, insurers and TPAs — not patient-facing apps. W2 builds the pack a patient hands over instead. |
| Account Aggregator data (inside #14) | Only a regulated Financial Information User may receive AA data. W3 takes uploads instead. |
| ABHA / ABDM records (inside #14) | Needs ABDM registration, NHA approval and a security audit; hospital bills are not a standard ABDM record type. W3 takes uploads instead. |
| Rebroking with a sale (inside #13) | Needs an IRDAI broker or agent licence. W4 advises and never sells. |
| Insurer cashless speed and rejection reasons (inside #15) | Rejection reasons: not collected insurer-wise by IRDAI (Lok Sabha Unstarred Question 1146, 24 July 2026). Cashless speed: not found in the disclosures read, and no official statement either way. W1 shows what *is* published and states each gap's source. |
| Lapse and mis-selling prediction with ML (inside #10) | No labelled Indian dataset exists. W5 uses sourced rules instead, each with its regulation. |
| Real hospital bill reading (#3) | Zero real bills, and D8 says synthetic only. R7 runs on synthetic bills and every mention will say so. |

---

## A note on `docs/PERMISSIONS.md`

It is deliberately **incomplete**, and that is its current correct state. D7
records that the professor obtained permission, but no written artefact exists
yet, and permission to *use* is not permission to *redistribute* — a university
cannot grant that over IRDAI's or an insurer's copyright. The file has a blank
confirmation block, and a release checklist where nothing is ticked.

The owner's decision N3 of 11 November (publish the parsed award corpus with
names) is Track B's to record there (task B9); Track A has not edited the file.
