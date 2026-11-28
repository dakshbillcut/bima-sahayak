# RJ: section J (terminology, writing patterns, consistency), question headings, wording-only H lines

*Superseded in part, 28 Nov 2026, by `OWNER_NOTE_HANDCHECKS.md`:* report pages 1 to 6 and the LaTeX source are not needed; the front-matter items below that ask for them are closed (the old → new wording stays as written).

Agent RJ, branch `lead/rj` (base `e6e86f6`). No code changed, no API calls, cost $0.

How the OLD text was taken: from the submitted PDF (`docs/paper/end_sem/Bima_Sahayak_Report_Pages_7-23.pdf`), extracted with PyMuPDF and checked against page renders. Line-break hyphens are removed ("com-putation" is written "computation"). In the PDF, "Rs." is followed by a thin space (LaTeX `Rs.\,`); OLD writes it as "Rs. ". Figure labels are inside the figure files, and the figure sources are not in the repository. Those edits are listed as label changes that the owner applies wherever the figures were made.

Ownership: where a sentence also belongs to another finding (H4, H6 to H10, A3/X3, C2/X14, G2/O1a, B3, D1, E3, E7/X9, F4, H8, H11), the edit is tagged **overlap** and changes only the wording. If that finding's owner rewrites the sentence, apply the term replacements from `## Terminology` to their NEW text. Where my NEW text keeps or restates a number, the number is the one from the cited record row. No number has been changed.

House style applied to every NEW line: Rs without a full stop, international digit grouping, no em dashes, no rhetorical questions, the model names as written in the result files, and the standard terms from the brief.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| J-term (informal or invented terms) | CHANGE + DEFEND | Each term in the examiner's J table was replaced where it appears: hand checks / worked by hand, single reader, answer keys, generator wording defects, silent bugs, capability gate fired, pre-registered, design file, paid model call, provenance stamp, ladder, pass^3, exact within Rs 1, dev-set fixes, effective sample, probing URLs, common-mode error. Further terms found in the full pass were also replaced: demo claim, holdout, planted-mutant, "a test crashes", visible penalty, FA, detect-and-replace / flag-and-replace, bounds-based / verification / policy-bound gate, model-judged, headline figures, "what it actually was", fixed JSON output, oracle, rule inventory, vague cases. Standard terms kept and defended: metamorphic relation, mutation testing, held-out set, silver-standard, LLM-as-a-judge, pass^k, exchangeability test, design effect, Wilson interval. | `## Paper edits` E05 to E89; `## Terminology` (86 rows) | done |
| J-def (coined component names) | CHANGE | "Policy specification" (PolicySpec in code), "consistency gate" and "fact lock" are each defined once (E25, E28, E30). Plain prose is used everywhere else: 5 prose uses of PolicySpec replaced, 4 different gate names unified as "consistency gate". | E10, E19, E22, E24, E25, E28, E29, E30, E56 | done |
| J-pat: "X, not Y" | CHANGE + DEFEND | 17 contrast constructions were counted. 12 are rewritten as positive statements, 3 are limitation sentences in "A; does not B" form that a reader needs, and 2 are kept as the contrasts that matter: decision support in 2.1, and Eq. 3 being a consistency test and not a proof (DEFEND). | E01, E05, E12, E13, E17, E27, E33, E57, E61, E70, E73, E76 | done |
| J-pat: aphorism, personified abstractions | CHANGE | "The tools find; the model explains" becomes a plain design rule. "A fluent explanation says nothing", "auditability asks", "the project's own bug history is the concrete case", "the method decides almost everything" and "slip through" now have real subjects. | E06, E08, E46, E58, E73 | done |
| J-pat: set-up then twist; self-conscious framing | CHANGE | The research question is stated directly. "The real difficulty is", "This is the central trade-off", "Our conclusion is deliberately modest" and "where the work is weak" are cut or replaced. | E05, E07, E59, E81, E82 | done |
| J-pat: stacked or repeated hedges, process diary | CHANGE | "Synthetic reference, not insurers" was stated 7 times. It is kept in the Abstract, Section 3 (definition), Limitation 1 and the Conclusion. In 5.3, 6 and 8 it becomes a pointer to Section 3. "Only 0.529" loses "only" (twice). Diary lines are cut: "do not yet", "nothing crashed", "fresh". No limitation that changes how a number is read was removed. The upper-bound note in 7.5, the wide-interval misses in 7.4, the post hoc note in 7.2 and the synthetic-controls note in 7.4 are all kept. | E27, E33, E54, E57, E71, E75, E76, E77 | done |
| J-pat: sweeping summaries | CHANGE (overlap H4) | "LLM judges either missed every error or rejected correct answers" and "LLM judges failed as checkers" are replaced with the per-judge rates: Haiku 4.5 judge missed 100% and 98%; Gemini 2.5 Flash-Lite judge false alarms 60% and 58%, accuracy -27 and -29 points. "A Haiku judge flagged nothing" is corrected to 0 / 100 own-family and 1 / 100 other. | `reports/05_scaled.md` lines 138 to 142; HEADLINE B4-3, B4-4 | done |
| J-pat: LLM vocabulary, em dashes, rhetorical questions | DEFEND + CHANGE | The full pass found none of robust, crucially, notably, delve, leverage, seamless, comprehensive, landscape, pivotal, underscores or holistic. There are no em dashes; the en dashes in "Benjamini–Hochberg" and page ranges are correct. The one en dash range in Table 7.4 is changed to "98% to 100%" to match the text. The only question in the prose (the research question, 1) is restated as a sentence (E07). The heading question is J-head. "P within interval?" is a decision node in a flowchart (Fig 5.3), which is standard notation, so it is kept. | full-text search of the PyMuPDF extract | done |
| J-cur (currency) | CHANGE | 14 occurrences: 10 in the text change "Rs." to "Rs", and 4 figure labels do the same (Fig 7.1 axis, Fig 7.2 axis and two category labels). | E33, E37 to E40, E42, E43, E51, E71 | done |
| J-num (number format) | CHANGE | 4 numbers use Indian grouping or units: Rs 2,61,000 → Rs 261,000; Rs 1,48,275 → Rs 148,275; Rs 2,12,850 → Rs 212,850; 3.26 crore → 32.6 million (Fig 1.1). The full list is below. The text and figures now use the same grouping, and the figures already used international grouping. Fig 4.1 axis ticks without separators (2000 to 12000) gain commas. In 7.2, "0.98 to 0.997" and "+0.277 [0.22, 0.33]" become percentages and points, to match Table 7.1. "2% to 3%" becomes "2.0% to 2.7%", the values Fig 7.3 shows. | E04, E21, E37, E38, E40, E46, E48 | done |
| J-model (model names) | CHANGE (overlap H8, C2/X14, E9) | Anthropic / Google / "Claude Haiku" / "Haiku judge" / "Gemini judge" / "Flash-Lite" / "one provider's model" now give the model's own name. All 7.5 drafts and judges are Haiku 4.5 or Gemini 2.5 Flash-Lite (PAPER_FACTS §7: B4 scaled = haiku-4.5, flash-lite). Fig 7.3 is the A1 scaled run on the same two models (24 Sep). Bill reading's "Flash-Lite" is Gemini 2.5 Flash-Lite (`reports/B7_readers.md`). The three appeal-letter models are named Haiku 5.5, Sonnet 5.5 and Opus 5.5 (N-A5-1). Count: 18 figure and table labels, 2 Table 7.3 cells and 5 text sentences. | `docs/PAPER_FACTS.md` §7; HEADLINE A1-1, B4-1, N-A5-1 | done |
| J-head (question and other headings) | CHANGE | 7.2 "Can an LLM Compute the Settlement?" becomes "LLM Agreement on Settlement Computation". Four more headings are made descriptive or brought into line with the standard terms: 2.6, 4.4, 7.4, 7.7. | E14, E23, E44, E56, E68 | done |
| J-decl ("my" → "our") | CHANGE + BLOCKED | The Declaration is on a front-matter page that is not in the supplied PDF (pages 7 to 23) and not in the repository. The edit is given on the phrase the examiner quotes. | E84 | owner applies |
| J-ack ("Regards"; generic phrasing) | CHANGE + BLOCKED | Remove "Regards,". Replace the two generic phrases the examiner quotes. Same limit as the Declaration: the page was not supplied. | E85, E86 | owner applies |
| J-cite (standard names need a source) | CHANGE | pass^3 is now defined in Section 6, citing τ-bench's pass^k. Self-consistency and chain-of-verification were used without citation, so references are proposed. The owner should check the three new references before adding them. | E33, E62, E64, E87, E88 | owner checks references |
| H5 | CHANGE | Cut "this describes our search, not proof that none exists". The contamination sentences move to the appendix beside the award-based models, and 2.6 is renamed. | E14 to E17 | done |
| H13 | (wording only) | "A porting advisor that only advises" is reworded. The decision to mark features as unevaluated stays with the H13/F owner. | E32 | partial (mine: wording) |
| H14 | CHANGE | "Verified against" becomes "checked for presence in", which is what the fact lock does (Section 5.5). | E09 | done |
| H15 | CHANGE | "Only a small step away from that circularity" is replaced by a plain statement of what manual verification checks and what it does not. | E76 | done |
| H2 (wording of "probing URLs") | CHANGE (overlap H2/I3 owner) | The source is described neutrally, using the owner's wording from the prompt. Permission and terms of use stay with the Ethics owner. | E20 | done (wording) |
| H11 (wording only) | CHANGE (overlap H11/E3 owner) | "Silent bugs" becomes "silent failures" with the brief's definition, "Rs. 0" becomes "Rs 0", and "nothing crashed" is cut. Moving the tables to an appendix stays with the H11 owner. | E68 to E71 | done (wording) |

