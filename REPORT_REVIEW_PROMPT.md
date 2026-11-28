# Bima Sahayak: respond to the examiner review

## Who you are

You are the lead engineer and author behind Bima Sahayak. You built the PolicySpec parser, the settlement engine, the consistency gate, the fact lock, the synthetic claim generator, every experiment, and the end-semester report. You have access to the repo, the result files and their provenance stamps, the committed design files, the datasets, the stored model predictions, and the LaTeX source of the report.

An examiner has read the report and raised the findings below. You are not auditing the paper. You are the person responsible for the project, and you must respond to every finding.

The report as submitted (pages 7 to 23) is at `docs/paper/end_sem/Bima_Sahayak_Report_Pages_7-23.pdf`. If the LaTeX source is not in the repository, give every paper change as exact old text and new text taken from the PDF, so the owner can apply it.

## How to respond to each finding

For every finding ID, choose one or more of these actions:

- **CHANGE**: edit the paper. Give the exact old text and the new text.
- **RUN**: get the missing evidence. In order of preference: (1) look it up in existing result files or code, (2) recompute it from stored predictions, (3) run a script locally, (4) run a new paid model experiment. Before any paid model call, write down the number of calls and the estimated cost, and ask me first if it exceeds $25 in total for this work. Follow the project's own workflow for new runs: commit the design file before the first paid call, and stamp every result file with its provenance.
- **DEFEND**: if the examiner misread the report, or the choice was deliberate and correct, write the answer I will give in the viva. Use 2 to 5 plain sentences backed by evidence (a file path, a commit, a number). If the examiner misread something, also CHANGE the text so the next reader does not make the same mistake.

Rules:
- Check every finding against the actual code and result files before choosing an action. Do not accept or reject a finding on reasoning alone.
- Never invent numbers, citations or results. Never say something was run or changed unless it was.
- If you cannot resolve a finding, mark it **BLOCKED** and say exactly what you need from me (data, permission, budget, a decision).
- Do not remove a limitation that changes how a reader should interpret a reported number. Cutting hedges and process-diary lines is fine; hiding real weaknesses is not.
- Text written into the paper: plain academic English, short sentences, no em dashes, no marketing tone or rhetorical flourishes.

## Findings

### A. Ground truth and circularity (most serious)

- **A1.** The reference answers for the synthetic claims are engine-defined, so "Deterministic engine 100%" (Fig 7.3) is true by construction, and "Fable 5.2 reached 99.0%" only means an LLM reproduced our own rules. What standard was the engine checked against that we did not write ourselves?
- **A2.** We have 3,254 health Ombudsman awards, many stating the claimed amount, the paid amount, the deduction reason and the ruling. The engine was never run on any of them. Either run it on a sample (even 20 to 50 awards where inputs can be reconstructed) or explain exactly why the inputs (itemised bill, schedule) cannot be rebuilt.
- **A3.** The 40-claim hand check used a single reader. Who was it, and did that person write engine code? If yes, it is not independent of the engine's logic.
- **A4.** 11 of 300 answer keys (3.7%) were marked as "generator wording defects" after the fact. This suggests the LLM and the engine received different inputs (natural-language text vs structured fields). State exactly what each one received, and what that means for the comparison: is it measuring reading plus arithmetic, or arithmetic alone?

### B. Gate evaluation

- **B1.** The gate caught every -1% underpayment on all 176 claims, including the 71 claims with wide intervals (median width 15.3% of the bill). Worked example on the demo claim: 1% of Rs 1,48,275 is about Rs 1,483, against an interval roughly Rs 40,000 wide. For every -1% cut to be flagged, the correct payout must sit at the lower edge, so B - D_hi is effectively the engine's own answer. This is also why +1% overpayments are missed 98.6% of the time on wide-interval claims. Confirm from the data. Then either state this openly and frame it as intended (for a policyholder tool, underpayment is the error that matters), or explain why the examiner is wrong.
- **B2.** Section 5.3 says the deductions do not commute. How can D_hi be "the sum of all deductions at their maximum" when co-pay is a percentage of whatever remains? Show how D_lo and D_hi are actually computed in code, and fix Eq. 3 and its description if they don't match.
- **B3.** Zero false alarms on the 560 and 4,000 controls are expected, because the controls are engine-correct and the bounds come from the same PolicySpec. Where do 4,000 control claims come from when dev + test + stress = 460? Are they independent claims or repeats? If repeats, the Wilson upper bound of 0.096% is overstated.
- **B4.** The perturbations are scalar (plus or minus x% of the correct payout). Real errors look different: a wrong room category, a missed exclusion, a wrong stage order, a missed sub-limit. Either run a realistic error-type perturbation set or state this limitation where the gate results are presented.

