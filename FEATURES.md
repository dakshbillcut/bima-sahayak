# FEATURES — the completion contract

Every feature from the original brief, with its status. Nothing is dropped
silently: a row ends as **built**, **built (workaround)**, or **out of scope**
with a written reason that the reviewer has agreed.

Statuses: `built` · `built (workaround)` · `in progress` · `not started` ·
`out of scope`

Last updated: 14 October 2026, after T2.

| # | Feature | Status | Planned as | Tag | Tests | Evaluation | Demo step |
|---|---|---|---|---|---|---|---|
| 1 | Vernacular voice input | **in progress** | T2 + V3 (Sarvam) | — | `test_api_models.py` (fallback paths) | — | — |
| 2 | Read the policy | **in progress** — V1 step 1 done (`9ca2455`): 133 PolicySpecs (123 in-patient), all executable, field precision 0.92 [0.81, 0.97]; W3 upload path is Track A's | V1 step 1, W3 | — | `test_wording_spec.py` | `reports/V1_step1_parse.md` | — |
| 3 | Read the bill | **in progress** — R7 measured OCR on synthetic bills only: fully read 56/36/17 of 60 (clean/scan/poor), 56/55/49 with a post-hoc deskew; no upload path yet | R7 (synthetic only) | — | — | `reports/R7_synthetic_bill_reading.md` | — |
| 4 | Predict deductions before admission | **built** — V0: five room choices priced; the upgrade cost named | V0 | `v0.2-estimate` | `test_estimate.py` (27) | `reports/V0_pre_admission_estimate.md` | "Before admission" |
| 5 | Faster cashless pre-authorisation | **built (workaround)** — W2: IRDAI Part C filled from the policy, nothing guessed; flags, checklist, expected amount | W2 (pack, not NHCX) | — | `test_preauth.py` (24) | in `reports/V0_pre_admission_estimate.md` and the pack itself | "Pre-authorisation pack" |
| 6 | Fight denials: entailment, win chance, precedents | **in progress** | existing A3/B2/B1, surfaced in V2 | — | `test_api_models.py` | A3, B2, B1 in `reports/` | — |
| 7 | Appeal letters up to the Ombudsman | **not started** | V2 | — | — | — | — |
| 8 | Audit the bill, catch proportionate deduction | **built** | existing engine + gate | `v0.1-demo` | `test_api_adjudicate.py`, `test_demo_smoke.py` | `reports/03_verification.md` | §1, §4 |
| 9 | Underinsurance check | **not started** | W3 | — | — | — | — |
| 10 | ULIP / endowment mis-selling and true cost | **not started** | V4 + W5 | — | — | — | — |
| 11 | Insurance Q&A copilot | **not started** | V3 | — | — | — | — |
| 12 | Portfolio dashboard | **not started** | W3 | — | — | — | — |
| 13 | Rebroking | **built (workaround)** — porting advisor (route and screen registered, `85485ce`): window, credits and remaining waits from each policy's own clause; no sale, no ranking | W4 (advisor, no sale) | — | `test_porting.py`, `test_api_porting.py` | `reports/W4_porting.md` | — |
| 14 | Comparison from AA / ABHA data | **not started** | W3 (upload); AA and ABHA themselves out of scope | — | — | — | — |
| 15 | Insurer scorecard | **built (workaround)** — route and screen registered (`85485ce`); Ombudsman awards plus insurers' own NL-37/NL-39 and the Ombudsman's H3 statement, every used total re-checked; alphabetical, no ranking; Care and Star NL figures held back for the owner | W1 (published data) | — | `test_scorecard_*.py`, `test_api_scorecard.py` | `reports/W1_scorecard.md` | — |
| 16 | Problem clauses in policy wordings | **built** — V1 step 2: four detectors, each precision-checked before it counts (D1 0.98, D2/D3/D4 1.00) | V1 | — | `test_scores.py` (28) | `reports/V1_scores.md` | "Policy scores" |
| 17 | Score for every policy | **built** — V1 steps 3-4: clarity 133/133, coverage 35/133 (98 state no room rule, reported as not available) | V1 | — | `test_scores.py` (28) | `reports/V1_scores.md` | "Policy scores" |
| 18 | Synthetic hospital bills | **built** | `bima.synth.bills` | `v0.1-demo` | `test_wording_and_synth.py` | — | — |
| 19 | Our own benchmarks | **built** | A1, A2, A3, B1, B2, B4, phases 4/6/7 | `v0.1-demo` | across the suite | `reports/00`–`08` | — |
| 20 | Deterministic engine and verification gate | **built** | `bima.engine.claims`, `bima.eval.gate` | `v0.1-demo` | `test_claims_engine.py`, `test_gate.py`, `test_metamorphic.py` | `reports/03_verification.md` | §1, §4 |
| 21 | Bima Sugam integration | **out of scope** | no public API exists | — | — | — | — |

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

**None yet.** T2 came in on its 4-day box. The queue from here is V0 (1d),
W2 (1.5d), V1 steps 2–4 (4d), V2 (5d), V3 (4d), W3 (2d), V4+W5 (3d). The two
that could slip are V2 and V3, both of which depend on the budget ledger for
their live-LLM paths; both have a template path that works without it, so the
risk is to quality rather than to existence.

**Will be flagged the moment it is visible**, not at the end.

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

It blocks no build work. It blocks publishing the corpus, which is correct.
