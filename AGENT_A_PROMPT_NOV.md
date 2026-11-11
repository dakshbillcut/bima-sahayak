# Bima Sahayak: Agent A (Track A, Product), November build plan

**You are Track A.** Track B (research and data) runs in parallel from its own prompt. Part 1 is shared with Track B; Part 2 is your queue. Your first action: read Part 1, then `docs/BUILD_PLAN.md` sections 3 and 4, then verify section 1.3's feature table against the repository and correct `FEATURES.md`.

## Part 1: Shared context (identical in both agents' prompts)

This replaces the task list, schedule and budget in `docs/BUILD_PLAN.md`. Its rules (section 3), working method (section 4: vertical slices, tests first, definition of done, stop rules) and parallel-working rules (section 4.7: worktrees, file ownership, `NEEDS-A:` / `NEEDS-B:` lines) **still apply unchanged**. Read this whole document, then `docs/BUILD_PLAN.md` sections 3 and 4, then `PROGRESS.md`, `TASKS.md` and `FEATURES.md`. **If anything here disagrees with the repository, the repository wins: record the disagreement in `PROGRESS.md` and tell me in your next report.**

There are no dates. Everything is due as soon as possible, and the goal is a complete product and a publishable research paper. Work continuously through your queue; never idle waiting for the other track.

### 1.1 Decisions made by the owner on 11 November (do not reopen)

| # | Decision | What it means |
|---|---|---|
| N1 | **The demo has happened.** | R6 (silver PolicySpecs) can start now. |
| N2 | **No fixed deadline; finish as early as possible.** | Complete every feature in section 1.3 and every research item. Nothing is cut without asking. |
| N3 | **The parsed award corpus may be published with names**, on the owner's decision and the professor's permission. | Record the decision and who made it in `docs/PERMISSIONS.md`. Publish with a datasheet and a takedown contact (Track B, task B9). Don't add redaction unless asked. |
| N4 | **Anthropic budget is $200** (plus the remaining Gemini and Sarvam credits). | Update the ledger caps (section 1.4). |
| N5 | **Approved: re-split A3 health by book and retrain; build fresh, frozen claim sets and re-run the main LLM comparisons on them.** | Track B, tasks B2 and B3. |
| N6 | **The corpus does not yet cover all Indian health and life products.** | A census-first coverage task (Track B, task B4). |
| N7 | **Five user-facing capabilities must exist** (section 1.3): a policy-advice chatbot with voice; a model that flags bad or dicey terms; a pre-hospitalisation estimate personalised to the user's own policy; a claim understander and writer that works from the hospital bill; an appeal writer. | Track A builds the product; Track B builds the data and models behind them. |
| N8 | **The research paper needs full detail.** | Every number, method, setting and decision goes into `docs/PAPER_FACTS.md` with its source file (Track B, task B10). |

### 1.2 Rules that bind the new features (in addition to BUILD_PLAN section 3)

1. **Tools decide, the model explains.** Every rupee, date, eligibility decision, ranking position and score comes from deterministic code. The chatbot's LLM chooses tools and phrases results; any number in its reply that did not come from a tool fails the fact lock and is regenerated or replaced by a template.
2. **Personalised means the user's own facts.** A personal estimate uses the user's sum insured, cumulative bonus, deductible, co-pay, room category, policy start date, members, declared conditions and claims already made this year. Any of these the user hasn't given is **asked for**, never assumed; if the user skips it, the screen shows the assumption and its effect.
3. **Advice is decision support with criteria the user controls.** The advisor never ranks policies by its own judgement. It filters by eligibility, computes each policy's outcome on the user's own claim basket, and orders by a criterion the user picks (for example lowest expected out-of-pocket, or lowest premium meeting a minimum coverage). It shows trade-offs and citations, links only to the insurer's own page, takes no commission, and says on screen that it is not a recommendation by a licensed adviser. Record in `docs/LIMITATIONS.md` that a public launch needs legal review or a licensed partner.
4. **Bills and letters from users are confirmed by the user.** Extracted bill lines are shown for confirmation before the engine runs on them. Uploaded documents are processed in memory and not stored unless the user opts in.
5. **No aggregator scraping, no quote engines, no fabricated personal data** in any form, ever. Premiums come from insurers' own published premium tables or from the user.