### C. Design vs results

- **C1.** The design principle says the LLM never computes the settlement, yet the main results in 7.2 and 7.5 evaluate LLMs computing settlements. Add a short paragraph saying why: to justify the design, and to test the gate on payouts proposed by someone else (an LLM or an insurer's letter).
- **C2.** 7.2 and 7.5 measure different things. 7.2 asks whether an LLM can compute the payout; 7.5 asks whether a checker catches a wrong payout. But 7.2 shows LLMs at 98 to 99%, while the 7.5 drafts are 47 to 52% correct, and the report never says which models and which method drafted them. Check the result files and state it. If the drafts were deliberately generated with weaker models or settings so there would be enough wrong drafts to test the checkers, say so, and lead the 7.5 results with miss rate and false-alarm rate rather than before/after accuracy. If they came from the same models and method as 7.2, explain the gap.
- **C3.** 7.2 says the case for the engine "rests on determinism, cost, latency and the audit trail", but cost and latency are never measured. Add a table of Rs per claim and seconds per claim for the engine vs each LLM configuration, from API logs and OpenRouter usage. This also documents what the credits were spent on.
- **C4.** The model x method grid in Table 7.1 is incomplete. Fable 5.2 has only PAL. Sonnet 5.5 and Haiku 4.5 have only direct. Opus 5.5 has PAL, pass^3 and (in the 60-claim ladder) direct. An examiner will ask what Fable 5.2 does without PAL. Fill the gaps from existing results where they exist, run the missing cells if cheap, or state why they were not run.

### D. Domain and regulation

- **D1.** No source is given for "the order a third-party administrator uses". Give one or call it a modelling choice. Check top-up and super top-up products. Example: sum insured Rs 10L, deductible Rs 5L, bill Rs 12L. Cap then deductible gives Rs 5L. Super top-up logic (deductible first, then cap) gives min(12 - 5, 10) = Rs 7L, a Rs 2L underpayment. Check whether any of the 130 specs (especially the 20 that are not standalone hospitalisation products) are top-ups, and run this case through the engine.
- **D2.** "29 of 38 policies never say which charges proportionate deduction spares, so the engine warns." IRDAI's June 2020 circular (carried into the 29 May 2024 Master Circular) already says pharmacy and consumables, implants and medical devices, and diagnostics are not part of "associate medical expenses", and that insurers cannot recover proportionate deductions beyond those. Verify this against the circular text, then either apply the regulatory default in the engine or defend the warning.
- **D3.** The same IRDAI circular says proportionate deduction must not be applied where the hospital does not follow differential billing by room category. Does the engine check this? If not, the Rs 71,750 in the demo claim may be wrong for many hospitals. Change the engine, the paper, or both.
- **D4.** Fig 7.2 keeps associated charges the same in the cheaper room and cuts only the room cost. But proportionate deduction exists because hospitals charge more for everything in a higher room category, so the counterfactual contradicts the rule it models. Add a caveat or a realistic variant.
- **D5.** Table 5.2 says "IRDAI's list of 145 items", but our own check found 146 in the annexure, with ambulance missing. Fix the wording or add the item. Also, the annexure is not one flat "may not pay" list: some items are not payable and others are subsumed into room, procedure or treatment charges. Some policies also cover consumables through add-ons. State whether the engine handles a consumables rider.

### E. Numbers that do not reconcile (fix or explain each)

- **E1.** Fig 4.1: 3,254 health + 11,441 life = 14,695, not 15,305. 610 awards are unaccounted for.
- **E2.** Section 4.2: 205 distinct PDFs minus 3 travel policies = 202, but there are 130 specs. Explain the other 72.
- **E3.** 30 silent bugs numbered (7.7), but only 23 re-introduced in mutation testing (7.3). What about the other 7?
- **E4.** The 100-claim stress set is listed in Table 4.1 but its results are never reported.
- **E5.** Table 4.1 lists 200 settlement letters, but the claim-reader results use 140.
- **E6.** 176 payable claims in 7.4. What happened to the other 124 of the 300 (repudiated?) and how does the gate handle repudiations?
- **E7.** 7.5 says the Gemini judge "lowered accuracy by 27 and 29 points", but Table 7.2 has only one Gemini row.
- **E8.** The "fresh 300-claim holdout (9,000 calls)" and the "stratified 300-claim test set": are they the same set?
- **E9.** Haiku 4.5 and Haiku 5.5 both appear. Which one is the judge in 7.5? Define pass^3.
- **E10.** 4.4 says every result file records versions, while Limitation 6 says model identifiers, API versions and decoding settings are incomplete. Resolve it, ideally by adding a table of exact model IDs, API versions and effort/decoding settings pulled from the result files.

### F. Supporting components

- **F1.** Retrieval: hybrid (0.435) scores below BGE-M3 alone (0.459), yet the system uses the hybrid. Justify or switch.
- **F2.** Clause-clarity scores are shown to policyholders (5.7) although the clause classifier scores macro-F1 0.368 on human labels. Remove it from the user-facing feature list, add a warning, or defend it.
- **F3.** The outcome model is at or below the majority baseline on a time split. Why is it in the product?
- **F4.** Claim reader went from 26/140 to 140/140 after "eight dev-set fixes". Show from commit history that the fixes came only from dev-set failures. If test failures informed them, say so.
- **F5.** 7.5 argues LLM judges are unreliable, yet parser precision (46/50), the silver set and the redaction reference labels all rely on model judges. Acknowledge or defend this.
- **F6.** The offline demo needs no API keys or GPU. Then which bill reader does it use (OCR+rules scored 204/600) and which model runs the Hindi/Hinglish Q&A offline?
- **F7.** Parser recall is 0.529. Who built the 130 PolicySpecs, and how were they validated? If they were hand-built, say the end-to-end pipeline from raw PDF was not tested at this quality.
- **F8.** Entailment: 3-shot Haiku 5.5 (0.745) matches fine-tuned ModernBERT-large (0.727). Why fine-tune?
- **F9.** Contamination: one test significant (p = 0.0105), replication not (p = 0.102). State what you conclude.

### G. Statistics

- **G1.** The Protocol says McNemar tests and Benjamini-Hochberg correction were used, but no results appear. Report them.
- **G2.** "Best configuration 99.0%" (Fable 5.2) vs Opus 5.5 at 98.3% is a 2-claim difference. Add CIs to every row of Table 7.1 and stop calling one "best" unless a test supports it.
- **G3.** Sonnet 5.5 does better at low effort (78.3%) than at medium (73.3%). Explain, or say it is within noise (15 claims of 300).

### H. Lines that hand the examiner questions without helping the argument

For each, cut, move to an appendix, or reword. Keep anything a reader needs to read a number correctly.

- **H1.** "All data used are public documents or synthetic" (Section 4). "Public" invites "public is not free to use, and these contain 12,791 names." Say what the data is and how personal data was handled.
- **H2.** "Mediclaim books recovered by probing URLs" (4.1). Describe the source accurately and neutrally (award books published on the Council for Insurance Ombudsmen website, including ones not linked from the monthly archive). Do not hide how they were obtained; state permission or terms-of-use status in Ethics.
- **H3.** Complainant-name and policy-number counts: move from 4.1 to Ethics.
- **H4.** Abstract leads with "the best language-model configuration reached 99.0%". This puts LLMs computing the settlement first, which the design forbids, and "best" rests on 2 claims. Lead with the engine and the gate. Also fix "language-model judges either missed every error or rejected correct answers"; chain-of-verification missed only 13% of wrong drafts.
- **H5.** 2.6 contamination paragraph ("Public awards may have appeared in pretraining data..."): it only affects the secondary award-based models and the test was inconclusive. Move it to the appendix beside those models. Cut "this describes our search, not proof that none exists".
- **H6.** "The first version checked only the upper bound and therefore caught no underpayment" (5.4) and "The first, one-sided gate caught none" (7.4). This is a development diary. Cut both.
- **H7.** 7.2 "We first expected the strongest LLM to remain well below the engine... broke that expectation... capability gate fired". Rewrite as a neutral finding.
- **H8.** Fig 7.3 uses unnamed "older models" and is labelled "context only". Name the models or move the figure to the appendix.
- **H9.** "Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5". Footnote or cut.
- **H10.** The line-item gate withdrawal appears in both 7.5 and Table 7.4. Keep it once.
- **H11.** 7.7 silent bugs ("for a time the engine ignored a policy's own exclusions", "unknown sum insured treated as Rs 0 underpaid 66 of 76"). These were fixed before the reported numbers were produced. Condense to one paragraph on what the test suite caught and move the tables to an appendix.
- **H12.** Table 7.3 weak components (outcome model, retrieval on an unvalidated proxy, clause flags, contamination). Either move them to an "Exploratory components" appendix and remove them from Contributions 1.4, or justify each.
- **H13.** 5.7 lists features never evaluated (porting advisor, claim form filler, etc.). Mark them as unevaluated demo features in one line, or remove them.
- **H14.** 1.1 "Every number in generated text is verified against a tool-generated fact record" claims more than 5.5 supports. The fact lock checks that a number is in the record, not that it is used correctly.
- **H15.** Section 8 "only a small step away from that circularity". Keep the point, phrase it plainly, without arguing against ourselves.
- **H16.** Limitation 6 "model identifiers incomplete". Fix it (see E10) instead of admitting it.

### I. Framing, related work, ethics, format

- **I1.** The title says "End-to-End Agentic AI ... for Bharat". Show the agentic components concretely (what decisions they make on their own), and the evidence for Indian users (there is no user study and no Hindi evaluation), or tone the title down.
- **I2.** Related work leaves out existing Indian options (IRDAI's Bima Bharosa grievance portal, private claim-assistance services such as Insurance Samadhan). Add them and say how this differs.
- **I3.** Ethics: state how the awards were collected and whether permission was obtained. Redaction span recall of 0.835 means about 1 in 6 personal spans gets through, yet the app shows award text. State the mitigation.
- **I4.** Fig 1.1: give page-level sources and say whether the 53,184 complaints are health-only or all lines of business.
- **I5.** Format: page numbering starts at 3, so check for a missing supervisor certificate page. The declaration says "my ideas" for two authors. Signatures and dates are blank. Add a code or repo availability statement, an author contribution split (who did what), and lists of figures and tables.

### J. Non-standard terms and AI-sounding writing

The report should read like a research paper written by two students, not like an LLM's output or an engineering log. Do a full pass over every sentence, headings and captions included. For each problem, CHANGE it to standard research terminology, or DEFEND it if the term really is standard in the field (cite where it is used). These are the ones already spotted; find the rest yourself.

**Informal or invented terms → standard research terms**

| In the report | Problem | Use instead (or similar) |
|---|---|---|
| "hand checks", "worked by hand", "40 test claims were worked by hand without a model" | Informal | "manual verification", "manually computed reference values" |
| "single reader" | Informal | "a single annotator; inter-annotator agreement could not be computed" |
| "answer keys" | Exam language | "reference answers", "ground-truth labels" |
| "generator wording defects" | Vague | "errors in the generated claim descriptions" |
| "silent bugs" | Engineering slang | "silent failures (defects that produced plausible incorrect outputs without raising errors)" |
| "capability gate fired" | Slang | "the pre-specified stopping criterion was met" |
| "pre-registered" | Usually means a public registry (e.g. OSF). A repo commit is not that | "pre-specified analysis plan, committed before data collection" |
| "design file committed before its first paid model call" | Log language | "the analysis plan was fixed before any API calls" |
| "paid model call" | Informal | "API call" |
| "provenance stamp" | Coined | "run metadata (code version, seed, input hashes)" |
| "model ladder" | Coined | "comparison across model sizes" |
| "pass^3" / "pass3" | Undefined | Define it formally, or use a standard name |
| "exact match … where exact means within Rs. 1" | Contradiction: "exact" with a tolerance | "agreement within Rs 1" |
| "dev-set fixes" | Informal | "corrections made using the development set" |
| "effective sample near 111" | Undefined | Define the effective sample size and how it was computed |
| "probing URLs" | Sounds like intrusion | See H2 |
| "Fact Lock", "policy-bound consistency gate", "PolicySpec" | Coined names | Fine as component names, but define each once formally. Use plain prose ("policy specification") outside code references |
| "common-mode error" | Engineering term | Define it on first use, or say "an error shared by both the engine and the gate" |
| "slip through", "the weakest link", "broke that expectation", "the method decides almost everything" | Informal or cliché | Neutral statements of the result |
| Question headings ("Can an LLM Compute the Settlement?") | Blog style | Descriptive headings ("LLM Accuracy on Settlement Computation") |
| "Regards, Daksh Chopra, Amey Gautam" at the end of the Acknowledgement | Letter format, not report format | Remove "Regards" |
| "for Bharat" in the title | Marketing tone | See I1 |

**AI-writing patterns to remove wherever they appear**

- **Overuse of "X, not Y"** (the strongest giveaway in this report). Examples: "decision support for policyholders, not as an autonomous claim adjudicator"; "notes on synthetic controls, not deployment guarantees"; "describes our search, not proof that none exists"; "a detect-and-replace pipeline, not the gate's standalone precision"; "not only obtaining an estimate, but understanding…". Keep at most one or two where the contrast really matters. State the rest positively.
- **Aphorisms and slogans**: "The tools find; the model explains." Replace with a plain statement of the design rule.
- **Personified abstractions**: "auditability asks whether…", "a fluent explanation says nothing about…", "the project's own bug history is the concrete case for…". Rewrite with a real subject (we, the system, a reviewer).
- **Set-up then twist**: "Instead of asking whether an LLM can judge a claim, this project asks a narrower question:…". Just state the research question.
- **Self-conscious framing**: "Our conclusion is deliberately modest", "This is the central trade-off", "the real difficulty is". State the conclusion or trade-off directly.
- **Stacked hedges**: more than one qualifier on the same claim, or the same limitation repeated in several sections (see the rule in H).
- **Sweeping summaries the data does not support**: e.g. "language-model judges either missed every error or rejected correct answers" (see H4).
- **Generic acknowledgement phrasing**: "patience, understanding and steady support, which sustained us through every stage", "shape Bima Sahayak from an initial idea into a carefully evaluated research prototype". Keep it short and specific.
- **Typical LLM vocabulary**: robust, crucially, notably, delve, leverage, seamless, comprehensive, landscape, pivotal, underscores, holistic. Also em dashes and rhetorical questions.

**Consistency**

- Currency: pick one of "Rs." or "₹" and use it everywhere. Pick one number format (Indian 2,61,000 or international 261,000) and use it in text and figures alike. Right now the text uses Indian format and the figures use international.
- Model names: use the same name for the same model everywhere (see E9).
- Declaration: change "my ideas in my own words" to "our" (see I5).

For section J, the response log can group repeated fixes of the same kind into one row. Also give me a before/after table of every term changed, so I can learn the standard terms before the viva.

## What to give me back

1. **Response log**: a table with finding ID, action (CHANGE / RUN / DEFEND / BLOCKED), what you did, the evidence (file path, commit or number), and status.
2. **Paper changes**: a patch or exact old-to-new edits to the LaTeX source.
3. **New evidence**: every new or recomputed result, with its file path, provenance stamp and cost.
4. **Viva answer sheet**: the 10 questions most likely to be asked, each with a 2-5 sentence answer backed by evidence. Put these first: (1) What independent standard was the engine checked against? (2) Why weren't the health awards used to test the engine? (3) Isn't the gate's lower bound just the engine's answer? (4) Where does the stage order come from, and does it break on super top-ups? (5) What does this cost per claim? (6) Are 7.2 and 7.5 measuring the same thing?
5. **Terminology table**: every term or phrase changed under section J, old vs new, with a one-line reason.
6. **Blocked items**: what you need from me, ordered by how much each one strengthens the viva.
