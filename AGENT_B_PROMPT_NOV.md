# Bima Sahayak: Agent B (Track B, Research and Data), November build plan

**You are Track B.** Track A (product) runs in parallel from its own prompt. Part 1 is shared with Track A; Part 2 is your queue; Part 3 lists the questions you answer first. Start with B1.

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

## Part 2: Track B queue

One task at a time to the definition of done, except long GPU or crawl jobs, which run in the background with a `RUNNING:` line in `PROGRESS.md`. Every experiment follows the protocol in section 2.0.

### 2.0 Experiment protocol (applies to every task below)

1. **Three frozen splits** for anything evaluated: **dev** (all tuning of prompts, thresholds and hyperparameters), **test** (touched once, at the end), and where relevant a **hard** stress set. Generate or split them before any model sees them, and commit their SHA-256 hashes first. A set used for tuning is never again reported as a test.
2. **Deduplicate by text similarity** (near-duplicate detection such as MinHash over shingles), never by filename. Report how many near-duplicates were removed and from where.
3. **Sample size decided before running**, from the claim you want to make, with the calculation in the design note. Count independent units (claims, awards, source books, queries), not API calls.
4. **Repeats and seeds:** LLM arms 3 runs per item where consistency matters (report pass^3, the share of items right on all 3 runs); fine-tuned models 5 seeds; report item variance and seed variance separately.
5. **Statistics:** paired tests on the same items; Benjamini-Hochberg within each experiment's family; cluster bootstrap by source document (10,000 resamples); effect sizes with 95% intervals; never a p-value alone.
6. **Pre-registration:** the design note (what is run, n, the primary metric, what result would weaken the claim) is committed before the first call.
7. **Provenance:** script, git state, seed, time, package versions, input hashes, model IDs and settings stamped on every output; per-item rows saved as they are produced.

### B1. Answers for the record and the budget ledger (first)

Answer every question in Part 3 in `REPORT_FOR_REVIEW.md` under "Track B answers for the record", then update the ledger caps to Part 1, section 1.4.

### B2. A3 health: re-split and retrain (approved)

1. Merge the duplicated book; near-duplicate dedup across the whole health example pool; re-split by source book into train, dev and test; commit the split hashes before training.
2. Retrain all five encoders with **5 seeds**, a learning-rate sweep of 3 values and early stopping on dev; choose settings on dev only; evaluate on test once.
3. Re-run the four prompted arms on the new test set, 3 runs each.
4. Report macro-F1 and per-class F1 with clustered intervals, paired differences (fine-tuned vs prompted, ContractNLI vs not), seed variance, and the old-versus-new comparison. Save every evaluated model and its hash.
5. Report R2 (life ladder with the 8,249 recent awards) in full in the same report.

### B3. Fresh claim sets and the model ladder re-run (approved)

1. **Generator fixes first:** add ICU stays, exclusions and interacting rules; tag each claim with the engine stages it triggers.
2. **Sets:** dev 60 claims, test **300 claims stratified** into easy, medium and hard by stages triggered (hard: three or more interacting rules, such as proportionate deduction plus sub-limit plus co-pay plus sum-insured cap), and a hard stress set of 100. New seeds, hashes committed.
3. **Runs on test:** the 3 key models (claude-haiku-4-5, claude-sonnet-5-5, claude-opus-5-5) × 4 methods × **3 runs**; the other 4 models × 4 methods × 1 run. Record whether temperature was pinned and the reasoning effort actually used, per cell.
4. **M2** (newest 4 models, direct arm, default vs lowest effort) and **M3** (effort sweep, 3 levels) on the same test set.
5. **Report per stratum:** exact match, pass^3, catastrophic errors (more than 10% off), mean absolute rupee error, visible and hidden tokens; paired McNemar between models. State plainly whether the newest models still reach 100% on the hard stratum.
6. **Engine validation kit:** pick 40 test claims (stratified); generate `tools/handcalc/` with one printable sheet per claim (policy terms, bill, blank working area) **without** the engine's answer, plus a results form. Two people fill it in independently; you then report agreement with the engine and adjudicate each disagreement. Estimate the human time per claim in the kit's instructions.

### B4. Census-first market coverage (health and life)

**Goal:** a list of every health and life insurance product sold in India, and for each one, the documents we hold. Coverage becomes a measured percentage, not a guess.