### 1.3 Feature analysis: everything discussed in this project, and what exists

Status as of the 11 November dossier (head `be1bb37`). **Built** means demo-able with tests. Verify each row against the repository first and correct it in `FEATURES.md`.

| # | Feature (as discussed) | Status | What exists | What is missing | Task |
|---|---|---|---|---|---|
| 1 | **Advisor chatbot: understands you and advises which policy to get, with voice** | Not built | Nothing conversational. Sarvam voice wiring exists on the server, endpoint unverified | Everything: dialogue, needs profile, eligibility filter, personal claim basket, premiums, fit report, voice in and out | A1 (Track A), B5, B6 (Track B) |
| 2 | Policy explainer Q&A ("ask about my policy"), English and Hindi | Not built (V3) | Tool design only | All of it | A1 |
| 3 | **Model that flags bad or dicey terms in policies** | Partial | Four deterministic clarity detectors (precision 0.98 to 1.00), clarity and coverage scores (V1) | (a) Unfavourable substantive terms compared with the market; (b) a trained clause classifier for ambiguous and dual-meaning wording; (c) evidence from Ombudsman awards of which clause types are disputed | A3 (Track A), B6 (Track B) |
| 4 | **Pre-hospitalisation estimate, personalised to your policy** | Partial | V0: estimate for a policy picked from the parsed library, by room choice | Upload of your own wording and schedule; personal fields; actual dates for waiting periods; claims already made; hospital's written estimate as input | A2 |
| 5 | Pre-authorisation pack | Built (W2) | IRDAI cashless form filled from the policy | Use the personalised policy from A2 | A2 |
| 6 | **Claim understander and writer, from the hospital bill** | Not built | Engine, gate, OCR experiment (R7) on synthetic bills | Bill upload, OCR and extraction, reconciliation, user confirmation, comparison with the insurer's settlement letter, wrong-deduction finder, reimbursement claim form and checklist | A4 (Track A), B7 (Track B) |
| 7 | **Appeal writer** (insurer grievance and Ombudsman) | Core built (V2) | Rules from the primary source, four-state eligibility, fact sheet, fact lock, both letters, two endpoints | DOCX and PDF export, screen, input from the claim understander, 450-letter evaluation | A5 |
| 8 | Claim audit (engine and gate) | Built | 8-stage engine, two-sided gate | Engine never reads `exclusions`; 4 planned metamorphic relations missing | A0 |
| 9 | Insurer scorecard | Built (W1) | Published returns and award outcomes | Care and Star figures held back; extend to all insurers in the census | B4 |
| 10 | Porting advisor | Built (W4) | Window and credits from the policy's clause | Feed into the advisor (A1) | A1 |
| 11 | "My policies" portfolio and underinsurance | Not built (W3) | Nothing | Merges with A2's onboarding | A6 |
| 12 | ULIP / endowment true cost and mis-selling red flags | Not built (V4 + W5) | W5 award research | Calculator, benefit-illustration parser, red flags | A7 |
| 13 | Vernacular voice | Partial | Server wiring to Sarvam | Verified API, speech in and speech out, Hindi tests | A1 |
| 14 | Synthetic bills, own benchmarks, trained models | Built, needs fixes | A3, B2, B1, life ladder | A3 re-split, fresh claim sets, human label checks | B2, B3, B8 |
| 15 | Complete market coverage of policy documents | Partial | 214 health PDFs (133 parsed), 2,525 life PDFs, 251 CIS | A census of every product and a coverage report | B4 |
| 16 | Final demo and packaging | Not done (A11) | Laptop zip from October | Everything new | A8 |
| 17 | Blocked by licence or registration: NHCX, Account Aggregator, ABHA, rebroking, Bima Sugam | Out of scope | Workarounds W2, W3 upload, W4 | Nothing; keep stated in limitations | none |

### 1.4 Budget

Update `src/bima/llm/budget.py` (Track B owns it) to these caps, in dollars, enforced before every call and reconciled weekly against the provider console. Record the price source and date used for each model in the ledger, not in code comments.

