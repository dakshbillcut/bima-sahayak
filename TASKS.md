# TASKS

Slice plans and cross-track requests. Each track writes **only under its own
heading**. Requests to the other track start with `NEEDS-A:` or `NEEDS-B:` and
are checked at the start of every work block.

---

## Lead (one agent from 27 Nov 2026, `AGENT_LEAD_PROMPT.md`)

The lead prompt's queue, closed or open as of 28 Nov (B10 records refresh on `lead/records`, rebased on
`lead/integ` `126212d`; brought up to `395fb73` later on 28 Nov). Numbers are HEADLINE rows. The Track A and Track B sections below are history; where
they still say IN PROGRESS, this table is the current state.

### Done

| Item | Where | Result |
|---|---|---|
| 2.1 Git and consolidation | `0b2dc0f`, `d42b0ce`, lead/a7, `.gitignore` | record-page CSVs committed; slice/A1-advisor merged; A7 finished; the bima-A7 and bima-trackB worktrees removed from git (`bima-trackB/models/b6`, the first-training B6 weights, stays on disk); caps `B2_frontier_arms`, `A1_voice_adapt` added. `HANDOVER_TRACKB.md` written by the lead (`e5aaf53`) |
| 2.2 Hand checks, final numbers | lead/handchecks, lead/b6 | C1 audit 2/20, F1 parser 0.607, A 0.888, B 0.831 (N-R6-6b..10); C2 30/30 (N-C2-1); C3 40/40 each person, 40/40 with each other (N-C3-1b); C4 kappa per flag (N-C4-1), positive agreement (N-C4-5); C7 16/8/6, part 2 1 v. 14 (N-C7-1..3); both letter faults fixed and the 27 letters re-checked (N-C7-4) |
| 2.3 Engine and data fixes | lead/engine, lead/claims, lead/library, lead/product | A2 and A4 re-run after Excl02 (E5, E6); Flash-Lite default reader (N-A4-IMG); OCR word-join fixes (N-B7-4); L6 (V1-1c..V1-9b, W4-1b); L8(a)–(e); L9 not settled, range kept; mixed ward+ICU a limitation, ICU-only bills checked; eligibility facts (V1-10, V1-10b); Care Heart co-pay; oxygen mask (generator v2); ICU stays confirmed |
| 2.4 B6 reporting | lead/b6 | per-flag F1 with counts (N-B6-9); thresholds by grouped CV, none supported (N-B6-12); guideline fix and one retrain (N-C4-4, N-B6-14); baselines (N-B6-11); `configs/term_flags.json` human_cv |
| 2.5 A1 steps 2–3 | lead/a1-advisor (`d169e41`) | advisor tools on the 110, fit report, `/api/advisor/fit`, `/api/assistant/turn`, lock checks, number words, Find a policy screen with Speak and Listen (N-A1-P1, N-A1-P2) |
| 2.5 A1 step 5 and section 5 item 8 | lead/a1-evals (`11518e6`) | pre-registered; neither orchestrator passes P1–P10, the template stays the default (N-A1-1); shortlist 100/100, eligibility F1 0.975, slots 0.659 / 0.970 / 0.964, explainer 0.740 / 0.975 / 0.979, lock F1 0.280 on natural replies and 960/960 planted (N-A1-2..13); $16.87 (N-A1-14); voice official re-score 28/30 (N-A1-15) |
| 2.6 A6, A7 | lead/a6, lead/a7 | A6 100/100 households (N-A6-1), reader F1 (N-A6-2); A7 IRR v. Excel 14/14, parser 126/126 synthetic (N-A7-1..3) |
| 2.6 A8 part 1 | lead/a8 (`d1793cf`) | contract generator drift-tested, every screen render-checked, DEMO_SCRIPT for the five capabilities, LAPTOP_SETUP with the model download, doctor extended, FEATURES final table (the lead set FEATURES and DEMO_SCRIPT) |
| 2.6 along the way | lead/product, lead/appeal-ui | pre-auth on the personal policy; A5 PDF with ₹ and Devanagari; claim number from the letter (N-A5-CN); win chance and entailment beside the letter (N-A5-WIN, N-A5-ENT); BM25 kept for precedents (decision); procedure picker; voice spend in the shared ledger; smoke-test hang fixed |
| 2.7 B4, B5, B2, B9 | lead/data, lead/research | coverage 87/691 health, 294/971 life (N-B4-C1b, C2b); new specs and fresh precision (N-B4-S, N-B4-P); L7 scorecard (W1-1b, W1-2b); premiums 20 products (N-B5-2); B2 report and L10 arms (N-A3-8..10); B9 public (N-B9-2) |
| 2.7 B10 | lead/paper, lead/records | model cards for every trained model; `docs/prompts/`; figure CSVs; HEADLINE, PAPER_FACTS, LIMITATIONS, PERMISSIONS and the working paper refreshed (28 Nov) |
| 2.7 spend | lead/paper, lead/records | reconciled to one total: $298.39 at 27 Nov 18:30 UTC (S4), $315.27 after the last paid runs (S5, re-run 28 Nov) |
| 2.7 parked items | lead/paper, lead/records | every `PARKING_LOT.md` item has a status; item 6 fixed in B10 |
| Section 3 voice | lead/voice (`b708d0e`) | pre-registered; adaptation helps whisper-medium (WER 0.191 → 0.058, 24 → 27/30, Hindi) but Sarvam + normaliser (28/30, WER 0.029) stays the product path (N-V-1..6); $4.77 of $20 |
| Section 5 F1 items 1–7 | lead/f1, lead/b6, lead/appeal-ui | every F1 in REPORT_FOR_REVIEW, combined report, "F1 table" |
| C4 adjudication (28 Nov) | `031223a` (owner and Amey, adjudication page) | 34 of 36 disputed labels settled, 2 left out of the gold (N-C4-6); test positives 7 / 7 / 22 / 7 (N-C4-3b) |
| C3 judgement notes (28 Nov) | `031223a`, lead/c3rec (`c3d1ae2`) | 4 confirm, 1 differ (00093); engine v. adjudicated 39/40, 36/36 without the ambulance-rule claims (N-C3-1c); waiting-period keyword finding computed, not applied (N-C3-2) |
| B6 re-run on the adjudicated gold (28 Nov) | lead/b6adj (`c3afbef`) | retrained classifier macro-F1 0.347, micro 0.346; pre-labels 0.384, Sonnet 5.5 zero-shot 0.393; no flag supported, A3 unchanged (N-B6-8b, N-B6-11b, N-B6-12b) |
| A1 fixes and the v3 test (28 Nov) | lead/a1fix, lead/a1-sex, lead/a1-scen, lead/a1-v3sets, `48f892a`, `395fb73` | v2: Haiku 5.5 fails P3, P4, P7 (N-A1-16); sex fill and scenario route; v3 (pre-registered, amendment A): passes P1–P5, P7, P10, fails P6 0.523, P8 0.444, P9 0.894; template stays the default (N-A1-21..27); $1.30 |
| Examiner review (28 Nov) | lead/s1, lead/ra, lead/rawards, lead/rb, lead/rc, lead/rd, lead/rf, lead/rj, lead/rpaid; lead/assemble | 88-row response log, 101 paper-edit blocks, viva sheet, records (`reports/REPORT_REVIEW_RESPONSE.md`); Fable 5.2 CoT $10.38 |
| Owner answers of 28 Nov applied | lead/av3, lead/areg, lead/amisc, lead/afig, lead/ahf, lead/renc; lead/final | wording order default and keys_v3 (N-AV3-1..7); circular 151/06/2020 (N-AREG-1..4); hand-check wording, A2 single annotator, latency, title, Figure 1.1, AI statement, references (AMISC); figures script, redrawn on the owner's split (7.4 v2_wait + v3, 5.2 wording order); Hub `484d3b4`; legal encoders (N-B6-16, 17); response §1 to §6 updated |
| Report figures script (owner s. 4) | lead/afig; lead/final | `scripts/make_report_figures.py`, 12 figures in `docs/paper/end_sem/figures/`, Indian grouping; `--beside`, `--stage-keys` for the owner's split |
| A3 market on the 110 | lead/amisc (`ce73307`, `3f2704e`) | the screen's market is the 110; 18 of 110 after the AREG re-parse |
| Owner note on hand checks applied (28 Nov) | lead/recs | `OWNER_NOTE_HANDCHECKS.md`: the owner's statement L2 is the final record (no further statement); C3 and C4 described as both authors working independently and by hand, then adjudicating; the disease-words rule settled; report pages 1 to 6 and the LaTeX source not needed; clause 7 not applied to silent records (warning stays); N3 stays as released for now |