1. **Denominator (the census):**
   - The list of registered insurers (life, general and standalone health) from IRDAI. IRDAI's robots.txt disallows crawling, so **ask the owner** to download IRDAI's insurer list and its product lists (health and life products with UINs, including withdrawn ones) by hand into `data/manual/irdai/`. Write the exact pages to visit in your request.
   - Each insurer's own products page, policy-wordings page and public-disclosures page (insurers must publish wordings and CIS on their sites).
   - Standard products every insurer must offer (for example Arogya Sanjeevani for health insurers, Saral Jeevan Bima for life insurers) as a completeness check: one per insurer expected.
   - Output `data/census/products.csv`: insurer, line, product name, UIN, product type (health: indemnity, top-up, critical illness, senior citizen, group; life: term, endowment, ULIP, money-back, pension), status (active or withdrawn), source and date.
2. **Collection:** for each census product, fetch from the insurer's own site (or its document CDN, or the Internet Archive where the live link is gone): policy wording, CIS, prospectus or brochure, premium table where published, claim form; for life also the sample benefit illustration and policy contract. Same posture as before: robots.txt first, rate limit, no aggregators, no forms.
3. **Coverage report** `reports/B4_coverage.md`: by insurer and line, products in the census, products with each document type, percentage covered, and the reason for every gap (robots-disallowed, firewall, not published, withdrawn and not archived). Target: every active retail health product and every active individual life product; report honestly where that isn't reachable.
4. **Parsing:** every new health wording into a `PolicySpec` (report parsed, executable, failed with reasons; re-measure field precision on a fresh sample); a new `LifeSpec` schema for life products (cover type, term, premium paying term, sum assured rules, charges, surrender values, guaranteed and non-guaranteed benefits) for the advisor and the ULIP check. Hand off to Track A with counts and a commit hash.
5. **Scorecard:** extend W1's published-returns columns to every insurer in the census; resolve the Care and Star sources.

### B5. Silver PolicySpecs (R6), premiums and advisor data