| Use | Cap |
|---|---|
| B3: fresh-claim re-run of the model ladder, M2, M3 | $70 |
| B6: term-risk clause pre-labelling (two model families) | $15 |
| B5 / B4: document classification, premium-table extraction | $10 |
| B5: R6 second annotator (non-Anthropic family; Gemini credits first) | $5 |
| A1: advisor chatbot and explainer, development and evaluation | $40 |
| A4 / A5: claim extraction, letters, 450-letter evaluation | $25 |
| Demo rehearsal and fixtures | $5 |
| Reserve (ask first) | $30 |

Use the cheapest model that passes each evaluation during development, and report which model each feature ships with and why.

### 1.5 Reporting

Update `REPORT_FOR_REVIEW.md` under your track's heading at the end of each work session, with the nine items from BUILD_PLAN section 8, plus: feature rows changed in `FEATURES.md`, and any `NEEDS-` lines waiting. When a capability from section 1.3 is finished, add a short demo step to `DEMO_SCRIPT.md` with the exact input.

## Part 2: Track A queue

Do these in order, one vertical slice at a time, each to the definition of done in BUILD_PLAN 4.4 (tests, contract, fixtures, screen, smoke test, report, demo step, tag). Where a task depends on Track B, the "if not ready" note says what to build first. A1's walking skeleton may start on the existing 133 policies as soon as A4 is done.

### A0. Engine fixes (first, small)

1. **Use the `exclusions` field.** The engine never reads it. Apply permanent and specific exclusions at the admissibility stage, with the clause cited; known-answer tests for at least one exclusion per IRDAI standard code that appears in the parsed specs.
2. **Implement the four missing metamorphic relations** (MR4 remove a payable line, MR5 head separability, MR9 deductible, MR13 claim splitting) or, if one is false for a correct engine, document why in its own commit. Each relation must kill at least one planted mutant.
3. **ICU path:** make sure the engine's ICU handling is exercised by tests (Track B adds ICU to the synthetic claim generator; coordinate with a `NEEDS-B:` line).
4. Report any change in headline numbers; ask before merging anything that moves one (BUILD_PLAN section 7).

### A2. "My policy" and the personalised pre-hospitalisation estimate

**Outcome:** a user uploads their own policy (or picks it by UIN from the library) and their schedule or e-card, answers a few questions, and gets an estimate for a planned admission that uses their own sum insured, bonus, deductible, co-pay, room entitlement, policy dates and claims already made.