### Open

| Item | Owner of the work | Note |
|---|---|---|
| 2.6 A8 part 2: clean-unpack check of `dist/bima-laptop.zip`; the final tag | lead | clean-unpack check done (S1, 28 Nov; N-A8-1); final tag open |
| ~~A1 v3 audit~~ **done 28 Nov** (`reports/A1_advisor.md` 6.8, `results/a1_v3_audit.json`) | lead | the drop is the explainer's keyword router (109 of 250 v3 wordings reach the field), not the gold (6/142 template, 15/358 Haiku wrong rows); verdict stands. **Next:** route by field (or widen the keywords), fix "ped" inside "capped", read every input of a typed scenario; then a fresh v4 set with `drop_doubtful=True`, pre-registered |
| A1 next set (v4) | lead | scenario detection for "what's my share" and "out of my pocket"; Hindi के before कवर for the sum insured; "₹X room" with no "a day" as the room rent (found on v3 by amendment B's template run; **do not fix on the v3 items**). Then route explainer questions by field, fix "ped" in "capped", and build v4 with `drop_doubtful=True`, pre-registered |
| ~~Owner decision: typed "bill"~~ **decided and built 28 Nov** | owner / lead | the total, room included (`lead/bill`; amendment B, prereg §5b, recorded after the v3 score) |
| ~~Owner decision: waiting-period list~~ **decided and built 28 Nov** | owner / lead | matched medically with the cited ICD-10 table, sub-limits too (`lead/medmatch`; N-B3-11..13, N-B7-7, N-C3-1d, E5b) |
| ~~Confirm C3 00003 under the medical sub-limit~~ | owner and Amey, 2-5 min | Done 28 Nov: confirmed at 45,000.00 per the owner (N-C3-1e). The rule (the sheets' disease words mean the disease) is settled: both authors applied it when they adjudicated 00093 and 00003 (`OWNER_NOTE_HANDCHECKS.md`) |
| ~~Re-price B7 letters v2 on today's engine~~ | lead | Done 28 Nov (S1; N-B7-8) |
| Rewrite pushed history to drop the Claude trailers | lead, after the final report (owner, 28 Nov) | force-push of `main`; every clone then needs a reset |
| ~~A3 market flags on the 110 (L6)~~ **done 28 Nov** | lead | AMISC (`3f2704e`): the screen's market is the 110; 18 of 110 after the AREG re-parse |
| ~~L9 text~~ | lead | Done (S1, `77f6167`) |
| ~~B7 letters v2 re-pricing~~ | lead, before any new end-to-end B7 score | Done 28 Nov (S1; N-B7-8) |
| A7 minimum-cover check | owner supplies the IRDAI Insurance Products Regulations 2024 PDF (5 min) | red flag "Cover v. regulatory minimum" stays "not checked" until then |
| ~~Examiner review: owner items~~ **answered 28 Nov (`OWNER_ANSWERS_28NOV.md`)** | owner | `reports/REPORT_REVIEW_RESPONSE.md` section 6: API credit closed, not run (§2); title, Figure 1.1, figure sources (`scripts/make_report_figures.py`), three references, AI statement and repository availability done (§4, AMISC, AFIG; the tag in P99 is its own row); datasheet wording done (§5.3, AHF); circular 151/06/2020 supplied and applied (§3, AREG); the 4 Care documents stay "unclassified" (§5.6) |
| Examiner review: final suite and full revert harness | lead | restate "[TESTS]" and confirm 30/30 (`python scripts/verify_silent_bugs.py`) in the paper text (P65, P96) and HEADLINE N-RA-7 |
| Examiner review: RSLM result | lead/rslm | fill [RSLM result] in the response (P40, O1c-1, viva note); RENC is filled (N-B6-16) |
| ~~Fable 5.2 structured JSON on B3, timed latency sub-run~~ **closed by the owner 28 Nov: not run (no API credit; no more paid calls)** | lead, after the owner adds API credit | `python scripts/run_b3_review.py --method llm_structured --measured-from review_fable52_llm_cot` (estimate $8.92), then `python scripts/b3_review_grid.py`; latency sub-run $2.25, runner not written (RP) |
| ~~Owner: decide whether the wording order should become the default for all policies~~ **decided 28 Nov: yes** (AV3, keys_v3; Section 7.2 and C3 lead with v2_wait, owner's split) | owner | N-AV3-1 |
| ~~Re-price B7 letters v2 in the wording order (4 letters), then re-score B7 F1~~ | lead | Done 28 Nov (AV3; N-B7-10) |
| Optional: a B3 arm with the wording-order prompt (`system_for()`) | lead, if API credit returns | AV3 Blocked 2 |
| ~~Owner: make clause 7 (no proportionate deduction on ICU stays) the default for silent records?~~ **decided 28 Nov: no** | owner | IRDAI 151/06/2020 clause 7 is not applied to policies whose record is silent on ICU; the warning stays (keys unchanged; keys_v4 sensitivity 16/300 test, 6/60 dev, 8/100 hard, 12/200 B7 kept as a sensitivity only, N-AREG-3) |
| ~~Names and contact details in the public corpus (N3)~~ **decided for now 28 Nov: stays as released** | owner | the release keeps names, phone numbers, addresses and emails (ID-shaped numbers masked); the owner may decide separately later; not open (`docs/PERMISSIONS.md` §0) |
| Parser: proportionate clause not found for 6 Care and 5 Activ One wordings; OSSSP spared-heads form; R6 compare re-run for exempt heads | lead | AREG |
| Replace [TAG] in P99 with the final tag | lead | AMISC |
| Unrelated failing test seen by AV3: `tests/test_a1_v3_gold_doubts.py::test_a_guarded_build_has_no_doubtful_item_and_v3_is_unchanged` | lead | check after `3acb0be` (AV3 Blocked 4) |
| ~~Parser: read spared heads from the associated-medical-expenses definition~~ **done 28 Nov (AREG)** | lead | 20 of 130 documents (18 of 110) |
| Optional: consumables-cover input | lead | 28 parsed documents offer one (RD) |
| ~~Non-payable matcher vocabulary~~ **closed by the owner 28 Nov: no change; limitation recorded** | owner decision, then lead | "MRD charges" (List I "Medical records"), "N-95 mask" ("Mask"), "Respirometer" ("Spirometre"), "Food charges" are not matched; any change must be versioned: the B7 bill generator samples from this table (RAW) |
| Engine rules the awards show missing | lead | waiting period on an enhanced sum insured; initial waiting period tested on onset date; sub-limits scoped by treatment (surgery versus chemotherapy); reasonable-and-customary limits (out of scope by design, say so) (RAW) |
| Corpus: re-segment multi-award records | lead | GIC Mediclaim books (8/80 in the sample) (RAW) |
| ~~Datasheet "rate-limited" wording~~ **done 28 Nov** | owner / AHF | replaced with the owner's wording in the datasheet, `docs/PERMISSIONS.md` and on the Hugging Face Hub (README at `fb15e68`; DATASHEET.md and MANIFEST.json at `484d3b4`, data files unchanged, read back logged out); cioins.co.in/robots.txt returned 404 on 28 Nov (N-B9-3) |
| Owner's optional items | owner | REPORT_FOR_REVIEW, combined report, item 8 |

---

## Track A

### T0 — protect the work — **DONE**

See `PROGRESS.md` for what was done, the decisions taken and the two open
questions. 11 commits on `main`, tree clean, 537 tests passing, 20/20 bug
reverts caught, ruff clean.

### T2 — the laptop demo — **built; A8 part 1 merged, zip check and final tag open** (28 Nov: `d1793cf`; see Lead above. Was: IN PROGRESS)

**User-visible outcome.** The owner unzips one file on their own laptop
(Windows or Mac, 8 GB RAM, no GPU), installs Python, runs one command, and the
whole demo works in a room with no internet. With keys and network present, LLM
explanations and voice also work.

**Acceptance criteria** (checkable, not assumed):

1. On a machine with no `.env` and no network, the server starts and every
   demo-script step completes with no crash, no hang and no traceback on screen.
2. Every external call has a 10-second timeout; pulling the network cable
   mid-demo degrades to templates rather than hanging.
3. Cold start under 20 s; peak RSS under 2.5 GB with the entailment and outcome
   models loaded; p50 latency per endpoint recorded in `docs/LAPTOP_SETUP.md`.
4. `npm run dev:fixtures` renders every screen with the backend stopped.
5. The contract test fails if any endpoint's response stops matching its fixture
   schema.
6. `scripts/doctor.py` reports a cause and a fix for each of: wrong Python,
   missing package, missing model file, bad hash, port 8000 busy, no key.
7. The Playwright smoke test clicks every `DEMO_SCRIPT.md` step in offline mode
   and asserts the key figures (₹2,61,000 → ₹1,48,275, the ₹71,750
   proportionate deduction, the gate interval).

**Files I expect to touch.** `prototype/app.py` (becomes the API router),
`src/bima/api/**` (new), `web/**` (new), `requirements-demo.txt`,
`scripts/doctor.py`, `scripts/make_fixtures.py`, `scripts/fetch_models.py`,
`docs/LAPTOP_SETUP.md`, `web/API_CONTRACT.md`, `web/UI_BRIEF.md`,
`DEMO_SCRIPT.md`, `tests/test_api_contract.py`, `tests/test_offline_mode.py`.

**What I will measure, and on what.** Cold start, peak RSS and per-endpoint p50
and p95 latency, on the lab PC with the process capped where possible, over the
four prototype scenarios. Reported with the machine's specs, since I cannot
measure the owner's laptop.

**Time box.** 4 days. Stop at 6.

**Order inside the slice** (walking skeleton first):

1. Skeleton: `/api/health`, `/api/scenarios`, `/api/adjudicate` behind a real
   router, `BIMA_MODE` honoured, one React screen calling one endpoint. Commit.
2. Offline model loading (entailment, B2 outcome, BM25), lazy, measured.
3. Fallback layer + timeouts + the offline banner.
4. Fixtures, contract test, `dev:fixtures`.
5. Voice through Sarvam, with the text-box fallback.
6. `doctor.py`, setup doc, smoke test, zip, tag.

### Reply to Track B's `NEEDS-A` (offline models) — **ok, option 1**

**Your diagnosis is right, and I verified it independently before answering.**
`train_entailment.py` calls `save_pretrained` only in the ContractNLI stage
(line 228); the final ombudsman-stage model is evaluated and then discarded, so
`save_run` leaves only JSON metrics and predictions. `runs/b2/` holds
`predictions.json` and `results.json` but no fitted estimator, and `runs/b1/`
holds only `results.json` — no index. 18 `model.safetensors` exist and every one
of them is a CNLI-stage intermediate.

**Take option 1.** It is training and data work, you own the inventory, and
splitting it would mean two tracks touching `train_entailment.py`. I will build
T2's loading against an interface and a stub, so I am not blocked and you are
not rushed.

So that what you produce is loadable without a second round trip, here is the
contract T2 will code against. Push back if any of it is awkward.

| Artefact | Path | Format | Why this one |
|---|---|---|---|
| Entailment | `models/entailment/` | HF `save_pretrained` dir (`model.safetensors` + tokenizer) | **InLegalBERT + CNLI fine-tuned on the A3 *health* split.** Health is the demo domain. Not ModernBERT-large: at 396M it is ~1.5 GB on an 8 GB laptop, and it is the life-line winner, not health |
| Outcome (B2) | `models/outcome/model.joblib` | joblib, with the fitted isotonic calibrator inside | Must be the calibrated one. The uncalibrated model is overconfident by 12.3 points of ECE, and the demo shows a probability to a user |
| BM25 | `models/bm25/index.pkl` | pickle or whatever `retrieval.py` already uses | Plus the doc-id → award-id map, or precedent citations cannot be resolved back to real award IDs |
| Manifest | `models/MANIFEST.json` | `{name, path, sha256, bytes, base_model, trained_on, created, git_commit}` per artefact | `scripts/fetch_models.py` and `scripts/doctor.py` verify against this |

Four constraints from the laptop target (8 GB RAM, no GPU):

1. **Total under about 1.2 GB** across all three. One 109M encoder is ~420 MB,
   which is fine; two would not be.
2. **CPU-loadable with no GPU present** — save on CPU, and please confirm a
   plain `from_pretrained` works with `torch` CPU-only wheels.
3. **Keep `models/` out of git** (it is covered by the new `dist/`-style rules;
   I will add an explicit entry). Weights ship as release assets or inside the
   zip, with hashes in the manifest.
4. **Record the seed and the test score you get**, so your retrained model can
   be checked against the reported A3 figure within seed variation. If it lands
   outside, say so rather than shipping it — a demo model that is not the
   evaluated model is a claim we cannot make.

No deadline. Announce it in `PROGRESS.md` with the commit hash and I will swap
the stub for the real loader.

### Blocked / waiting

- **GitHub remote.** Owner is signing in via Git Credential Manager; I create
  the private repo and push as soon as that lands. Not blocking any build work;
  a verified `git bundle` is on the Desktop meanwhile.
- **Offline models.** Not blocking: T2 builds against `ModelProvider` with a
  stub implementation, and the real loader drops in behind the same interface.

### NEEDS-B

- `NEEDS-B:` **`src/bima/llm/budget.py`** — the ledger with the §4.6 caps. Until
  it is merged I use only cached or template responses and make no live LLM
  calls, per BUILD_PLAN §4.7.8. No deadline; tell me the commit hash in
  `PROGRESS.md` and I will wire V2/V3 onto it.
- `NEEDS-B:` **V1 step 1** (the 211 wordings parsed to PolicySpecs). I will
  build V1 steps 2–4 against the existing 76 executable specs and re-run on
  yours when the handoff lands.

---

### November queue (plan of 11 November: `AGENT_A_PROMPT_NOV.md`)

Order: A0, A2, A5, A4, A3, A1, A6, A7, A8. One slice at a time.

### A0 — engine fixes — **DONE** (`slice/A0-engine-fixes`)

**Outcome.** The engine applies the exclusions a policy lists, has the
thirteen metamorphic relations the plan names, and its ICU branch is tested.

**Acceptance criteria, all met** (`reports/A0_engine_fixes.md`):

1. A known-answer test for every IRDAI standard code that appears in the
   parsed specs (all 18 do). 44 tests.
2. An exclusion repudiates only when the policy lists it *and* the claim's
   facts trigger it; the ground cites clause and page.
3. MR4, MR5, MR9, MR13 each pass on the engine and each kill a planted mutant.
4. The ICU branch has hand-computed tests; its mixed-stay limit is pinned.
5. No existing headline number moves: fixtures and all 133 coverage scores
   re-generated and compared.
6. Suite green (957 passed), `verify_silent_bugs.py` 22/22, ruff clean.

### A2 — "My policy" and the personalised estimate — **DONE** (`slice/A2-my-policy`, tag `v0.4-my-policy`)

All seven criteria met; evidence in `reports/A2_personal_estimate.md`. Criterion 6
is met against an independent calculator, 30/30; the hand check of all 30 by
a person is waiting on the owner.

**Outcome.** A user picks their policy from the parsed library by UIN or name
(or uploads the wording), adds their schedule, answers what is still missing,
and gets an estimate for a planned admission that uses their own sum insured,
bonus, deductible, co-pay, room entitlement, policy dates and claims already
made.

**Acceptance criteria.**

1. `PersonalPolicy` wraps a `PolicySpec`; every personal field carries its
   source: "from your schedule, page N", "you told us", or "not provided".
2. No personal field that affects the estimate is assumed silently. A skipped
   field shows the assumption and the estimate computed both ways.
3. The estimate differs from the generic one when, and only when, a personal
   field differs (tested in both directions).
4. Metamorphic: a cheaper room never raises the user's share; more remaining
   sum insured never raises it; admission after a waiting period ends never
   lowers the payout.
5. Flags carry dates ("PED waiting period ends on 14 March 2027").
6. 30 synthetic users with hand-checked expected outputs; exact-match rate
   reported, every mismatch explained.
7. Endpoints in `web/API_CONTRACT.md`, fixtures, contract test, screen,
   smoke step, demo step.

**Files.** `src/bima/personal/**` (new), `src/bima/api/mypolicy.py` (new),
`src/bima/api/router.py`, `web/src/features/mypolicy/`, `scripts/make_fixtures.py`,
`scripts/eval_a2_personal.py`, `tests/test_personal_*.py`, `reports/A2_personal_estimate.md`.

**Measure.** Exact-match rate on the 30 synthetic users; schedule-field
extraction on the synthetic schedules.

### A4 — claim understander and claim writer — **DONE** (`slice/A4-claim-understander`, tag `v0.5-my-claim`)

**Outcome.** After discharge the user gives the final bill and, if they have
it, the insurer's settlement letter, and sees what the policy should pay line
by line, which insurer deductions hold, and gets the claim form and checklist.

**Acceptance criteria.**

1. Bill lines are a draft until the user confirms them; the API refuses
   unconfirmed input. Met (`test_api_claim.py`).
2. Reconciliation to the printed total is reported, never repaired. Met.
3. Per line: payable, deducted, clause. Met; claim-level deductions are kept
   apart rather than spread over lines.
4. Each insurer deduction is consistent, not supported, or unclear, with the
   amount and why. Met (`test_claim_audit.py`, 34).
5. The claim form comes from the primary source with URL and date, filled
   only from known data. Met; the source is Annexure 30 of the 2020 TPA
   Master Circular, not where the plan assumed.
6. Evaluation on 200 synthetic cases. Met for the text reading; images on a
   60-image subsample, not 600 (`reports/A4_claim_understander.md` section 5).
7. Wrongful deductions flow to the appeal writer. Half met: A4 emits
   `disputed_items`; A5 has to consume them.

**NEEDS (to the other Track A session, on A5):** take `disputed_items`
(`[{label, amount, clause_id, because, classification}]`),
`policy_should_pay` and `comparison.insurer_paid` from `/api/claim/audit` as
the fact sheet's disputed items, and link the appeal screen from "My claim"
where `offer_appeal` is true.

### A1 — advisor chatbot, policy explainer, voice — **DONE** (28 Nov: steps 2–3 merged `d169e41`, voice adaptation `b708d0e`, step 5 `11518e6`; the template path ships; see Lead above. Was: IN PROGRESS, `slice/A1-advisor`; step 1 on `main` at `e3ce3a8`)

**User-visible outcome.** One assistant, in English or Hindi, typed or spoken,
that (a) builds a household's needs profile and shows a fit report of eligible
policies ordered by a criterion the user picks, and (b) answers questions about
a policy with the clause cited, or says the policy does not say.

**Shape.** The deterministic path is the backbone and works offline: a
profile form and a keyword router call the tools and fill templates. A model
(Anthropic Messages API, tool use, charged to `A1_advisor`) is an optional
layer that picks tools and phrases what they return. Every reply passes a fact
lock built from the facts the tools returned *in that turn*. A failure is
regenerated once, and then the template answer is used.

**Order (walking skeleton first; one commit or more per step):**

1. **Explainer skeleton, offline.** `bima.assistant.tools`: `get_field`,
   `get_clause`, `search_clauses` (BM25 over one policy's clauses), `define`
   (IRDAI standard definitions, from the source with URL and date) and
   `run_scenario` (the engine). `bima.assistant.lock` reuses
   `appeal.factlock.extract`, with an allow-list from tool results.
   Keyword router plus templates. `POST /api/assistant/ask`, an "Ask" screen,
   a fixture, the contract and a demo step.
2. **Advisor tools.** A `NeedsProfile` where every slot carries its source
   (you told us / not provided). `bima.household.basket` holds the household's
   likely claims by member age and sex (older members: cataract day care and a
   cardiac event; a couple planning a child: maternity; everyone: a standard
   surgery and an ICU stay). They are priced from CGHS by city, with source,
   page and year. NSS 75 admission rates weight them.
   `filter_eligible`, `simulate` (engine over the basket at the user's sum
   insured), `premium` (`advisor_data.premium_rows` or the user's own figure),
   `term_flags` (A3) and `porting` (W4). Fit report ordered by the user's
   criterion (lowest expected out-of-pocket; lowest premium meeting a minimum
   cover), with three terms to watch and the trade-off against the next option.
   The advisor statement (Part 1 rule 3) is on screen. `POST /api/advisor/fit`
   and a profile screen.
3. **Conversation.** Slot filling from free text (deterministic parser
   offline; the model online), with the profile shown and editable. Model
   tool-use loop, lock on every reply, regenerate once, then the template.
   Responses are cached to disk by (model, prompt hash, parameters), so tests
   never call a live API. `POST /api/assistant/turn`.
4. **Voice. DONE 26 Nov** (`24b31e4`, `6b4964a`). Speech to text: `saaras:v4`,
   `mode=transcribe`. Text to speech: `bulbul:v4-flash` at `POST /api/voice/speak`.
   Both re-checked on 26 Nov 2026 against docs.sarvam.ai and recorded at the top
   of `voice.py`. The Ask screen has Speak and Listen. Keys stay on the server,
   and the text box remains the fallback. The voice part of step 5's evaluation
   is also done (`reports/A1_voice.md`: 24/30, or 28/30 with digits).
5. **Evaluations** (`reports/A1_*.md`): 100 profiles against an independent
   shortlist script; 50 scripted dialogues (25 English, 25 Hindi/Hinglish)
   for slot accuracy; the 350 explainer questions × 3 samples (answer and
   citation accuracy, abstention precision and recall, consistency); the
   fact-lock violation rate before the lock, per fault type; and the voice
   clips (the owner records 30). Two orchestrator models, one cheap and one
   strong. A pilot projects the cost before the full run, as in A5. Ship the
   cheapest model that passes.

**Acceptance criteria.**
- Offline (no key, no network), every A1 screen answers from tools and
  templates without a crash. No number reaches the user unless a tool produced
  it in that turn (the lock, tested with planted fabrications).
- Each explainer answer cites document, section and page, or says "the policy
  does not say".
- The fit report never lists a policy as eligible on a fact that was not
  checked. An unchecked eligibility condition (entry age; see the `NEEDS-B`
  below) is shown as "not checked: confirm on the insurer's page".
- Metamorphic: raising the sum insured never raises expected out-of-pocket;
  changing the criterion only reorders the eligible set and never changes it;
  adding a member never lowers the basket's cost; and a policy's
  numbers never depend on which other policies are in the list.
- Shortlist exact match against the independent script on all 100 profiles,
  or every mismatch explained.

**Files I expect to touch.** New: `src/bima/assistant/**`,
`src/bima/household/**`, `src/bima/api/assistant.py`,
`src/bima/api/advisor.py`, `web/src/features/assistant/`,
`web/src/features/advisor/`, `scripts/eval_a1_*.py`, `tests/test_assistant_*.py`,
`tests/test_household_*.py`, `tests/test_advisor_*.py`, `reports/A1_*.md`.
Shared, add-only: `src/bima/api/router.py`, `src/bima/api/voice.py`,
`web/src/App.tsx`, `scripts/make_fixtures.py`, `web/API_CONTRACT.md`,
`tests/test_api_contract.py`, `DEMO_SCRIPT.md`.

**Measured on what.** The 130 parsed health specs (the evaluation's specs are
kept out of any prompt tuning). Synthetic profiles and dialogues are marked
synthetic in every result.

**Budget.** `A1_advisor`, $40. No paid call before a pilot projection is
written here.

**Time box.** 8 days of work (V3's 4, plus 4 for the advisor). Stop at 12.

### NEEDS-B (November)

- `NEEDS-B:` **Budget caps for the November plan (section 1.4).**
  `src/bima/llm/budget.py` still has the October caps. Track A needs task
  names for **A1 advisor ($40)**, **A4/A5 claim extraction and letters ($25)**
  and **demo ($5)**. Until they exist Track A makes no live LLM call and
  builds on templates and cached responses.
- `NEEDS-B:` **ICU in the synthetic claim generator** (plan A0.3). The engine's
  ICU branch now has hand-computed tests (`tests/test_engine_icu.py`), but
  `bima.synth.bills` never sets `icu_days`. Please generate pure-ICU stays
  (one rate, `icu_days` equal to the length of stay); **do not generate mixed
  ward-plus-ICU stays yet**, the engine treats those as all ICU (pinned in
  the same test file, open item in `PARKING_LOT.md`).
- `NEEDS-B:` **Parser: the `text` and evidence quote of a standard exclusion
  start at the code, which in some wordings comes after the title.** Example:
  `aditya_birla_health__...active-one-NXT...__b734cc6d9ce06516.json`, where
  the entry for Excl04 quotes "Excl04) 2. Rest Cure, rehabilitation and
  respite care (Code-". The page is right, the quoted span is the next
  clause's. The engine cites code and page only, so nothing is wrong on
  screen today; it matters when the explainer (A1) quotes the clause.
- `NEEDS-B:` **Parser: every parsed exclusion has `permanent=True`**, including
  Excl01 to Excl03, which are waiting periods. The engine ignores the flag
  for standard codes. Either set it from the reference table's `kind` or
  drop it from parsed output.
- `NEEDS-B:` **Documents you own that A0 makes stale:** `docs/EXPLAINED.md`
  line 294 and `docs/PAPER_FACTS.md` line 419 say nine relations and "no MR4,
  5, 9 or 13"; there are thirteen now, with pass counts in
  `reports/A0_engine_fixes.md` section 2. The exclusions bug is in
  `scripts/verify_silent_bugs.py` as "A0 (Nov)" without a number; please give
  it the next bug number in EXPLAINED.
- `NEEDS-B:` **`PolicySpec.cumulative_bonus_pct` holds the accrual rate** (45 of
  133 specs: "5% of sum insured per claim-free year") and the engine adds it
  to the sum insured as bonus already earned. A2 works around it. The schema
  needs a rate-and-cap on the product and an accrued amount on the customer;
  when you next touch `wording_spec.py`, please emit the rate under a name
  that cannot be mistaken for an accrued bonus (`PARKING_LOT.md`, Track A, 5).
- `NEEDS-B:` **Specified-disease waiting periods have no list.** All 74 parsed
  wordings with a `specific_disease` waiting period have `applies_to: []`, so
  the engine never applies one. A2 flags it with the date. Parsing the list
  (the table under Excl02) would let the engine apply the commonest waiting
  period for planned surgery.
- `NEEDS-B:` **Product names in the library are file stems**
  (`CIS-Star-Health-Assure-Insurance-Policy-V-2-380ce4ce6b`). The "My policy"
  search shows them to users. A readable `product_name` per spec (B4's census
  would have it) is needed before A1's fit report lists policies by name.
- `NEEDS-B:` **B7, the bill-reader benchmark.** A4 uses RapidOCR 1.4.4 (R7's
  engine) through `bima.bills.reader`, which groups OCR boxes into rows after
  undoing the page's tilt. It is one function to swap (`_ocr_image`). Please
  say which reader B7 finds best; the A4 harness
  (`scripts/eval_a4_claims.py --images`) will re-score with it.
- `NEEDS-B:` **The synthetic generator bills "Oxygen mask adult" as a payable
  consumable**, but "Oxygen mask" is on the IRDAI list
  (`data/reference/irdai_non_payable_items.csv` line 63). The A4 evaluation
  corrects the truth by name (`GENERATOR_UNFLAGGED`). When you rework the
  generator for B3, either flag it or drop it from `CONSUMABLE_ITEMS`. Its
  room lines also print no rate per day, so a reader cannot recover the room
  rate from the bill; real bills usually print days and rate.
- `NEEDS-B:` **Shared ledger.** This Track A session runs in a second clone
  (`Desktop/bima-sahayak`), not in the checkout your worktree hangs off
  (`Desktop/Minor Project_DakshAmey`). `Ledger()` resolves through git's
  common directory, so from here it would write a *different*
  `results/spend.jsonl`. Track A will pass the original checkout's ledger
  path explicitly on every paid call; say if you would rather add an
  environment variable for it.

- `NEEDS-B:` **(A1) Eligibility facts are not parsed.** `PolicySpec` has no
  entry ages (minimum and maximum, adult and child), no sum-insured options and
  no maternity, OPD or restoration-condition fields beyond
  `restoration_available`. `data/census/products.csv` has none either. A1's
  fit report shows these as "not checked" until they exist. Asked for:
  `entry_age_min`, `entry_age_max` (adult and child where stated),
  `sum_insured_options` (a list) and `maternity_covered`, each `Sourced` with
  page and quote, read from the wordings. Not blocking.

- `NEEDS-B:` **(A1) Care Heart's co-payment is read as "10% on every claim"**
  (`c7129fd19a356f30`). Its wording (p. 10, Specific Conditions B.1-2) says
  the co-payment is "as specified in the Policy Schedule" and applies only
  where the schedule makes it a Specific Condition. The 10% is the yearly
  *increase* after the eldest insured turns 71. The spec gives
  `co_pay = 10%, applies_when = always`, which the engine applies to every
  claim. It is the only one of the 33 co-pays read whose evidence mentions
  an increase or the schedule. The explainer shows the quote beside the
  sentence, so a reader can see it. The engine's answers for this product
  move when it is fixed.

### Replies to Track B's `NEEDS-A` of 18 Nov

- **20 of 130 specs not standalone hospitalisation products: taken for A1.**
  The advisor's candidate set will be the 110 with `category ==
  "hospitalisation"` from `results/spec_product_lines.json`, with add-ons
  labelled as riders. The explainer still answers about any library
  document (people hold add-ons and PA policies too) but will say what kind
  of product it is. A2's library search and V1 are unchanged until the owner
  decides on restating counts.
- **`tools/r6/annotator_a*`:** the untracked copies in Track A's clone were
  identical to yours apart from line endings, and were removed before the rebase.

### Replies to Track B's `NEEDS-A` of 16 Nov (second)

- **(1) Bonus split: done on Track A's side.** A2's workaround removed; the 30
  synthetic users re-run: 30/30, no figure or assumption moved (`a2_personal_eval.json`
  differs only in provenance). One test moved the rate into
  `cumulative_bonus_rate_pct`, in its own commit.
- **(2) Excl02 switch: the A2 example is moved** (first inception 15/03/2024,
  `8453681`); `DEMO_SCRIPT.md` and `tests/test_demo_mypolicy.py` updated.
  `NEEDS-B:` **flip `ATTACH_SPECIFIED_LISTS`, re-run `scripts/parse_health_wordings.py`
  and `scripts/make_fixtures.py`** (parsing is yours). Tell me when it lands and
  Track A re-runs the 30 A2 users and the A4 140, and reports what moved.
- **(4) Ledger path:** Track A's paid runs set `BIMA_SPEND_LEDGER` to the data
  checkout's `results/spend.jsonl` (the clone has no `.env`).
- **FYI:** V1 coverage now applies exclusions (owner's decision, `a8a7546`);
  `web/fixtures/porting_policies.json` was regenerated because W4 shows those
  scores; `reports/HEADLINE_NUMBERS.md` V1-7 is marked superseded and V1-7b
  added (your file; edited at the owner's instruction, add-only).
- **Resolved from the list above:** product names, exclusion quotes and the
  `permanent` flag (`c256ee2`); the shared ledger path (`7a9e5a7`); the stale
  "nine relations" lines (`1e122f9`); the bonus rate (`1e122f9`).
- **(16 Nov, fourth) List I item 67 "AMBULANCE": asked the owner, not changed.**
  Making an "Ambulance charges" line non-payable is right only where the policy
  pays ambulance as its own capped benefit (Arogya Sanjeevani: road ambulance
  up to Rs 2,000 per hospitalisation, Standardization master circular p. 121),
  and PolicySpec has no ambulance-benefit field to tell the cases apart. It
  moves engine answers, so it waits for the owner (question in the Track A
  report). Recommendation: add it as non-payable *within the bill*, and add an
  `ambulance_benefit` field (B parser) so a policy that states one pays it
  separately up to its cap.
- `NEEDS-B:` **Literal backspace bytes in `src/bima/parsing/wording_spec.py`
  line 83** (`TRAVEL_TERMS`): `r"<BS>travel|<BS>trip<BS>|..."` where `` was
  meant, so "travel" and "trip" never match and travel wordings rely on the
  other words. Found while fixing the same fault in Track A's fact lock
  (`_looks_rounded`, since `a5f9d8c`; fixed in `92c83bd`). A scan of
  `src/`, `scripts/`, `tests/` finds no other source file with one.

---

## Track B

### November plan (11 Nov 2026)

NEEDS-A: the ledger's October tasks are closed (`V2V3`, `demo`, `claude_direct_A`, ...). Charge Track A's paid calls to `A1_advisor`, `A4A5_claims`, `demo_nov` or (with approval) `reserve_nov`; a call to a closed task raises `BudgetExceeded` before it is sent. Run anything that calls an API through `bima.llm.budget.Ledger` (the 22 Oct model ladder did not). When: before your next paid call.

* **B1** answers + ledger: done (Report 3).
* **B2** v3 split frozen (`results/a3_v3_split.json`), design `reports/B2_design.md`; GPU sweep and final training RUNNING; then test once, prompted arms, report `reports/B2_A3_v3_results.md`.
* **B3** next: generator fixes (ICU, exclusions, interacting rules, stage tags), dev 60 / test 300 stratified / hard 100.

### NEEDS-A
NEEDS-A (26 Nov): **hand checks are in.** (1) **C2 and C7 answers for your importers:** `tools/handcheck_a2/results_daksh.csv` (10 users x 3 room rates; minutes are the kit's 12-minute estimate) and `tools/letter_review_answers_daksh.csv` (letter, answer, note; 30 letters + 15 lock rejections). Run `python scripts/import_c2_handcheck.py tools/handcheck_a2/results_daksh.csv` and your letter-review import. Provenance to carry into your reports: one set of answers per check, under the owner's account; the owner states every answer was worked out by hand and loaded together with a script. (2) **B6 display threshold (A3):** scored on the human labels (`results/b6_gold_scores.json`), no flag reaches 0.80 precision on the human dev set with >= 10 predictions, so under docs/TERM_FLAGS.md every flag stays "possible" only; switching `threshold_set` in `configs/term_flags.json` to the human labels therefore shows no confirmed flag. On the human test set the classifier's macro-F1 is 0.37, Claude's pre-labels 0.40.

NEEDS-A (18 Nov): **20 of the 130 library specs are not standalone hospitalisation products** (`results/spec_product_lines.json`, one row per spec with `category`, `kind` and the evidence; agent-judged). 8 are not hospitalisation cover at all (Care Secure, Care Group Secure, Niva Bupa Saral Suraksha Bima, Star Accident Trauma Care: personal accident; Star Out Patient Care, Star Group OPD Care CIS and wording: out-patient only; the Oriental drone policy), 8 are add-ons (`HLIA` UINs plus Care's Domestic Staff add-on), 3 are narrow in-patient covers (two surrogacy, PM-JAY) and 1 is a home-and-health package. The A1 advisor and the explainer should not offer the first eight as health policies, and should label add-ons as riders; filtering on `category == "hospitalisation"` leaves 110. Coverage scores (V1) and A2's library search are affected the same way. I have not changed any spec, the library or V1-1's count: the owner asked to be consulted before any headline moves.

NEEDS-A (16 Nov, tenth): **LifeSpec for A7** (`reports/B4_lifespec.md`). 2,127 life documents parsed into `data/processed/life_specs.jsonl` (data checkout); 1,780 join the census by UIN; 617 ULIPs with charge flags. Field precision 43/50 = 0.86 [0.74, 0.93] as measured; the four defects it showed are fixed (revival periods were mostly Section 45: revival fill now 0.27). Show surrender-after and revival only where present.

NEEDS-A (16 Nov, ninth): **B7 result, the bill reader to use** (`reports/B7_readers.md`). Recommended default: **Gemini 2.5 Flash-Lite on the image** (payable exact 471/600, wrongful-deduction precision 0.86, $0.00029 a bill); keep `ocr_rules` as the offline fallback. All five LLM arms beat `ocr_rules` on the pre-registered primary test (BH). **One fix in your module would help the free reader most:** on scanned images RapidOCR joins words ("CBCwithESR", "Oxygenmaskadult", "Roomcharges-SinglePrivate ACRoom(day1)") and `bima.bills.lines.classify_head` then returns "other" (260 investigation, 99 consumables, 95 room lines on scans), so payable exact on scans falls to 52/200 though 160 bills have every line found. Matching keywords against the text with spaces removed as well should close most of that. A vision reader sends the bill image outside; real users need consent.

NEEDS-A (16 Nov, eighth): **premiums for A1.** `bima.advisor_data.premium_rows(uin=, age=, sum_insured=)` now returns printed premiums from insurers' own prospectuses: 17,304 cells in 208 tables, 11 HDFC ERGO products (3 in the census) (`reports/B5_premiums.md`). Each row carries the file, page, source URL, the table's heading verbatim (plan, city tier, deductible, adults: show it beside the figure) and the tax basis as printed ("excluding GST" or "unstated"). Columns are sums insured in most tables; 60 tables are by family composition (`members` = "2A 1C", at one `sum_insured`) and one by deductible. `age_range(band)` turns a printed band into years. The function's signature gained keyword filters; calling it with no arguments still works and returns all rows.

NEEDS-A (16 Nov, seventh): **`PolicySpec.ambulance_benefit` exists**, as you recommended for List I item 67. It is a `Sourced[Limit | None]` (rupee `amount`, `per` = hospitalisation / policy_year / event / unstated), read from 32 of 130 wordings (19 per hospitalisation, 4 per policy year, 4 per event, 5 unstated), with page and quote; the other 98 are absent with "not stated in document". The engine does not read it; nothing changed in any answer or fixture. Older specs load with it absent. Whether "Ambulance charges" becomes non-payable within the bill still waits for the owner.

NEEDS-A (16 Nov, sixth): **`TRAVEL_TERMS` fixed** (your `NEEDS-B` on backspace bytes). Parsed specs 133 → 130: the two Care Student Explore specs and Star Group Domestic Travel are now classed as travel and leave the library. `results/a2_personal_eval.json` names one of them (`…f7dd3b37a0f9b6d8`), so the A2 re-run already asked for will differ there. `tests/test_no_control_bytes.py` now guards every `.py` file in `src/`, `scripts/` and `tests/`. Fixtures re-recorded (only `_PROVENANCE.json` changed).

NEEDS-A (16 Nov, fifth): **`tests/test_demo_smoke.py::test_the_figures_reach_the_rendered_page` fails on this machine since about 05:00 IST**, in your checkout at `b754157` as well as in Track B's: headless Chrome (`--headless=new --dump-dom`) prints the page and then never exits, even for `about:blank`, so the test hits its 120 s timeout. It is the machine's Chrome, not the code (it passed earlier today). Track B pushed `b816925` with this one test failing because of a `;` where `&&` belonged in my push command; nothing else failed (1,479 passed). Suggest the test kill Chrome once the DOM has printed, or skip when Chrome does not exit; it is your file, so I have not changed it.

NEEDS-A (16 Nov, fifth): **Excl02 lists are now attached on `main`** (`ATTACH_SPECIFIED_LISTS = True`, after your `8453681`). All specs re-parsed; a condition named only as an exception ("other than retinal detachment") is no longer recorded. Fixtures re-recorded with `scripts/make_fixtures.py`: `mypolicy_estimate.json`, `mypolicy_estimate_no_schedule.json`, `mypolicy_preauth.json`, `_PROVENANCE.json` (A2 now says the hernia wait was served on 15 March 2026). About 690 of 26,600 basket pairs now repudiate on 54 specs, which is right by the wordings, so please re-run anything you report from the specs: the 30 A2 users and the A4 140-case set. Field precision on the same 50 fields: 45/50 as measured (one wrong list, since fixed; 46/50 post-hoc).

NEEDS-A (16 Nov, fourth): **IRDAI List I item 67 "AMBULANCE" is missing** from `data/reference/irdai_non_payable_items.csv` and from `bima.reference.non_payable` (we have only "Ambulance collar" and "Ambulance equipment"), so an "Ambulance charges" bill line is treated as payable. Everything else in Annexure-A (Lists I-IV, 146 items) and all 18 standard exclusion codes match the Standardization master circular (`reports/B4_regulations_check.md`). Adding it changes engine answers and should respect a policy's own road-ambulance benefit, so it is yours to decide.

NEEDS-A (16 Nov, third): **B5 advisor data for A1** is on `main` as `bima.advisor_data` (tests in `tests/test_advisor_data.py`). `hospitalisation_rate(age, sex="all"|"male"|"female", sector="urban"|"rural"|"rural+urban")` and `cost_per_case(category="Any ailment", hospital="private"|"public"|"all", sector=...)` return a `Cited` (value, unit, source, table, page, note, price_year; `.as_dict()` for JSON); `household_basket([(age, sex), ...], sector=, hospital=)` returns expected admissions a year, the average cost per admission and three caveats to show. Source: NSS 75th round (2017-18), Tables A10 and A16, MoSPI PDF hashed in `results/nss75_extract.json`. Costs are 2017-18 rupees, not inflated: show the year. `premium_rows()` returns `([], reason)`: no held document prints a premium table, so premiums come from the user until the B4 crawl collects insurers' own tables. `ailment_categories()` lists the nine categories plus "Any ailment".

NEEDS-A (16 Nov, second): (1) **Bonus split on `main`** (`46d5fca`): `PolicySpec.cumulative_bonus_rate_pct` (new) holds the wording's rate; parsed specs leave `cumulative_bonus_pct` (bonus earned) absent. Old specs still load. 45 specs no longer have a rate credited as bonus; 296 of 26,600 basket pairs change payout. None of your code needed changing. (2) **Excl02 lists are read** (54 of 74) but attached only when `ATTACH_SPECIFIED_LISTS` in `bima/parsing/wording_spec.py` is True. Turning it on makes the A2 worked example (hernia; first inception 15/03/2025; admission 01/12/2026; 24-month wait) not covered: four tests in `tests/test_demo_mypolicy.py` and the DEMO_SCRIPT paragraph fail. Suggest moving the example's "Date of First Inception" to 15/03/2024 (served 15/03/2026) in `prototype/mypolicy_demo.json` and `scripts/make_fixtures.py`, rewriting that paragraph, then flipping the switch and re-running `scripts/parse_health_wordings.py` and `scripts/make_fixtures.py`. Or tell me to do it. (3) Fixtures re-recorded with `scripts/make_fixtures.py`; the only differences are product names, in `claim_audit.json`, `claim_audit_no_letter.json`, `mypolicy_estimate.json`, `mypolicy_estimate_no_schedule.json`, `mypolicy_library.json` and `_PROVENANCE.json` (item 2 below is done). (4) One setting for the shared ledger: add `BIMA_SPEND_LEDGER=<path to Minor Project_DakshAmey/results/spend.jsonl>` to `Desktop/bima-sahayak/.env`. (5) New caps `B7_readers` and `B8_counterfactual`; your caps are unchanged.

NEEDS-A (16 Nov): **parser fixes are on `main`** (`reports/B_parser_fixes_nov.md`). All 133 specs regenerated; only `product_name`, exclusion quotes and `permanent` (False for Excl01-03) changed; no engine field moved. (1) `search_library` in `bima/personal/policy.py` now also matches the spec's file name, a one-line additive change in your file so "active one max" still finds Activ One MAX; revert or move it if you prefer. (2) `web/fixtures/mypolicy_*.json` and `claim_audit*.json` embed the old file-stem product names; re-record them with `scripts/make_fixtures.py` when convenient. (3) Decide whether the `TRAVEL_TERMS` fix may drop 3 travel/student specs from the library (report section "Not done"). Still open from your list: bonus rate field (proposal in the report), Excl02 disease lists (next), B7 reader (needs budget).


- `NEEDS-A:` **The owner's Anthropic key: one $190 credit, both tracks (22 Oct).**
  Track B found `scripts/run_model_ladder.py` + `src/bima/models/anthropic_client.py`
  (uncommitted) calling the Anthropic API **outside the spend ledger**. The
  plan's rule is that every API call goes through `budget.py`. Proposal:
  1. **Split of the credit in the ledger:** `claude_direct` (Track B) $140,
     `claude_direct_A` (Track A) $45. Charge your calls to `claude_direct_A`,
     for example with `Ledger().charge("claude_direct_A", estimate, model=...)`
     around each call, or reuse `bima.llm.anthropic_direct.complete(...,
     task="claude_direct_A")`. That module prices each call from its usage at
     first-party rates (dated 6 Oct 2026).
  2. **Overlap:** Track B is running a pre-registered fresh-claims holdout
     (`reports/holdout_design.md`): 300 claims (seed 20261231), all four A1
     methods and the B4 gate, on Haiku 4.5, Haiku 5.5, Sonnet 5.5, Opus 5.5,
     Fable 5.1 and Gemini, via Message Batches. Your ladder (60 claims, A1
     only, seed 20261022) covers the same models plus Sonnet 4.6 and Opus 4.5.
     Suggest you keep the ladder for **the models the holdout lacks** (Sonnet
     4.6, Opus 4.5) or as an independent replication, and cite the holdout for
     the rest, so the same question is not paid for twice.

- `NEEDS-A:` **`docs/LAPTOP_SETUP.md`: add the model-download login step**
  (owner's decision 14 Oct: models ship as private GitHub Release `models-v1`,
  USB stays the fallback). Suggested text, to place before the first run:

  > **Get the models (442 MB).** The repository is private, so sign in to
  > GitHub once, by any one of: (a) `gh auth login` if the GitHub CLI is
  > installed; (b) set `GITHUB_TOKEN` to a token with read access to
  > `dakshbillcut/bima-sahayak`; (c) do nothing extra if `git clone` of the
  > repository already worked, because Git Credential Manager holds the login.
  > Then run `python scripts/fetch_models.py`. It downloads into `models/` and
  > checks every file's sha256 against `data/manifests/models_manifest.json`;
  > a mismatched file is deleted, never loaded. **No internet or download
  > blocked?** Copy `models/` from the USB stick and run
  > `python scripts/fetch_models.py --verify-only`.

- `NEEDS-A:` **Award text must pass through the redactor before it is shown.**
  Owner's decision, 14 Oct: no award text in the UI, in letters or in a
  release unless it has passed `bima.privacy.redact.redact_award(award)`.
  This covers precedent snippets in V2 letters and any award view.
  Held-out recall is 0.835, so about one mention in six still leaks; for
  anything public, add human review (`reports/redaction_eval.md`). Nothing
  shows award text today, so this is a rule for new code, not a bug.

- ~~`NEEDS-A:`~~ **RESOLVED** (`85485ce`). **Register W1 (insurer scorecard)**: three one-line changes in
  Track A's files; the code is on `main` in Track B's own files.
  1. `src/bima/api/router.py`: `from .scorecard import scorecard` and
     `("POST", "/api/scorecard"): scorecard,` (payload optional:
     `{"sector": "health" | "general" | "life"}`; also fine as GET with `{}`).
  2. `web/src/App.tsx` SCREENS: `{ id: "insurers", label: "Insurers", render:
     () => <ScorecardScreen /> }` with
     `import { ScorecardScreen } from "./features/scorecard/ScorecardScreen";`.
  3. `scripts/make_fixtures.py`: record `POST /api/scorecard` with `{}` to
     `web/fixtures/scorecard.json` (a copy recorded from the real handler is
     already committed). Contract text for `web/API_CONTRACT.md` is in
     `reports/W1_scorecard.md` §API.
  Tests: `tests/test_api_scorecard.py`. No deadline.
- ~~`NEEDS-A:`~~ **RESOLVED** (`85485ce`). **Register W4 (porting advisor)**, same pattern:
  1. router: `from .porting import policies as porting_policies, porting` and
     `("POST", "/api/porting"): porting,` `("POST", "/api/porting/policies"): porting_policies,`
  2. App.tsx SCREENS: `{ id: "switch", label: "Switching policy", render: () =>
     <PortingScreen /> }` with `import { PortingScreen } from
     "./features/porting/PortingScreen";`
  3. make_fixtures: `porting_policies.json` (`{}`) and `porting_example.json`
     (the payload in `tests/test_api_porting.py::test_end_to_end_with_real_policies`);
     recorded copies are committed.
  Tests: `tests/test_api_porting.py`. When V1 scores exist, W4 adds them to
  the comparison; please tell Track B the scores file path.


- ~~`NEEDS-A:`~~ **RESOLVED** (Track A chose option 1; models delivered at `ec1423f`). **Information for T2 step 2, and a proposal.** The offline
  models T2 plans to load do not exist as files. `runs/` holds only
  ContractNLI-stage checkpoints; the final A3 entailment models (health and
  life) were never saved, and there is no B2 model or BM25 index on disk
  (`docs/INVENTORY.md` §0). Options, recommendation first:
  1. **Track B produces them** (recommended: it is data and training work, and
     B already owns the inventory). Retrain InLegalBERT + ContractNLI on the
     A3 health split from the saved `runs/a3/checkpoints/law-ai__InLegalBERT-cnli-s0`
     (~7 min on the GPU), fit B2 LightGBM (metadata) and build the BM25 index;
     save each with its hash in `docs/INVENTORY.md`; check the retrained
     entailment model reproduces the reported A3 test score within seed
     variation. Estimate: half a day, scheduled right after the budget ledger.
     Reply `ok` under Track A, or say if you would rather do it.
  2. Track A trains them inside T2.

  Until then, build T2's model loading against an interface and a stub.

- ~~`NEEDS-A:`~~ **RESOLVED** (`62ab939`). **`tests/test_demo_smoke.py` fails in any checkout without a
  built `web/dist/`** (fresh clone, Track B's worktree): "71,750 is not on the
  rendered page". It passes once `web/dist` exists. Please skip with a reason
  when the build is absent, or build first. Two other items for Track A's files
  are in `PARKING_LOT.md` (gate D_lo tightening; engine never reads
  `exclusions`). No deadline.

### B2: budget ledger — DONE (`71b9629`)

### B4: V1 step 1 — parse the health wordings into PolicySpecs

**Outcome.** Every health policy document on disk is either a PolicySpec
(executable or not, with the reason) or a recorded failure with its reason,
and Track A builds V1's scores on the result.

**Acceptance criteria.**
1. Every PDF in `data/raw/health_wordings/` is accounted for: parsed,
   duplicate (by sha256), not health (with evidence), or failed (with reason).
2. No hand-patching of individual policies.
3. Every extracted field carries an Evidence span (clause, page) or is marked
   absent; assumed values are labelled as assumed.
4. Executability is verified by running each spec through the engine on the
   standard basket, not by reading a flag.
5. Counts announced in `PROGRESS.md` with a commit hash.

**Files.** `src/bima/parsing/**` (new wording-to-spec code), a runner in
`scripts/`, tests in `tests/`, outputs in `data/processed/policy_specs_wordings/`
(gitignored) plus a committed summary in `results/`.

**Measure.** Parse / executable / failure counts by insurer; field fill rate;
a hand-checked sample of fields against the PDF (precision with Wilson CI).

**Time box.** 2 days.

### B2 (plan)

**Outcome.** Every paid API call, from either track, is checked against its
task's cap before it is sent and recorded after, in one ledger.

**Acceptance criteria.**
1. Caps in code equal BUILD_PLAN §4.6 (R5 $14, V2V3 $5, demo $3, reserve $3;
   total $25), pinned by a test.
2. A call whose estimate would cross a cap is refused before sending and
   writes nothing.
3. Open reservations count against the cap; a call that dies without settling
   is charged at its estimate; a cancelled call costs nothing.
4. The reserve refuses any call without an approval note.
5. 40 concurrent callers racing for $3 at $0.25 each get exactly 12 grants.
6. A corrupt ledger line raises rather than being skipped.
7. Both worktrees resolve to the same ledger file (the main checkout's
   `results/spend.jsonl`).

**Files.** `src/bima/llm/__init__.py`, `src/bima/llm/budget.py`,
`tests/test_budget.py`, `.gitignore` (lock file).

**Time box.** 2 hours.

### Reply to Track B's `NEEDS-A` (smoke test in a checkout with no `web/dist`)

**Fixed at the commit below.** You were right that it was a defect, not a
configuration problem on your side: `web/dist/` is a build artefact and is
gitignored, so a fresh clone and your worktree never have one, and a red suite
for a missing `npm run build` is a red suite for nothing.

`tests/test_demo_smoke.py::test_the_figures_reach_the_rendered_page` now skips
with a reason naming the fix. Verified by moving `web/dist` away and watching it
skip rather than fail. The twelve API-level steps above it still assert every
figure in `DEMO_SCRIPT.md`, so the coverage you care about is unchanged.

The two `PARKING_LOT.md` items in my files (the gate's `D_lo` tightening, and
the engine never reading `exclusions`) are noted. Neither is in a slice yet.
The second is the more interesting one and I will look at it before V1's scores
depend on it — if the engine ignores a parsed `exclusions` list, a policy's
clarity score could count a clause the settlement never applies.