1. **R6, now that the demo has happened:** the design in `docs/BUILD_PLAN.md` (25 policies chosen before seeing A2 output; two blind annotators from different model families, one being a Claude session in the owner's Cowork app; quote anchoring; owner reviews disagreements plus 20 agreed fields in `tools/review.html`). Report per-field precision and recall for the parser against the silver set, separately per annotator family.
2. **Premium tables:** extract premium tables from prospectuses and brochures where insurers publish them, into `data/premiums/` with product, age band, sum insured, zone, members, source page and date. Report coverage (how many products have usable premiums). Never use quote engines or aggregators.
3. **Advisor data:** the claim types and frequencies for `personal_basket` by age band and household type, from public sources you cite (and CGHS / PMJAY prices by city tier). Hand off to Track A.

### B6. Term-risk model: bad and dicey terms

**Goal:** a trained, validated model that flags dicey wording at clause level, plus award evidence for which clause types are disputed.

1. **Clauses:** segment every parsed health wording into clauses with ids and pages.
2. **Label scheme** (write `docs/TERM_LABELS.md` with definitions and two examples each, before labelling): clear; ambiguous or dual-meaning (two reasonable readings); discretionary (insurer's opinion or discretion decides); undefined or circular term; conflicting with another clause; hidden limitation (a cap or exclusion outside the exclusions section).
3. **Pre-labels:** two model families label every clause independently (budget $15). Agreements become silver training labels; disagreements go to the human queue.
4. **Human gold set:** `tools/term_review.html` with 300 clauses stratified by pre-label and insurer, labelled independently by the owner and one more person (estimate the minutes per clause; expect about 2 to 3 hours each). Report Cohen's kappa. The 300 are split into dev and test; neither is used for training.
5. **Model:** fine-tune InLegalBERT and ModernBERT clause classifiers on the silver labels (5 seeds, dev for selection), evaluate on the human test set against three baselines: the four rule detectors, LLM zero-shot, and the LLM pre-labels. Report per-class precision and recall with intervals and set the display threshold so shown flags reach at least 0.80 precision.
6. **Dispute evidence:** from the award corpus, per denial ground and clause type: number of complaints, share decided for the policyholder (Wilson intervals), and example award ids. Map these to the label and term types Track A shows.
7. Hand off the model, its threshold and the evidence table to Track A (A3).

### B7. Claim-understander benchmark (for Track A's A4)

1. **Data:** 200 synthetic cases: rendered bills at three scan qualities (clean, scanned, poor), varied layouts, plus a synthetic insurer settlement letter for each with known injected wrongful deductions (wrong proportionate scope, consumables wrongly excluded, non-payables mis-applied, wrong co-pay base, arithmetic errors) and known correct ones.
2. **Readers compared:** RapidOCR with deskew followed by LLM structuring (two models); an LLM reading the image directly (two models). Metrics: line-item field accuracy, reconciliation pass rate, cost and latency.
3. **End to end** with the engine: wrongful-deduction detection precision and recall, and error in the "amount owed". Recommend the reader to Track A with the evidence. Every result labelled synthetic.

### B8. Human validation kits and the remaining research

Build each kit as a static page in `tools/` with instructions, an estimate of human time, and an importer that turns the filled results into a report.

1. **A3 label check:** 200 random test examples labelled independently by two people; kappa and label error rate.
2. **Detector precision re-check:** 50 hits per rule detector, labelled by two people (the earlier labels were by rule or by the agent).
3. **B1 relevance:** 50 queries from at least 30 different books; top 10 from BM25, BGE-M3 and the hybrid pooled; two people judge 0 to 2; report nDCG@10 and Recall@50 on human judgements.
4. **Counterfactual contamination:** rewrite 200 A3 test examples (names, insurers, dates, amounts changed; legal situation intact); compare each prompted model's score on original and rewritten text.
5. **Exchangeability replication** on a second open model family (about 1 GPU hour), pre-registered as before.
6. **B2 time split:** train on earlier award years, test on later; report accuracy, Brier score and equal-mass calibration error alongside the grouped folds.

### B9. Publish the award corpus (owner decision N3)

1. Package the parsed awards (JSONL and DuckDB), the provenance manifests and a rebuild script that re-downloads from the manifests and checks hashes.
2. Write a datasheet (motivation, composition with full counts by line, year and outcome, collection process, preprocessing, known errors and duplicates, uses, distribution, maintenance), and record the owner's decision, the professor's permission and a takedown contact in `docs/PERMISSIONS.md`.
3. Files over 50 MB go as release assets, never into git history. **Ask the owner** which public destination to use (a public Hugging Face dataset under their account, or a public GitHub release) before publishing; prepare everything meanwhile.

### B10. Paper materials (continuous)

Keep these complete and current; the paper is written from them, so nothing may be missing:

1. `docs/PAPER_FACTS.md`: every item from BUILD_PLAN section 9, plus everything new from B2 to B9.
2. `reports/HEADLINE_NUMBERS.md`: every number the paper may quote, with n, interval, file and command; superseded and withdrawn rows kept with reasons.
3. `results/figures/*.csv` for every figure; `docs/prompts/` with every prompt used; model cards for every trained model; the corpus datasheet; a reproducibility checklist (seeds, hardware, GPU hours, API tokens by model, versions).
4. `docs/LIMITATIONS.md`: every limitation and threat to validity in plain words.

## Part 3: Questions Track B answers first (B1)

Answer each with file paths and the command that reproduces it. Write "not recorded" where something wasn't recorded; don't reconstruct it.

1. **R2:** full results of the life ladder with the 8,249 recent awards.
2. **Synthetic generator:** how line items, prices, room tiers, policies and claims are sampled; the distribution of engine stages triggered across the 300 bills and the seed-11 claims.
3. **Award parser:** how books are split into awards; how outcomes and denial grounds are read; the outcome-known rate by line.
4. **B1:** the exact relevance rule, the retrieval unit (whole award or chunks), corpus size, how queries were built, and which books the 200 queries came from.
5. **Training settings** for every fine-tuned model: learning rate, epochs, batch size, max length, warm-up, GPU type, hours per run, total GPU hours to date.
6. **Status of:** A3 re-split, award deduplication, fresh held-out claims, personal-data redaction (now not required), the engine's `exclusions` field, ICU in synthetic claims.
7. **Model ladder:** which claims (seed, n), why 1,708 calls rather than 60 × 4 × 7 = 1,680, and tokens per model (visible and hidden).
8. **Spend:** by provider and model since 13 October, reconciled with the consoles.
9. **Metamorphic relations:** exactly which are implemented, by number, and each one's pass count.
10. **Corpus counts, definitive:** rows, distinct texts and distinct award ids for the main and recent corpora; by line, year and outcome; health awards with a known outcome.
11. **Policies:** which insurers and products make up the 133 parsed health specs (a table).
12. **Contamination:** which model gave the guided-completion gap of −0.0051 [−0.0084, −0.0018] at n = 200.
13. **W5:** the baseline group behind "2.8×" and "2.5×", and the counts behind each ratio.
14. **V1 detector precision:** who or what labelled the 50 hits per detector.
15. **B4 and R5:** exact call counts, seeds and claim ids used.
16. Anything you know that the paper needs and no question above covers.