1. **Onboarding:** upload the wording (or choose from the parsed library by UIN or name); upload the schedule, renewal notice or e-card. Parse personal fields into a `PersonalPolicy` that wraps the `PolicySpec`: sum insured, cumulative bonus, deductible, co-pay, room category or limit, policy start date and continuous-coverage start (for waiting periods), insured members with ages, declared pre-existing conditions, claims paid this policy year. Every field shows its source: "from your schedule, page 1", "you told us", or "not provided".
2. **Ask, don't assume:** a short form (or the chatbot, later) asks for any missing field that affects the estimate. Skipped fields show the assumption used and how much the estimate moves if it is wrong (compute both).
3. **Inputs for the estimate:** procedure from the 2,814-procedure list, **or** the hospital's written estimate uploaded (parse its line items, user confirms), city tier, room options, expected length of stay, planned admission date, network or non-network hospital.
4. **Output:** for each room option, what the policy pays and what the user pays, every deduction with its clause, the gate interval, and flags with dates (for example "PED waiting period ends on 14 March 2027; admission before then is not covered for this condition"). Remaining sum insured after claims already made.
5. **Hand-offs:** the pre-authorisation pack (W2) and the advisor (A1) use the `PersonalPolicy`.
6. **Tests:** known-answer cases; metamorphic (a cheaper room never raises the user's share; more remaining sum insured never raises it; admission after a waiting period ends never lowers the payout); a test that the personal estimate differs from the generic one when, and only when, a personal field differs.
7. **Evaluation:** 30 synthetic users (schedules plus a hospital estimate each) with hand-checked expected outputs; report exact-match rate and every mismatch explained.

### A5. Appeal writer: finish V2

1. DOCX and PDF export (pick one small library, record why); the side-by-side screen (letter, fact sheet, eligibility).
2. **Input from the claim understander (A4):** wrongful deductions become the fact sheet's disputed items automatically.
3. Precedents: state in the report exactly how they are retrieved (B1 dense retriever over the award corpus, if not already). Only awards with a real case number are cited.
4. **Evaluation:** 50 synthetic dispute scenarios × 3 models × 3 samples = 450 LLM-written letters. Report the fact-lock violation rate **before** the lock, per fault type, with intervals, and after (should be zero). Prepare `tools/letter_review.html` with 30 randomly chosen letters for the owner to read for errors the lock can't see (right numbers, wrong reasoning); record the findings.

### A4. Claim understander and claim writer, from the hospital bill

**Outcome:** after discharge, the user uploads the final bill (and optionally the discharge summary and the insurer's settlement letter or deduction sheet) and sees what the policy should pay, line by line, which of the insurer's deductions look wrong and why, and gets the filled claim form and checklist. Wrongful deductions flow into the appeal writer.

1. **Reading:** OCR with deskewing (R7 showed straightening raises full reads on poor scans from 17 to 49 of 60), then structured extraction of line items (description, category, quantity, rate, amount, date). Use the reader Track B's B7 benchmark finds best.
2. **Reconciliation, deterministic:** line items must sum to the printed total and to any category subtotals; any mismatch is shown, never silently fixed.
3. **User confirmation screen:** the user checks and edits the extracted lines before anything is computed.
4. **Adjudication:** run the engine with the user's `PersonalPolicy` (A2). Output per line: payable, deducted, clause.
5. **Compare with the insurer:** parse the settlement letter or deduction sheet (line or category level). For each insurer deduction: **consistent with the policy** (clause), **not supported by the policy** (amount and why), or **unclear** (needs a document). Total "amount you may be owed", with the gate interval.
6. **Writer:** the reimbursement claim form from the primary source (IRDAI's standard health claim form; fetch it, store URL and date), filled only from known data with blanks marked; a document checklist for that claim; a cover letter. If anything is "not supported", offer the appeal writer with the fact sheet pre-filled.
7. **Tests:** reconciliation edge cases; engine known-answer cases; deduction-classification known answers.
8. **Evaluation (with Track B's B7 data):** 200 synthetic cases (rendered bills at three scan qualities plus synthetic settlement letters with known injected wrongful deductions). Report: line-item extraction accuracy, reconciliation pass rate, wrongful-deduction detection precision and recall, error in the "amount owed". State on every result that the bills are synthetic.

### A3. Term-risk flags: bad and dicey terms

**Outcome:** for any policy, a "terms to watch" view with three kinds of flag, each with the clause, the reason, and evidence.

1. **Unfavourable terms (deterministic, yours):** compare each policy's `PolicySpec` fields with the distribution across all parsed policies: room-rent cap type and level, co-pay (mandatory, age-based, zone-based), PED and specific-disease waiting periods, disease-wise sub-limits, proportionate deduction scope (all heads or unstated), consumables cover, deductible, restoration conditions, modern-treatment limits. Flag a term when it is worse than a stated percentile of the market (define the percentiles in `docs/TERM_FLAGS.md` and commit before computing). Each flag says "worse than X% of the N policies we have", with the clause.
2. **Dicey wording (model, from Track B's B6):** show the classifier's clause flags (ambiguous or dual-meaning, discretionary, undefined term, conflicting) with its confidence; flags below the precision threshold Track B sets are shown as "possible".
3. **Dispute evidence (from Track B's B6):** for each flagged clause type, how often it appears as a ground in Ombudsman complaints and how often the policyholder won.
4. Integrate into the policy view, the advisor (A1) and the "My policy" page (A2).
5. If B6 isn't ready, ship step 1 with the existing four detectors and add steps 2 and 3 when the handoff lands.

### A1. Advisor chatbot with voice, and the policy explainer

**Outcome:** one conversational assistant, in English or Hindi, by text or voice, that (a) understands a person's situation and produces a fit report of policies that suit them, and (b) answers questions about a policy (theirs or any in the library) with clause citations.

1. **Needs profile (the conversation's job):** members and ages, city and tier, existing cover (including employer group cover), declared conditions, budget, preferences (room type, maternity, OPD, restoration), planned events. Slot-filling with confirmation; the profile is shown and editable.
2. **Tools (the only source of facts):** `filter_eligible(profile)` (entry ages, sum-insured options, waiting periods vs planned events); `personal_basket(profile)` (claims likely for this household, priced at their city tier from CGHS / PMJAY: for example cataract and cardiac events for older members, maternity for a young couple, a standard surgery and an ICU stay); `simulate(policy, basket, sum_insured)` (the engine); `premium(product, profile)` (Track B's extracted premium tables, or the user's own quote; never scraped); `term_flags(policy)` (A3); `porting(current_policy, candidate)` (W4); and for questions: `get_field`, `get_clause`, `search_clauses` (BM25 over that policy), `run_scenario`, `define` (IRDAI standard definitions).
3. **Fit report:** eligible policies ordered by the criterion the user picks; for each, expected out-of-pocket on their basket, premium where known, the three most important terms to watch, and the trade-off against the next option. All numbers from tools, all claims cited, the advisor rule in Part 1, rule 3, on screen.
4. **Fact lock** on every reply (reuse V2's): any number, date, clause or UIN not produced by a tool in this turn fails; regenerate once, then fall back to a template answer.
5. **Voice:** Sarvam speech-to-text for input and text-to-speech for replies, Hindi and English. Verify the current endpoints, model names and limits from Sarvam's official documentation and record them with the date at the top of `voice.py`. Keys stay on the server; text box fallback offline.
6. **Evaluation (record each in `reports/A1_*.md`):**
   - Shortlist correctness: 100 synthetic profiles where the expected shortlist under a fixed criterion is computed independently by a simple script; report exact match.
   - Profile extraction: 50 scripted dialogues (25 English, 25 Hindi or Hinglish); report slot accuracy.
   - Explainer: the planned 350-question set (200 field, 50 scenario, 50 unanswerable, 50 Hindi), 3 samples each; answer accuracy, citation accuracy, abstention precision and recall, and consistency across the 3 samples.
   - Faithfulness: fact-lock violation rate before the lock, per fault type.
   - Voice: 30 clips (the owner records 15 Hindi and 15 English questions, about 20 minutes); report whether the transcript led to the right answer. Report a word error rate only if reference transcripts are typed.
   - Compare at least two orchestrator models (one cheap, one strong) on all of the above; ship the cheapest that passes.
7. **If Track B's census (B4) or premiums (B5) aren't ready:** build on the 133 parsed health policies and user-entered premiums, and widen when the handoff lands.

### A6. "My policies" and underinsurance (W3)

Builds on A2's onboarding: several policies per household (health, term, ULIP, endowment), renewal dates, premiums, overlaps and gaps; health underinsurance in rupees on the household's own basket (A1's `personal_basket`); life cover against an income multiple the user can change. Tests and evaluation as in the original W3 design.

### A7. ULIP and endowment true cost with mis-selling red flags (V4 + W5)

As designed in `docs/BUILD_PLAN.md` V4 and W5: benefit-illustration parser and manual form, IRR in each illustrated scenario, comparison with term cover plus an index fund at stated assumptions, charges breakdown, red flags each tied to a regulation or to the W5 award evidence. Use Track B's life product census (B4) for real illustrations.

### A8. Final pass

Full smoke test across every screen, `DEMO_SCRIPT.md` covering all five capabilities in section 1.3, `docs/LAPTOP_SETUP.md` updated, `dist/bima-laptop.zip` verified from a clean unpack, final tag. `FEATURES.md` shows every row built, built as a workaround, or out of scope with the owner's agreement.

## Part 3: Questions Track A answers for the record

Answer in `REPORT_FOR_REVIEW.md` under "Track A answers", with file paths. Say "not recorded" where something wasn't recorded.

1. Every screen and API route that exists now, one line each.
2. How V2 retrieves precedents today.
3. Which model and settings V2 uses to draft letters, and its token use per letter.
4. Whether any LLM call in the product today is not behind the fact lock.
5. Current demo setup on the owner's laptop: what works offline, what needs keys, peak memory and start-up time.