## Paper edits

Edits are in page order. Edit IDs (E01 to E89) are used in the log and the terminology table. "Overlap" means another finding's owner may rewrite the sentence; see the note at the top.

### Report page 7: Abstract and Introduction

**E01 · J-pat (X, not Y) · report page 7, Abstract** (overlap H4)
OLD: Bima Sahayak is therefore positioned as decision support for policyholders, not as an autonomous claim adjudicator.
NEW: Bima Sahayak is intended as decision support for policyholders; the claim decision remains with the insurer.

**E02 · J-term · report page 7, Abstract** (overlap H4, G2)
OLD: On 300 synthetic claims, the best language-model configuration reached 99.0% exact-match agreement with the engine-defined reference.
NEW: On 300 synthetic claims, Fable 5.2 with PAL reached 99.0% agreement within Rs 1 with the engine-computed reference answers.

**E03 · J-pat (sweeping summary) · report page 7, Abstract** (overlap H4)
OLD: whereas language-model judges either missed every error or rejected correct answers.
NEW: whereas the two LLM judges either passed almost every wrong draft (Haiku 4.5) or flagged 58% to 60% of correct drafts (Gemini 2.5 Flash-Lite).

**E04 · J-num · report page 7, Figure 1.1 (first box)**
OLD: 3.26 crore
NEW: 32.6 million

**E05 · J-pat (X, not Y; "the real difficulty") · report page 7, Section 1**
OLD: For the policyholder, the real difficulty is therefore not only obtaining an estimate, but understanding which policy clause supports each deduction and whether the stated terms were followed.
NEW: A policyholder therefore needs, for each deduction, the policy clause that supports it and a check that the stated terms were followed.

**E06 · J-pat (personified abstraction) · report page 7, Section 1**
OLD: Large language models (LLMs) can read complicated text and write accessible explanations, but a fluent explanation says nothing about whether the arithmetic is right.
NEW: Large language models (LLMs) can read complicated text and write accessible explanations, but the fluency of an explanation does not show that its arithmetic is correct.

**E07 · J-pat (set-up then twist; question) · report page 7, Section 1**
OLD: Instead of asking whether an LLM can judge a claim, this project asks a narrower question: can deterministic, policy-grounded computation and a separate consistency check make the numbers in an LLM-assisted policyholder workflow more trustworthy and easier to inspect?
NEW: This project studies whether deterministic, policy-grounded computation and a separate consistency check can make the numbers in an LLM-assisted policyholder workflow more reliable and easier to inspect.

### Report page 8: Sections 1.1 to 2.1

**E08 · J-pat (aphorism) · report page 8, Section 1.1**
OLD: The tools find; the model explains.
NEW: Deterministic tools retrieve policy facts and compute every amount; the language model only explains their output.

**E09 · H14 · report page 8, Section 1.1**
OLD: Every number in generated text is verified against a tool-generated fact record.
NEW: Every number in generated text is checked for presence in a fact record produced by the tools (Section 5.5).

**E10 · J-def (one gate name) · report page 8, Section 1.2, objective 2**
OLD: To compute the payable amount with a deterministic engine and to verify proposed payouts with a bounds-based gate.
NEW: To compute the payable amount with a deterministic engine and to check proposed payouts with an interval-based consistency gate.

**E11 · J-term · report page 8, Section 1.4, contribution 1**
OLD: A traceable architecture that separates policy interpretation, deterministic settlement computation and model-output verification.
NEW: An architecture that separates policy interpretation, deterministic settlement computation and verification of model outputs, and links every amount to its source clause.

**E12 · J-pat (X rather than Y) · report page 8, Section 2.1**
OLD: so retrieval must be validated per model rather than assumed to help.
NEW: so the effect of retrieval must be measured for each model.

### Report page 9: Sections 2.2 to 3

**E13 · J-pat (X, not Y) · report page 9, Section 2.2**
OLD: These findings motivate a design in which the LLM is not the final calculator.
NEW: These findings motivate a design in which deterministic code computes the final amount.

**E14 · H5 + J-head · report page 9, heading 2.6**
OLD: 2.6 Evaluation Contamination and Regulation
NEW: 2.6 Regulatory Sources and Research Gap

**E15 · H5 · report page 9, Section 2.6 (move)**
OLD: Public awards may have appeared in pretraining data, and a date split cannot guarantee isolation when every record predates the models. We therefore run exploratory tests motivated by work on black-box contamination [21].
NEW (delete here; insert in the appendix beside the award-based models, before the contamination row's details): Public awards may have appeared in the pretraining data of the language models, and a date split cannot isolate test data when every record predates the models. We therefore ran exploratory contamination tests based on the black-box method of Oren et al. [21].

**E16 · J-term + citation order · report page 9, Section 2.6**
OLD: The encoded rule inventory draws on the IRDAI Master Circular on Health Insurance Business [23] and the Insurance Ombudsman Rules, 2017 [22].
NEW: The encoded rules draw on the Insurance Ombudsman Rules, 2017 [22] and the IRDAI Master Circular on Health Insurance Business [23].

**E17 · H5 + J-pat · report page 9, Section 2.6**
OLD: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements; this describes our search, not proof that none exists.
NEW: We also did not find a public Indian benchmark pairing policy wording, itemised bills and independently judged settlements.

### Report page 10: Sections 3 and 4

**E18 · J-term ("oracle") · report page 10, Section 3, first bullet**
OLD: Implementation agreement: agreement with the reference implementation or synthetic oracle.
NEW: Implementation agreement: agreement with the reference implementation (for synthetic claims, the engine-computed reference answers).

**E19 · J-def + J-term · report page 10, Table 4.1** (three cells)
OLD: Executable PolicySpecs
NEW: Executable policy specifications
OLD: 60 dev, 300 test, 100 stress
NEW: 60 development, 300 test, 100 stress
OLD: Engine and LLM evaluation with known answers
NEW: Engine and LLM evaluation against reference answers

**E20 · J-term ("probing URLs") · report page 10, Section 4.1** (overlap H2/I3)
OLD: so most health awards come from Mediclaim books recovered by probing URLs.
NEW: so most health awards come from Mediclaim award books published on the Council for Insurance Ombudsmen website, including books not linked from the monthly archive.

### Report page 11: Sections 4.2 to 5

**E21 · J-num · report page 11, Figure 4.1 x-axis ticks**
OLD: 0 2000 4000 6000 8000 10000 12000
NEW: 0 2,000 4,000 6,000 8,000 10,000 12,000

**E22 · J-def · report page 11, Section 4.2**
OLD: so a complete PolicySpec needs the schedule as a second record;
NEW: so a complete policy specification needs the schedule as a second record;

**E23 · J-head · report page 11, heading 4.4** (the body is with the E10/H16 owner)
OLD: 4.4 Provenance of Results
NEW: 4.4 Run Metadata and Reproducibility

**E24 · J-def · report page 11, Section 5**
OLD: is checked by the policy-bound gate.
NEW: is checked by the consistency gate (Section 5.4).

### Report pages 12 to 14: Sections 5.1 to 5.7

**E25 · J-def (define once) · report page 12, Section 5.1**
OLD: A PolicySpec is a typed record of the fields that can affect settlement.
NEW: A policy specification (the PolicySpec class in the code) is a typed record of the fields that can affect settlement.

**E26 · J-pat (repeated statement) · report page 13, Figure 5.2 caption** (overlap B2/D1)
OLD: The eight engine stages in fixed order. Order matters because the deductions do not commute.
NEW: The eight engine stages in fixed order.

**E27 · J-pat (repeated hedge; X, not Y) · report page 13, Section 5.3**
OLD: All findings are outputs of the applied rule set, not a general statement of insurance practice.
NEW: All results in this report describe the applied rule set (Section 3).

**E28 · J-def + J-term ("common-mode error") · report page 14, Section 5.4**
OLD: Because a common-mode error in the PolicySpec can affect both engine and gate, we call it a policy-bound consistency gate and make no claim of unconditional independence or soundness.
NEW: An error in the policy specification affects the engine and the gate in the same way (a common-mode error). We therefore call the check a policy-bound consistency gate, and we do not claim that it is independent of the engine or sound in general.

**E29 · J-def · report page 14, Figure 5.3** (caption and one box)
OLD: Operation of the two-sided verification gate.
NEW: Operation of the two-sided consistency gate.
OLD (box): PolicySpec + bill
NEW (box): Policy specification + bill

**E30 · J-def (fact lock defined once) · report page 14, Section 5.5**
OLD: Before a letter or reply is written, the framework assembles a fact record of permitted amounts, dates, clause references and case identifiers.
NEW: The fact lock restricts the numbers and identifiers in generated text to a fixed fact record. Before a letter or reply is written, the framework assembles this record of permitted amounts, dates, clause references and case identifiers.

**E31 · J-term · report page 14, Section 5.5**
OLD: it cannot show that a supported number is used soundly or that the fact record itself is right.
NEW: it cannot show that a supported number is used correctly or that the fact record itself is correct.

**E32 · J-term · report page 14, Section 5.7** (overlap H13/F2/F6)
OLD: and a porting advisor that only advises.
NEW: and an advisory tool for porting a policy to another insurer.

### Report page 15: Sections 6 and 7.1

**E33 · J-term + J-cur + J-pat + pass^3 definition · report page 15, Section 6**
OLD: The primary metric is exact-match agreement with the engine-defined reference payout, where exact means within Rs. 1. This tests whether a system reproduces the applied calculation, not whether it agrees with an independent adjudicator.
NEW: The primary metric is agreement within Rs 1 with the engine-computed reference payout. It measures implementation agreement as defined in Section 3. For repeated runs we also report pass^3, the fraction of claims answered correctly in all three independent runs (the pass^k measure of Yao et al. [24]).

**E34 · J-term (design file, paid model call, provenance stamp) · report page 15, Section 6**
OLD: Each experiment's design file was committed before its first paid model call or training run, every result file carries a provenance stamp, and findings that later proved wrong were kept and marked withdrawn (Figure 6.1).
NEW: For each experiment, a pre-specified analysis plan was committed to the repository before data collection (any API call or training run). Every result file stores its run metadata (code version, seed and input hashes), and findings that later proved wrong were kept and marked as withdrawn (Figure 6.1).

**E35 · J-term · report page 15, Figure 6.1 box and edge labels**
OLD: Design file committed → NEW: Analysis plan committed
OLD: Paid model call or training run → NEW: API calls or training run
OLD: Result file + provenance stamp → NEW: Result file + run metadata
OLD: Marked withdrawn, kept → NEW: Kept, marked withdrawn
OLD (edges): holds / wrong → NEW (edges): confirmed / error found

**E36 · J-term ("silent bug", "a test crashes") · report page 15, Section 6.1**
OLD: As a check that the tests can fail, a harness re-introduces each known silent bug into the code and confirms that a test crashes.
NEW: To confirm that the tests can detect faults, a script re-introduces each fixed silent failure into the code and confirms that the tests written for it fail.
(Source: `scripts/verify_silent_bugs.py`: "A bug is VERIFIED only when its tests fail with it reintroduced.")

**E37 · J-cur + J-num + J-term ("demo claim") · report page 15, Section 7.1**
OLD: Figure 7.1 traces the demo claim (billed Rs. 2,61,000) through the engine.
NEW: Figure 7.1 traces a worked example claim (billed Rs 261,000) through the engine.

**E38 · J-cur + J-num · report page 15, Section 7.1**
OLD: remove Rs. 4,500, 20,000, 71,750 and 16,475, leaving Rs. 1,48,275.
NEW: remove Rs 4,500, 20,000, 71,750 and 16,475, leaving Rs 148,275.

**E39 · J-cur + J-term ("visible penalty") · report page 15, Section 7.1** (overlap D3/D4)
OLD: A room Rs. 5,000 a day above its cap for four days costs Rs. 20,000 directly but triggers Rs. 71,750 of proportionate deduction, 3.6 times the visible penalty.
NEW: A room Rs 5,000 a day above its cap for four days costs Rs 20,000 in room-rent excess and triggers Rs 71,750 of proportionate deduction, 3.6 times the room-rent excess.

**E40 · J-cur + J-num · report page 15, Section 7.1**
OLD: In the eligible room the same policy pays Rs. 2,12,850 (Figure 7.2).
NEW: In the eligible room the same policy pays Rs 212,850 (Figure 7.2).

### Report page 16: Figures 7.1, 7.2, Section 7.2

**E41 · J-term · report page 16, Figure 7.1 caption**
OLD: Deductions applied by the engine on the demo claim.
NEW: Deductions applied by the engine on the worked example claim.

**E42 · J-cur · report page 16, Figure 7.1 y-axis label**
OLD: Amount (Rs.)
NEW: Amount (Rs)

**E43 · J-cur · report page 16, Figure 7.2 labels** (three)
OLD: Amount (Rs.) → NEW: Amount (Rs)
OLD: (Rs. 5,000/day) → NEW: (Rs 5,000/day)
OLD: Room Rs. 5,000/day above cap → NEW: Room Rs 5,000/day above cap

**E44 · J-head (question heading) · report page 16, heading 7.2**
OLD: 7.2 Can an LLM Compute the Settlement?
NEW: 7.2 LLM Agreement on Settlement Computation

**E45 · J-term ("fixed JSON output") · report page 16, Section 7.2**
OLD: Direct answers, chain-of-thought, fixed JSON output and PAL (the model writes Python that is then executed) were compared.
NEW: Four prompting methods were compared: direct answers, chain-of-thought, structured JSON output and PAL (the model writes Python code that is then executed).

**E46 · J-pat + J-model + J-num · report page 16, Section 7.2** (overlap H8)
OLD: The earliest comparison used 150 claims and older models, and showed that the method decides almost everything (Figure 7.3): PAL reached 82.3% with one provider's model, chain-of-thought 59.0% to 62.0%, and direct answers 2% to 3%.
NEW: An earlier comparison on 150 claims with Haiku 4.5 and Gemini 2.5 Flash-Lite found large differences between methods (Figure 7.3): PAL reached 82.3% with Haiku 4.5, chain-of-thought 59.0% to 62.0%, and direct answers 2.0% to 2.7%.
(Source: HEADLINE A1-1 "PAL @ Anthropic 82.3%"; PAPER_FACTS §7 A1 scaled main = haiku-4.5, flash-lite.)

### Report page 17: Figure 7.3, Section 7.2, Table 7.1

**E47 · J-model + J-term · report page 17, Figure 7.3** (overlap H8)
Category labels:
OLD: PAL, Anthropic → NEW: PAL, Haiku 4.5
OLD: Chain-of-thought, Google → NEW: Chain-of-thought, Gemini 2.5 Flash-Lite
OLD: Chain-of-thought, Anthropic → NEW: Chain-of-thought, Haiku 4.5
OLD: PAL, Google → NEW: PAL, Gemini 2.5 Flash-Lite
OLD: Structured JSON, Google → NEW: Structured JSON, Gemini 2.5 Flash-Lite
OLD: Direct answer, Google → NEW: Direct answer, Gemini 2.5 Flash-Lite
OLD: Direct answer, Anthropic → NEW: Direct answer, Haiku 4.5
OLD: Structured JSON, Anthropic → NEW: Structured JSON, Haiku 4.5
Axis:
OLD: Exact-match accuracy on 150 synthetic claims (%)
NEW: Agreement within Rs 1 on 150 synthetic claims (%)
Caption:
OLD: Exact-match accuracy of prompting methods on 150 synthetic claims (older models). PAL bars are dark.
NEW: Agreement within Rs 1 by prompting method on 150 synthetic claims (Haiku 4.5 and Gemini 2.5 Flash-Lite, September 2026). PAL bars are dark.

**E48 · J-term + J-num · report page 17, Section 7.2, first paragraph** (overlap H7: if H7 rewrites the paragraph, apply these five replacements to its NEW text)
OLD: A 60-claim ladder across seven Claude models
NEW: A 60-claim comparison across seven Claude models of different sizes and generations
OLD: and our pre-registered capability gate fired.
NEW: and the pre-specified stopping criterion was met.
OLD: A fresh 300-claim holdout (9,000 calls) agreed:
NEW: A separate held-out set of 300 claims (9,000 API calls) gave the same result:
OLD: reached 0.98 to 0.997 on every method,
NEW: reached 98.0% to 99.7% with every method,
OLD: replicated at +0.277 [0.22, 0.33].
NEW: was replicated at +27.7 points [22, 33].

**E49 · J-term ("best") · report page 17, Section 7.2** (overlap G2/O1a)
OLD: The best configuration reached 99.0% exact match.
NEW: Fable 5.2 with PAL reached 99.0% agreement within Rs 1.

**E50 · J-term (answer keys, generator wording defects) · report page 17, Section 7.2** (overlap A4)
OLD: A post-hoc audit marked 11 of the 300 answer keys as generator wording defects; without them Fable 5.2 and Opus 5.5 both score 100.0%, but because the audit came after the check the unadjusted score stays primary.
NEW: A post hoc audit found errors in the generated claim descriptions behind 11 of the 300 reference answers. Without these 11 claims, Fable 5.2 and Opus 5.5 both reach 100.0%. Because the audit was done after scoring, the unadjusted score remains the primary result.

**E51 · J-term (worked by hand, single reader) + J-cur · report page 17, Section 7.2** (overlap A3/X3; numbers from N-C3-1d and N-C3-1c)
OLD: In addition, 40 test claims were worked by hand without a model and the engine matched all 40 within Rs. 1 [91.2, 100.0], though with a single reader.
NEW: In addition, both authors independently computed manual reference values for 40 test claims without model assistance, then adjudicated their differences. The engine agreed with the adjudicated values within Rs 1 on 40 of 40 claims [91.2, 100.0] under the medical waiting-period reading, and on 39 of 40 [87.1, 99.6] under the original keyword reading.

**E52 · J-term + J-model · report page 17, Table 7.1** (overlap C4/O1a, which replaces the table; apply to the new table's labels)
OLD: Opus 5.5, PAL, pass3 on hard claims → NEW: Opus 5.5, PAL, pass^3 on hard claims
OLD: Both, PAL, 11 flagged keys excluded (post hoc) → NEW: Fable 5.2 and Opus 5.5, PAL, 11 audited claims excluded (post hoc)
Caption:
OLD: Model-ladder results on the 300-claim stratified test set.
NEW: Agreement within Rs 1 on the 300-claim stratified test set.

### Report page 18: Figure 7.4, Sections 7.3 and 7.4

**E53 · J-term · report page 18, Figure 7.4** (overlap C4/O1a)
OLD (label): Both PAL, 11 keys excluded (post hoc)
NEW (label): Fable 5.2 and Opus 5.5, PAL, 11 audited claims excluded (post hoc)
OLD (axis): Exact match on 300 stratified claims (%)
NEW (axis): Agreement within Rs 1 on 300 stratified claims (%)
OLD (caption): Exact-match agreement with the engine reference on the 300-claim test set.
NEW (caption): Agreement within Rs 1 with the engine-computed reference answers on the 300-claim test set.

**E54 · J-term ("planted-mutant"; diary "do not yet") · report page 18, Section 7.3**
OLD: Ten of the thirteen relations have a planted-mutant test that catches them; the remaining three (MR2, MR8, MR11) do not yet.
NEW: For ten of the thirteen relations, a test confirms that the relation detects a deliberately seeded fault (a mutant); the other three (MR2, MR8 and MR11) have no such test.
(Source: HEADLINE G6b.)

**E55 · J-term ("silent bug") · report page 18, Section 7.3** (overlap X7 for the test count, E3)
OLD: Re-introducing each known silent bug into the code was caught 23 of 23 times, and all 1,952 tests pass.
NEW: Each of the 23 re-introduced silent failures was detected by the test suite, and all 1,952 tests pass.

**E56 · J-head + J-def · report page 18, heading 7.4**
OLD: 7.4 Verification-Gate Evaluation
NEW: 7.4 Evaluation of the Consistency Gate

**E57 · J-pat (X, not Y) · report page 18, Section 7.4** (overlap B3)
OLD: ; these are notes on synthetic controls, not deployment guarantees.
NEW: . These bounds apply to synthetic controls only.

### Report page 19: Section 7.5, Table 7.2

**E58 · J-term ("slip through") · report page 19, Section 7.4** (overlap B1)
OLD: and small overpayments slip through (98.6% of +1% overpayments are missed on those claims).
NEW: and the gate misses most small overpayments on those claims (98.6% of +1% overpayments).

**E59 · J-pat (self-conscious framing) · report page 19, Section 7.4**
OLD: This is the central trade-off: wider bounds lower false alarms but also reduce sensitivity to modest mismatches.
NEW: Wider bounds reduce false alarms but also reduce sensitivity to small deviations.

**E60 · J-model · report page 19, Section 7.5** (overlap C2/X14)
OLD: The gate flagged 38 of 53 wrong Anthropic drafts (71.7%) and 42 of 48 wrong Google drafts (87.5%),
NEW: The gate flagged 38 of 53 wrong Haiku 4.5 drafts (71.7%) and 42 of 48 wrong Gemini 2.5 Flash-Lite drafts (87.5%),

**E61 · J-pat (X, not Y) + J-term (one pipeline name) · report page 19, Section 7.5**
OLD: The gains of 38 and 42 points describe a detect-and-replace pipeline, not the gate's standalone precision, and are an upper bound because the replacement is the engine's own answer.
NEW: The accuracy gains of 38 and 42 points are for a flag-and-replace pipeline that substitutes the engine's answer for each flagged draft. They are an upper bound, because that answer is also the reference answer.

**E62 · J-model + J-pat (unsupported "flagged nothing") + J-cite · report page 19, Section 7.5** (overlap E7/X9, E9; source `reports/05_scaled.md` lines 138 to 142, HEADLINE B4-3, B4-4)
OLD: LLM checkers did worse: chain-of-verification flagged 25% to 37% of correct drafts, a Haiku judge flagged nothing, and a Gemini judge lowered accuracy by 27 and 29 points.
NEW: The LLM-based checkers performed worse. Chain-of-verification [26] flagged 25% to 37% of correct drafts. A Haiku 4.5 judge flagged none of the 100 Haiku 4.5 drafts and 1 of the 100 Gemini 2.5 Flash-Lite drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 27 points on Haiku 4.5 drafts and by 29 points on its own drafts.

**E63 · J-term · report page 19, Section 7.5**
OLD: This agrees with documented position, verbosity and self-preference effects in LLM judges [9, 10].
NEW: This is consistent with the position, verbosity and self-preference biases reported for LLM judges [9, 10].

**E64 · J-model + J-term · report page 19, Table 7.2** (row labels, one header, caption; draft source of each row checked against HEADLINE B4-2b and `reports/05_scaled.md`)
OLD: Gate, Google drafts → NEW: Gate, Gemini 2.5 Flash-Lite drafts
OLD: Gate, Anthropic drafts → NEW: Gate, Haiku 4.5 drafts
OLD: Self-consistency → NEW: Self-consistency [25], Gemini 2.5 Flash-Lite drafts
OLD: Chain-of-verification → NEW: Chain-of-verification [26], Haiku 4.5 drafts
OLD: Judge: Claude Haiku → NEW: Judge: Haiku 4.5, Haiku 4.5 drafts
OLD: Judge: Gemini, Anthropic drafts → NEW: Judge: Gemini 2.5 Flash-Lite, Haiku 4.5 drafts
OLD (header): FA → NEW (header): False alarm
OLD (caption): “After” is the flag-and-replace pipeline; “Missed” is the share of incorrect drafts passed and “FA” the share of correct drafts flagged.
NEW (caption): “After” is the flag-and-replace pipeline; “Missed” is the share of incorrect drafts passed and “False alarm” the share of correct drafts flagged.

### Report page 20: Figure 7.6, Sections 7.6 and 7.7, Table 7.3

**E65 · J-model + J-term · report page 20, Figure 7.6 labels**
OLD: Gate (Google drafts) → NEW: Gate (Gemini 2.5 Flash-Lite drafts)
OLD: Gate (Anthropic drafts) → NEW: Gate (Haiku 4.5 drafts)
OLD: Judge: Claude Haiku → NEW: Judge: Haiku 4.5
OLD: Judge: Gemini (Anthropic drafts) → NEW: Judge: Gemini 2.5 Flash-Lite (Haiku 4.5 drafts)
OLD (panel b axis): % → NEW: Share of drafts (%)

**E66 · J-term ("weak") · report page 20, Section 7.6** (overlap H12)
OLD: Auxiliary components were evaluated but are not relied on for the principal claims, since several rest on weak or synthetic evaluation sets (Table 7.3).
NEW: The auxiliary components are not used for the principal claims, because several were evaluated on synthetic data, model-generated labels or an unvalidated proxy (Table 7.3).

**E67 · J-term + J-model · report page 20, Table 7.3** (cells; the numbers stay with the F/X owners)
OLD: (model-judged); against a reviewed silver set
NEW: (judged by a language model); against a reviewed silver-standard set
OLD: 600 bill images, payable exact: Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204
NEW: 600 bill images, payable within Rs 1: Gemini 2.5 Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204
OLD: 140 test claims: 26 exact before eight dev-set fixes, 140 after (overlap F4)
NEW: 140 test claims: 26 within Rs 1 before eight corrections made using the development set, 140 after
OLD: 450 drafts, three models; fact lock rejected 2/150, 0/150, 0/150; 12,163 of 12,163 figures traced
NEW: 450 drafts by Haiku 5.5, Sonnet 5.5 and Opus 5.5; fact lock rejected 2/150, 0/150, 0/150; all 12,163 figures traced to the fact record
OLD: effective sample near 111
NEW: effective sample size about 111 (2,308 examples divided by a design effect of 20.8 for clustering by source document)
OLD: Macro-F1 0.821 on silver labels (overlap X4)
NEW: Macro-F1 0.821 on silver-standard labels
OLD: No date cut-off usable;
NEW: No usable date cut-off;
OLD (caption): Headline figures for supporting components (synthetic data; several labels come from models or rules).
NEW (caption): Results for supporting components (synthetic data; several labels come from language models or rules).
(Sources: effective n = 2,308 / 20.8 ≈ 111, `reports/02_statistics.md` §3, `design_effect` in `src/bima/eval/stats.py` = 1 + (m − 1)ρ with ANOVA ICC; letter models and "traced to the fact sheet", HEADLINE N-A5-1.)

**E68 · J-head + J-term · report page 20, heading 7.7** (overlap H11)
OLD: 7.7 Withdrawn Findings and Silent Bugs
NEW: 7.7 Withdrawn Findings and Silent Failures

**E69 · J-term · report page 20, Section 7.7**
OLD: Several early findings were wrong and are kept as withdrawn (Table 7.4).
NEW: Four early findings were wrong and are reported as withdrawn (Table 7.4).

**E70 · J-term ("silent bugs") + J-pat (rather than) · report page 20, Section 7.7** (overlap H11, E3)
OLD: Thirty “silent” bugs were also numbered, each producing a plausible wrong number rather than an error.
NEW: We also recorded thirty silent failures: defects that produced plausible incorrect outputs without raising errors.

**E71 · J-cur + process diary · report page 20, Section 7.7** (overlap H11, which may condense this further)
OLD: An unknown sum insured treated as Rs. 0 underpaid 66 of 76 specifications, and for a time the engine ignored a policy's own exclusions. In every case nothing crashed; a separate check found the fault.
NEW: For example, treating an unknown sum insured as Rs 0 underpaid 66 of 76 specifications, and an earlier engine version did not apply a policy's own exclusions. Each was found by a separate check.

### Report page 21: Table 7.4, Sections 8 to 10

**E72 · J-term · report page 21, Table 7.4** (overlap H10)
OLD (header): First number → NEW: Reported value
OLD (header): What it actually was → NEW: Reason for withdrawal
OLD: 212 of 353 test examples were in training → NEW: 212 of 353 test examples also appeared in the training data
OLD: A four-document test split → NEW: The test split held only four source documents
OLD: A proxy marking 52.7% of the corpus relevant → NEW: The relevance proxy marked 52.7% of the corpus as relevant
OLD: Falsely flagged 98–100% of correct drafts → NEW: Flagged 98% to 100% of correct drafts

**E73 · J-pat (personified abstractions; X, not Y) · report page 21, Section 8, paragraph 1**
OLD: The strongest LLM setup agrees closely with the synthetic reference, but that does not make verification redundant. Agreement measures whether a model reproduces the applied rules; auditability asks whether a reviewer can trace each deduction to the policy evidence behind it. The two are not interchangeable, and the project's own bug history is the concrete case for the latter.
NEW: The highest-scoring LLM configurations agree closely with the synthetic reference, but verification is still needed. Agreement measures whether a model reproduces the applied rules. Auditability means that a reviewer can trace each deduction to the policy evidence behind it, and a high agreement score does not provide it. The thirty silent failures in Section 7.7 each produced a plausible but incorrect amount, which is why each amount needs to be traceable to its rule.

**E74 · J-term · report page 21, Section 8**
OLD: The gate caught every underpayment in the reported test, but this does not mean it catches every incorrect settlement.
NEW: The gate flagged every underpayment perturbation in the reported test. This does not show that it detects every incorrect settlement.

**E75 · J-term ("weakest link"; stacked "only") · report page 21, Section 8**
OLD: On the reviewed silver set the parser reaches only 0.529 recall, so upstream extraction remains the weakest link.
NEW: On the reviewed silver-standard set the parser's recall is 0.529, so policy extraction is the least reliable stage of the pipeline.

**E76 · H15 + J-term ("hand check") · report page 21, Section 8**
OLD: The synthetic reference comes from the same rule framework as the engine, so we test implementation agreement and not agreement with an insurer; the 40-claim hand check is only a small step away from that circularity.
NEW: The synthetic reference comes from the same rule framework as the engine, so these results measure implementation agreement (Section 3). The 40-claim manual verification used the same written rules. It therefore checks the engine's arithmetic and its implementation of those rules, but not the rules themselves.

**E77 · J-term + stacked "only" · report page 21, Section 9, Limitation 2** (overlap F7)
OLD: Policy-field extraction was reviewed by model annotators and one person, and recall on the reviewed set is only 0.529.
NEW: Policy-field extraction was reviewed by language-model annotators and one human annotator, and recall on the reviewed set is 0.529.

**E78 · J-term ("hand checks", "single reader") · report page 21, Section 9, Limitation 5** (overlap A3/X3; the old text is no longer true, N-C3-1b to 1d, N-C4-1)
OLD: Hand checks used a single reader, so no inter-rater agreement exists.
NEW: Manual verification of the 40 claims was done independently by both authors and adjudicated, using the same rule descriptions as the engine; it is therefore not an independent check of the rules.

**E79 · J-term · report page 21, Section 10**
OLD: Vague cases should go to a human reviewer.
NEW: Ambiguous cases should be referred to a human reviewer.

### Report page 22: Section 11

**E80 · J-pat (sweeping summary; "best"; "named") · report page 22, Section 11** (overlap G2/O1a, H4)
OLD: On synthetic data the best configuration agreed with the reference on 99.0% of claims, and the gate detected every named underpayment perturbation while LLM judges failed as checkers.
NEW: On synthetic data, Fable 5.2 with PAL agreed with the reference on 99.0% of claims. The gate flagged every underpayment perturbation tested, while the two LLM judges either passed almost every wrong draft (Haiku 4.5) or flagged 58% to 60% of correct drafts (Gemini 2.5 Flash-Lite).

**E81 · J-pat · report page 22, Section 11**
OLD: The experiments also show where the work is weak:
NEW: The experiments also show three limitations:

**E82 · J-pat (self-conscious framing) · report page 22, Section 11**
OLD: Our conclusion is deliberately modest. Deterministic computation
NEW: Deterministic computation

**E83 · J-term · report page 22, Section 11**
OLD: This report presented Bima Sahayak, a policy-grounded framework for LLM-assisted health-insurance claim settlement.
NEW: This report presented Bima Sahayak, a policy-grounded framework that supports policyholders with health-insurance claims, in which language models assist with reading and explanation.
(Reason: "LLM-assisted claim settlement" suggests the LLM settles the claim, which contradicts the design rule. C1 owner may adjust.)

### Front matter (pages 1 to 6, not in the supplied PDF)

**E84 · J-decl · Declaration** (OLD as quoted by the examiner; the owner should also change every other "I"/"my" in the declaration)
OLD: my ideas in my own words
NEW: our ideas in our own words

**E85 · J-ack · Acknowledgement, closing**
OLD: Regards,
Daksh Chopra
Amey Gautam
NEW: Daksh Chopra
Amey Gautam

**E86 · J-ack · Acknowledgement, generic phrasing** (OLD as quoted by the examiner)
OLD: patience, understanding and steady support, which sustained us through every stage
NEW: support throughout the project
OLD: shape Bima Sahayak from an initial idea into a carefully evaluated research prototype
NEW: develop and evaluate Bima Sahayak

### References (new entries for the standard terms used above)

The owner should check each entry against the publisher's page before adding it (no web access was used here).

**E87 · J-cite · References, new [24]** (for pass^3, E33)
NEW: [24] Yao, S., Shinn, N., Razavi, P., Narasimhan, K.: τ-bench: A benchmark for tool-agent-user interaction in real-world domains. arXiv:2406.12045 (2024).

**E88 · J-cite · References, new [25] and [26]** (for E62, E64)
NEW: [25] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., Zhou, D.: Self-consistency improves chain of thought reasoning in language models. In: ICLR (2023).
NEW: [26] Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., Weston, J.: Chain-of-verification reduces hallucination in large language models. In: Findings of ACL (2024).

**E89 · J-term · title** (recorded for completeness; I1 owns the title)
OLD: for Bharat
NEW: (I1 owner's decision; suggested "for Indian Health-Insurance Claims")

### Edit counts by kind

Counts are of edit blocks (E01 to E89) by tag; an edit with several tags is counted under each. 89 edit blocks hold 138 OLD → NEW pairs, because table and figure edits list each cell or label.

| Kind | Edit blocks | Items |
|---|---|---|
| J-term (non-standard or informal term → standard term) | 45 | see `## Terminology` |
| J-def (policy specification / consistency gate / fact lock: define once, plain prose after) | 9 | 5 prose PolicySpec uses, 4 gate names unified, 1 fact-lock definition |
| J-pat (all AI-writing patterns) | 22 | of which "X, not Y" rewritten 12 (2 kept, DEFEND); aphorism or personified 5; set-up or self-conscious framing 5; stacked hedges or diary 8; sweeping summaries 3 |
| J-cur "Rs." → "Rs" | 9 | 14 occurrences (10 text, 4 figure labels) |
| J-num (Indian format and units → international; scale consistency) | 7 | 4 Indian-format values, 7 Fig 4.1 ticks, 3 decimal-to-percent changes in 7.2 |
| J-model (provider or partial name → model name) | 8 | 18 figure and table labels (Fig 7.3: 8, Table 7.2: 6, Fig 7.6: 4), 2 Table 7.3 cells, 5 text sentences |
| J-head | 5 | 1 question heading, 4 others |
| J-decl / J-ack | 1 / 2 | 1 / 3 phrases |
| J-cite (new references) | 3 | [24] to [26] |
| H5 / H14 / H15 | 3 / 1 / 1 | |

**Every Indian-format number in pages 7 to 23 and its replacement:**

| Where | OLD | NEW |
|---|---|---|
| p. 7, Fig 1.1 | 3.26 crore | 32.6 million |
| p. 15, Section 7.1 | Rs. 2,61,000 | Rs 261,000 |
| p. 15, Section 7.1 | Rs. 1,48,275 | Rs 148,275 |
| p. 15, Section 7.1 | Rs. 2,12,850 | Rs 212,850 |

No other number in the text, tables or figures uses lakh/crore grouping: all other five-digit and larger values (15,305; 11,441; 12,791; 53,184; 12,163; 9,000; 4,000; 1,952; 71,750; 20,000) already use international grouping. The PDF never uses ₹. Some record files (HEADLINE B4-6) use ₹ and Indian grouping; anyone quoting from them in the paper must convert.

## New evidence

None. This was a reading and wording task: no result was recomputed and no API call was made (cost $0). Facts checked for the NEW text, with their sources:
- Model identities in 7.5 and Fig 7.3: `docs/PAPER_FACTS.md` §7 (B4 scaled and A1 scaled main: `anthropic/claude-haiku-4.5`, `google/gemini-2.5-flash-lite`).
- Judge rates: `reports/05_scaled.md` lines 138 to 142 (Haiku 4.5 judge missed 100% / 98%, 0 / 100 and 1 / 100 flagged; Gemini 2.5 Flash-Lite judge false alarms 60% / 58%, −27 / −29 points); HEADLINE B4-3, B4-4.
- Effective sample size: `reports/02_statistics.md` §3 (n 2,308 in 20 documents, design effect 20.8, effective n 111); `src/bima/eval/stats.py::design_effect`.
- Seeded-mutant tests: HEADLINE G6b. Revert check: `scripts/verify_silent_bugs.py` docstring, HEADLINE G8b.
- Manual verification counts in E51 and E78: HEADLINE N-C3-1c, N-C3-1d.
- Appeal-letter models and "traced to the fact sheet": HEADLINE N-A5-1.

## Viva answers

1. **"Why do you call it pass^3? Is that a standard metric?"** It is the pass^k measure introduced with τ-bench (Yao et al. 2024): the share of tasks that succeed in all k independent trials. With k = 3 it is the fraction of claims answered correctly in all three independent runs. We report it on the 100-claim hard stratum, where Opus 5.5 PAL scores 0.99 on the original keys and 1.000 (100 / 100) on the medical waiting-period keys (`reports/B3_results.md`; HEADLINE N-B3-2, N-B3-11). It measures consistency across runs, which one-run accuracy does not show.

2. **"Was this pre-registered?"** It was not pre-registered in the sense of a public registry such as OSF. Instead, each experiment's analysis plan was written and committed to the repository before data collection (before the first API call or training run). Examples are `reports/A5_design.md` for the appeal letters and `reports/A1_eval_prereg.md` for the A1 evaluations. For any experiment, `git log` on the plan file and on its result file shows the order of the two commits. (RJ did not re-check the commit order for every experiment; the lead should check the ones named in the viva.)

3. **"What is a silent failure, and why do you report thirty?"** A silent failure is a defect that produces a plausible but incorrect output without raising an error. An example is an unknown sum insured treated as Rs 0, which underpaid 66 of 76 specifications. To show that the tests would catch them, `scripts/verify_silent_bugs.py` puts each fixed defect back into the code and confirms that the tests written for it fail. This holds for 23 of 23 defects that can be reverted this way (HEADLINE G8b). This is mutation testing with real historical faults as the mutants.

4. **"What do 'policy specification', 'consistency gate' and 'fact lock' correspond to in the literature?"** The policy specification is an executable encoding of contract terms, in the "rules as code" tradition (for example the Catala language for legislation). The consistency gate is a runtime range check: it accepts a payout only inside an interval [B − D_hi, B − D_lo] derived from the same specification. Because it shares that specification with the engine, we name the shared-error risk a common-mode error. The fact lock is a post-generation grounding check: every number in the generated text must appear in the fact record. It does not check how the number is used (Section 5.5).

5. **"Why 'agreement within Rs 1' and not 'exact match'?"** The engine rounds half-up to the paisa, while models round differently or drop paise. A tolerance of Rs 1 separates arithmetic errors from rounding. Calling a toleranced comparison "exact" was inaccurate, so the report now says "agreement within Rs 1" everywhere.

## Terminology

Use one name for each component and each model, everywhere (text, tables, figures). Where a standard term is kept, the note says where in the field it is used.

| Old | New | Reason |
|---|---|---|
| hand checks; hand check | manual verification | Informal; "manual verification" is the usual term in evaluation sections. |
| worked by hand without a model | manually computed reference values, without model assistance | States what was produced (reference values) and how. |
| single reader | (no longer true) both authors, independently, then adjudicated | Record N-C3-1b to 1d. If the case ever comes up: "single annotator; inter-annotator agreement could not be computed". |
| inter-rater agreement | inter-annotator agreement | Standard in NLP annotation (Cohen's kappa, Artstein and Poesio 2008). |
| answer keys; flagged keys | reference answers; audited claims | "Answer key" is exam language; "reference answer" is used in QA/MT evaluation. |
| generator wording defects | errors in the generated claim descriptions | Says what was wrong and where. |
| silent bugs; "silent" bugs; known silent bug | silent failures (defects that produced plausible incorrect outputs without raising errors) | "Bug" is slang; "silent failure" and "silent data corruption" are used in software reliability. |
| capability gate fired | the pre-specified stopping criterion was met | "Gate fired" is internal slang; stopping rules are standard in trial design. |
| pre-registered | pre-specified analysis plan, committed before data collection | "Pre-registered" implies a public registry (OSF, AsPredicted); a repo commit is not one. |
| design file | analysis plan | Standard term (statistical analysis plan). |
| paid model call; calls | API call; API calls | Neutral; cost is reported separately. |
| provenance stamp | run metadata (code version, seed, input hashes) | Coined; "run metadata" is used in ML experiment tracking (MLflow, W&B). |
| Provenance of Results (heading) | Run Metadata and Reproducibility | Same; "provenance" alone is fine (W3C PROV) but the heading should say what is recorded. |
| model ladder; ladder; Model-ladder results | comparison across model sizes (and generations) | Coined. |
| pass3 / pass^3 (undefined) | pass^3: the fraction of claims answered correctly in all three independent runs | Standard as pass^k (Yao et al. 2024, τ-bench); define on first use (Section 6). |
| exact match … where exact means within Rs 1; exact-match agreement / accuracy; payable exact | agreement within Rs 1 | "Exact" with a tolerance is a contradiction. |
| dev-set fixes | corrections made using the development set | Informal. |
| dev | development | Spell out in prose and tables. |
| effective sample near 111 | effective sample size about 111 (n divided by the design effect) | Kish's effective sample size; design effect 1 + (m − 1)ρ, ANOVA ICC (Kish 1965). |
| probing URLs; recovered by probing URLs | award books published on the Council for Insurance Ombudsmen website, including books not linked from the monthly archive | Neutral and accurate; "probing" sounds like intrusion. |
| PolicySpec (in prose) | policy specification (PolicySpec in code only) | Coined class name; defined once in 5.1. Related field term: "rules as code" or executable specification (e.g. Catala, Merigoux et al. 2021). |
| policy-bound gate; bounds-based gate; verification gate; Verification-Gate | consistency gate (defined once as "policy-bound consistency gate") | Four names for one component. Related standard ideas: runtime verification and range or interval checks. |
| Fact Lock / fact lock (undefined at first use) | fact lock, defined in 5.5 as a check that limits numbers in generated text to a fact record | Coined; define once. Related to grounding or attribution checks in NLG evaluation. |
| common-mode error | defined on first use: an error in the policy specification that affects engine and gate in the same way | Reliability-engineering term (common-mode or common-cause failure, IEC 61508). Kept with a definition. |
| synthetic oracle | engine-computed reference answers | "Test oracle" is standard in software testing (Barr et al. 2015), but readers outside testing misread "oracle". |
| demo claim | worked example claim | Informal. |
| visible penalty | room-rent excess | Uses the engine's own stage name. |
| fresh 300-claim holdout | separate held-out set of 300 claims | "Held-out set" is standard ML usage; "fresh" is informal. |
| planted-mutant test | test with a deliberately seeded fault (mutant) | Mutation testing (DeMillo et al. 1978; Jia and Harman 2011) uses "mutant" and "seeded fault". |
| harness … confirms that a test crashes | script … confirms that the tests fail | A test fails, it does not crash; this is also what the script checks. |
| FA | False alarm | Undefined abbreviation in a table header. |
| detect-and-replace pipeline / flag-and-replace pipeline | flag-and-replace pipeline | Two names for one thing; keep the table's. |
| model-judged | judged by a language model | Clearer. |
| silver set; silver labels | silver-standard set; silver-standard labels | Standard term (silver-standard corpora, e.g. CALBC, Rebholz-Schuhmann et al. 2010). |
| Headline figures | Results | Journalistic. |
| First number / What it actually was | Reported value / Reason for withdrawal | Informal table headers. |
| fixed JSON output | structured JSON output | Matches the method name used in Fig 7.3 and the B3 records. |
| rule inventory | encoded rules | Plainer. |
| slip through | are missed by the gate | Informal. |
| the weakest link | the least reliable stage of the pipeline | Cliché. |
| broke that expectation; We first expected | (H7 owner) a neutral statement of the result | Development-diary framing. |
| the method decides almost everything | large differences between prompting methods | Overstated and unmeasured; no variance decomposition was done. |
| Can an LLM Compute the Settlement? | LLM Agreement on Settlement Computation | Blog-style question heading. |
| Evaluation Contamination and Regulation | Regulatory Sources and Research Gap | The contamination text moves to the appendix (H5). |
| Withdrawn Findings and Silent Bugs | Withdrawn Findings and Silent Failures | As above. |
| Anthropic drafts / Google drafts | Haiku 4.5 drafts / Gemini 2.5 Flash-Lite drafts | Name the model, not the provider (E9). |
| Claude Haiku; a Haiku judge | Haiku 4.5; a Haiku 4.5 judge | Two Haiku versions appear in the report (E9). |
| Gemini; a Gemini judge; Flash-Lite | Gemini 2.5 Flash-Lite | Full name as the result files give it. |
| one provider's model; older models | Haiku 4.5; Haiku 4.5 and Gemini 2.5 Flash-Lite | Name them (H8). |
| three models (appeal letters) | Haiku 5.5, Sonnet 5.5 and Opus 5.5 | Name them. |
| the best configuration; the strongest LLM setup | Fable 5.2 with PAL; the highest-scoring configurations | "Best" is not supported by a test (G2: v1 Fable PAL v. Opus PAL p_BH 0.651). |
| Rs. | Rs | House style (one form everywhere, no full stop). |
| 2,61,000 / 1,48,275 / 2,12,850 (Indian grouping) | 261,000 / 148,275 / 212,850 | One digit grouping in text and figures (the figures were already international). |
| 3.26 crore | 32.6 million | Same; lakh and crore are not used in the international format. |
| 0.98 to 0.997; +0.277 [0.22, 0.33] | 98.0% to 99.7%; +27.7 points [22, 33] | Same scale as Table 7.1 in the same section. |
| model annotators; one person | language-model annotators; one human annotator | Standard annotation terms. |
| vague cases | ambiguous cases | "Vague" is also one of the clause-flag labels; avoid the clash. |
| porting advisor that only advises | advisory tool for porting a policy to another insurer | Circular phrasing. |
| used soundly; is right | used correctly; is correct | "Soundly" has a technical meaning in verification (soundness); avoid it here. |
| traceable architecture | architecture that … links every amount to its source clause | Says what traceable means. |
| LLM-assisted health-insurance claim settlement | framework that supports policyholders with health-insurance claims, with language models for reading and explanation | The old phrase suggests the LLM settles the claim (C1). |
| The tools find; the model explains. | Deterministic tools retrieve policy facts and compute every amount; the language model only explains their output. | Aphorism → design rule. |
| Every number … is verified against a tool-generated fact record | Every number … is checked for presence in a fact record produced by the tools | H14: the lock checks presence, not use. |
| only a small step away from that circularity | the manual verification used the same written rules, so it checks arithmetic and implementation, not the rules | H15: plain statement. |
| this describes our search, not proof that none exists | (cut) | H5; "to our knowledge" already says it. |
| Our conclusion is deliberately modest. | (cut) | Self-conscious framing. |
| This is the central trade-off: | (cut; the trade-off stated directly) | Self-conscious framing. |
| the real difficulty is therefore not only … but … | A policyholder therefore needs … | Set-up and "not only X but Y" pattern. |
| Instead of asking whether … this project asks a narrower question: …? | This project studies whether … | Set-up then twist; question form. |
| decision support for policyholders, not as an autonomous claim adjudicator | decision support for policyholders; the claim decision remains with the insurer | "X, not Y" pattern. |
| notes on synthetic controls, not deployment guarantees | These bounds apply to synthetic controls only. | "X, not Y" pattern. |
| describe a detect-and-replace pipeline, not the gate's standalone precision | are for a flag-and-replace pipeline that substitutes the engine's answer | "X, not Y" pattern. |
| LLM judges either missed every error or rejected correct answers; LLM judges failed as checkers | per-judge rates (Haiku 4.5 passed almost all wrong drafts; Gemini 2.5 Flash-Lite flagged 58% to 60% of correct drafts) | Sweeping summary; chain-of-verification missed only 13%. |
| a Haiku judge flagged nothing | flagged 0 of 100 own-family and 1 of 100 other drafts | Not exactly true (B4-3). |
| Regards, (Acknowledgement) | (removed) | Letter format. |
| my ideas in my own words (Declaration) | our ideas in our own words | Two authors (I5). |
| patience, understanding and steady support, which sustained us through every stage; shape Bima Sahayak from an initial idea into a carefully evaluated research prototype | support throughout the project; develop and evaluate Bima Sahayak | Generic phrasing. |
| for Bharat (title) | (I1 owner) | Marketing tone. |
| Kept: metamorphic relation | (kept) | Standard (Chen et al. 1998; Segura et al. 2016 survey). |
| Kept: mutation testing | (kept) | Standard (DeMillo et al. 1978). |
| Kept: LLM judge / LLM-as-a-judge | (kept) | Standard (Zheng et al. 2023, cited as [9]). |
| Kept: PAL; chain-of-thought; self-consistency; chain-of-verification | (kept; cite [5], [6], add [25], [26]) | Standard method names; the last two were uncited. |
| Kept: Wilson interval; McNemar; Benjamini–Hochberg | (kept) | Standard statistics. |
| Kept: exchangeability test | (kept) | Used by Oren et al. 2024 ([21]) for black-box contamination. |
| Kept: implementation agreement / policy fidelity / adjudication agreement | (kept; defined in Section 3) | Defined terms. They map onto verification ("built right"), validation ("right thing built") and external validity (IEEE 1012). |
| Kept: proportionate deduction; room-rent limit; sub-limit; co-payment | (kept) | IRDAI regulatory terms (Master Circular 2024). |

## Records

Lines for the lead to add (I did not edit any record file):

- `docs/PAPER_FACTS.md`, §19 ("Things worth knowing"), new bullet: "**Paper terminology and house style (28 Nov review, `reports/review/RJ.md`).** Rs without a full stop, international grouping (Rs 148,275; 32.6 million, not 3.26 crore); 'agreement within Rs 1' (never 'exact'); pass^3 = fraction of claims correct in all three independent runs (pass^k, τ-bench); policy specification / consistency gate / fact lock defined once; model names: Fable 5.2, Opus 5.5, Sonnet 5.5, Sonnet 4.6, Haiku 5.5, Haiku 4.5, Gemini 2.5 Flash-Lite (B4 drafts and judges and the Sep 150-claim study are Haiku 4.5 and Gemini 2.5 Flash-Lite)."
- `REPORT_FOR_REVIEW.md`, review-response section: "J (terminology and writing): 89 exact OLD → NEW edits in `reports/review/RJ.md` (86-row terminology table). The Declaration and Acknowledgement pages are not in the supplied PDF; the owner applies E84 to E86 from the examiner's quotes."
- No HEADLINE, PROGRESS, TASKS or LIMITATIONS rows: no new number, and no limitation was removed. (The "single reader" line in Limitation 5 is replaced because it is no longer true, per N-C3-1b to 1d; it is not dropped.)

## Blocked

1. **Front matter (Declaration and Acknowledgement).** These pages are not in the supplied PDF (pages 7 to 23) or in the repository, so E84 to E86 work from the examiner's quoted phrases. To finish, the owner needs to open pages 1 to 6, apply the three edits, and change every other singular "I"/"my" in the declaration. Signatures and dates (I5) are also on those pages.
2. **Figure sources.** E04, E21, E35, E42, E43, E47, E53 and E65 change labels inside figures. The figure files are not in the repository (`docs/paper/figures_data/` has data CSVs only), so the owner, or whoever made the figures, must regenerate them. Minor, not listed as edits: the y-axes of Fig 7.5 (to 120) and Fig 7.6 (to 125) run past 100% and could be capped at 100.
3. **Three new references (E87, E88).** They are written from memory without web access. The owner should check authors, venue and year before adding [24] to [26]. If the owner prefers no new references, define pass^3 without the citation and drop [25] and [26] from E62 and E64.
4. **Overlapping sentences.** About 20 edits (marked "overlap") sit in sentences that the H4, H7, H8, A3/X3, C2/X14, G2/O1a, B3, H11 and F4 owners may rewrite. The lead should apply their content first, then the term replacements from `## Terminology` to the result, so the two sets do not conflict.
