# Review response, agent RA (28 Nov 2026)

*Superseded in part, 28 Nov 2026, by `OWNER_NOTE_HANDCHECKS.md`:* no statement from Amey is needed (the owner's statement L2 is the final record, `docs/PERMISSIONS.md` §8) and no reader outside the project will be added; open item 1 below is closed. C3 and C4: both authors worked the items independently and by hand, then adjudicated their differences; the only limitation kept is rule design.

Findings: A1, A3, A4, E1 to E10, G1 to G3; addendum X3, X6, X7, X8 (E1), X9 (E7), X10 (E4), X12, X13.
Branch `lead/ra` (from `e6e86f6`). No API call; cost $0. All claims are synthetic.

Key sets used throughout: **v1** = frozen keyword keys (what the submitted report used; superseded);
**v2_wait** = waiting-period list matched by cited ICD-10 disease group (current); **v2_both** = sub-limits
too (read with care: the sheets the models saw stated a keyword test for sub-limits).

E2, E3 and E5 were added by the lead after the first merge and are answered below. E6 is RB's: the gate's 176
payable claims are the payable part of a separate 200-claim set, with 24 repudiations. See RB's response file; I
did not redo it.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| A1 | DEFEND + CHANGE | The engine was never checked against an adjudicated standard outside the project. The reference answers are the engine's output, so its 100% is by construction. What we have: (1) manual verification by both authors from the stated rules, (2) rules cited to IRDAI text, (3) the award comparison (A2, another agent). Paper now says so in Fig 7.3, 7.2, Discussion and Limitation 5. | `results/b3_handcalc.json`; `tools/handcalc/index.html` (the kit gives the engine's rule order); `reports/A0b_engine_rules.md` | Done (edits below) |
| A3 | DEFEND + CHANGE | Two annotators, the two authors, worked the 40 claims independently and then adjudicated. Daksh wrote the engine: every commit to `src/bima/engine` comes from his account. The record attributes no engine code to Amey. Amey entered his answers while logged in to Daksh's claude.ai account (owner's statement, lead prompt L2). Both checkers worked from the engine's stated rule list, so the check tests the implementation of those rules. It does not test the rules themselves. | `reports/B3_handcalc.md`; `git log -- src/bima/engine` (8 commits, 1 author); `AGENT_LEAD_PROMPT.md` L2 | Done; one owner item in Blocked |
| A4 | DEFEND + CHANGE | Read the code. Each LLM got a text sheet (`describe_policy`, `describe_claim` before `2d9d38c`) plus `SYSTEM`'s seven-step order. The engine got the typed `PolicySpec` and `ClaimInput`. The sheet is a fixed rendering of the same record, and non-payable lines come pre-marked. So the task is reading a fixed-format sheet, then rule application and arithmetic. Extraction from policy wording is not part of it. The 11 flags are claims where the engine used a rule the sheet left unstated (3 accident carve-outs) or open to another reading (8 "calculus"). **Report error found:** "without them Fable 5.2 and Opus 5.5 both score 100.0%" is wrong for Opus 5.5 PAL, which scores 286/289 = 0.990. Only its pass^3 on the hard stratum is 98/98. | `src/bima/models/deduction_a1.py`; `scripts/audit_b3_answer_key.py`; `src/bima/engine/claims.py` lines 146, 156; `results/b3_analysis.json` → `test_excl` | Done |
| E1 / X8 | RUN + CHANGE | 15,305 = 3,254 health + 11,441 life + 610 other. The 610 are 508 miscellaneous, 57 fire, 40 motor and 5 with no line recorded. | `results/review_award_lines.json` (reproduces `results/award_dedup.json`) | Done |
| E4 / X10 | CHANGE | Stress set results added. No configuration reached 100%. The best was Sonnet 5.5 CoT at 99% [94.6, 99.8] on v1 and v2_wait. Only 3 models were run on it. | `results/b3_rescore_medical.json` → `headline.*.stress`; `results/b3_stress.json` | Done |
| E7 / X9 | CHANGE | Added the second Gemini-judge row (Google drafts: 52% before, 23% after, 67% missed, 58% false alarms). | `runs/b4_scaled/results.json` (sha256 `b83a953699823f1a`) → `summaries`; `results/b4_gate_detection.json` | Done |
| E8 | DEFEND + CHANGE | Two different sets. The holdout (22 Oct) came from the October single-policy generator (seed 20261231, claim ids `KDA-*`, 300 claims × 5 calls × 6 models = 9,000 rows). The B3 test set (11 Nov) came from the varied-policy generator (`src/bima/synth/cases.py`, seed 20261111, ids `B3-20261111-*`, stratified 100/100/100). Text now says this. | `reports/holdout_design.md`; `reports/B3_design.md` §Sets; `runs/trackB_holdout_v2/rows.jsonl` (9,000 lines) | Done |
| E9 | CHANGE | The 7.5 judge is **Claude Haiku 4.5** (`anthropic/claude-haiku-4.5` via OpenRouter, temperature 0, JSON mode). Haiku 5.5 is not involved. The Gemini judge is `google/gemini-2.5-flash-lite`. "Anthropic drafts" are Haiku 4.5 drafts. pass^3 is defined at first use. | `runs/b4_scaled/results.json` → `providers`; `scripts/run_b4_scaled.py` | Done |
| E10 / H16 | RUN + CHANGE | Built the table of model IDs as sent, API and version (`anthropic-version: 2023-06-01`; OpenRouter `/api/v1`), and temperature, effort and max_tokens per run. §4.4 and Limitation 6 are reworded to say what is still not recorded: the returned snapshot string, the default effort used when none was sent, and commits for September runs (source digest only). 3 of the 9 B3 commits are missing from the object store. | `reports/review/model_ids_table.md` | Done |
| G1 | RUN + CHANGE | McNemar + BH reported. Between models within each method (pre-specified, 50 pairs): 43 significant on v1, 45 on v2_wait and 45 on v2_both, which reproduces the committed counts. Within each model across methods (post hoc, 31 pairs): 15 on v1, 14 on v2_wait. Fable 5.2 PAL v. direct: 1 discordant claim, p = 1.0. | `results/review_b3_stats.json`; `scripts/review_b3_stats.py` | Done |
| G2 | RUN + CHANGE | Every Table 7.1 row now has a Wilson CI on both key sets, and "best" is dropped. Fable 5.2 v. Opus 5.5 on PAL: p_BH 0.651 (v1), 0.136 (v2_wait). On direct, Fable 5.2 is ahead of Opus 5.5: p_BH 0.008 (v1), 0.0006 (v2_wait). | same | Done |
| G3 | RUN + CHANGE | Low v. medium effort is not significant after BH: v1 31 v. 16 discordant, p 0.041 raw, 0.072 adjusted; v2_wait 0.061 / 0.106. Both are far below default (p_BH < 1e-6), and there were 0 thinking tokens at both. | same → `effort_direct` | Done |
| X3 | CHANGE | All three "single reader" lines rewritten (7.2, Discussion, Limitation 5). C3: two authors, independent, then adjudicated. C4: two annotators, kappa 0.488 to 0.893 on five flags, 34 of 36 disputed labels adjudicated. | `results/b3_handcalc.json`; `results/b6_gold.json`; HEADLINE N-C3-1c/1d, N-C4-1, N-C4-6 | Done |
| X6 | CHANGE | §4.3 now says ambulance (List I item 67) is a separate engine rule (`bima.engine.ambulance`). It affects 36/300 test and 12/100 stress claims, reported with and without them. Table 5.2 wording is shared with D5 (another agent). | `reports/A0b_engine_rules.md` §2; `results/engine_rule_impact.json`; `reports/B3_results.md` | Done (coordinate D5) |
| X7 | CHANGE | 1,952 → 3,432 tests (the lead's run on main `2347b72`); 23/23 bug reverts is unchanged. | lead message; HEADLINE G8b | Done; PROGRESS still says 3,043 |
| X12 | CHANGE | A4 wrongful-deduction row added with current E5b numbers: 115/116 found, precision 115/115, 0/434 correct cuts called unsupported, F1 0.996 [0.986, 1.000], 122 letters / 140 cases. The addendum's 122/123 (11 Nov) and E5's 116/117 (27 Nov) are marked superseded. | `results/a4_wrongful_f1_medical.json`; `results/a4_claims_eval_text_medical.json`; HEADLINE E5b, E5b-F1 | Done |
| X13 | CHANGE | Table 7.1 now has both key sets, with the moved claims listed below. Medical-match sentence added to Methods. | `data/benchmarks/b3/keys_v2.json`; `results/b3_rescore_medical.json` → `moved_claims`; `data/reference/disease_synonyms_table.json` (34 groups) | Done |
| E2 | DEFEND + CHANGE | The report's "205 − 3 travel = 202" is a misreading that our own text invited. The 3 travel documents were never part of the 205 − 130 gap: a parser defect (silent bug 29) had admitted them as health specifications (133), and the fix moved them back among the 15 travel documents (130). Of 214 PDFs: 9 are byte-identical copies, leaving 205 distinct. Of the 205: **130 parsed** (69 wordings, 61 CIS), **72 classified outside health indemnity by content** (17 fixed-benefit, 15 travel, 11 personal accident, 6 motor, 2 life, 21 unclear: no clear health or hospitalisation terms; the unclear group includes Oriental surety-bond and parametric wordings and 4 Care Health documents, Extra Care CIS, Instant Care CIS and wording, Special Care CIS), and **3 with no extractable text** (scanned or empty). 130 + 72 + 3 = 205. The 130 specs carry 96 distinct UINs, and 7 have none. 18 UINs are shared by 2 to 8 specs: 9 are a wording with its CIS, and one UIN (`ADIHLIP27048V022627`, the Activ One variants) appears 8 times. So 130 specs are not 130 products. Product categories (110 standalone hospitalisation, 8 add-ons, 3 narrow, 1 package, 8 not hospitalisation) were judged by an agent and not checked by a person. | `results/v1_step1_parse.json` → `summary`, `documents`; `results/spec_product_lines.json` → `rows`, `judged_by`; `docs/EXPLAINED.md` §8 bug 29; commit `a91c075` | Done |
| E3 | RUN + CHANGE | 30 numbered bugs. The harness `REVERTS` held 23 (labels 1 to 21, 28, 30). The record's reason: "Bugs 22–27, found on 14 October, are fixed and documented but not yet in that harness" (`docs/EXPLAINED.md` §8); none is recorded for 29. **Now closed:** all 7 are added, so `REVERTS` holds 30 entries. For 24, 26 and 29 the selectors point at existing tests. For 22, 23, 25 and 27 I wrote a known-answer test first, each in its own commit. Each planted bug was checked one at a time: 7 of 7 caught, each selector green before and after, tree clean. | `scripts/verify_silent_bugs.py` (`0cc01df`); tests `86606e5`, `a0c57d2`, `e6a077d`, `2004f28` | Done |
| E5 | DEFEND + CHANGE | Two different 200-claim sets. Table 4.1's "600 images, 200 letters" is the **B7 bill-reading benchmark**: 200 synthetic claims from the B3 generator (seed 20261120, repudiated cases skipped), each rendered as 3 images (clean, scan, poor = 600), each with one settlement letter. Bill reading uses all 200. The **claim reader (A4)** uses its own set, `scripts/eval_a4_claims.py` seed 20261112, 200 claims: cases 1 to 60 dev, 61 to 200 test. The 140 in Table 7.3 is that test split; within it, 18 claims are repudiated by the reference, so 122 carry a letter with an amount owed. Table 4.1 omits the A4 set. | `scripts/build_b7_benchmark.py`; `results/b7_benchmark.json` (n 200, images 600, clean letters 113); `reports/A4_claim_understander.md` §5; `results/a4_claims_eval_text_medical.json` → `design`, `summary.text.test` | Done |

## Paper edits

**E1 · report page 10, section 4.1**
OLD: After de-duplication the corpus holds 15,305 distinct awards, of which 3,254 relate to health and 11,441 to life (Figure 4.1).
NEW: After de-duplication the corpus holds 15,305 distinct awards: 3,254 relate to health, 11,441 to life and 610 to other lines of business (508 miscellaneous, 57 fire, 40 motor and 5 with no line recorded) (Figure 4.1).

**E1 · report page 11, Figure 4.1**
OLD: (bars) Health 3,254; Life 11,441
NEW: (bars) Health 3,254; Life 11,441; Other lines 610. Caption unchanged.

**X6 · report page 11, section 4.3**
OLD: A check against the IRDAI circular matched all 18 exclusion codes and 145 of 146 annexure items; one item (ambulance) is missing from our table.
NEW: A check against the IRDAI circular matched all 18 exclusion codes and 145 of 146 annexure items. The remaining item, road ambulance (List I item 67), is applied by a separate engine rule: an ambulance charge is not payable as a bill line unless the policy states its own ambulance benefit, which is then paid up to its cap. The rule was added after the reference answers of the synthetic sets were frozen. Under it, 36 of the 300 test claims and 12 of the 100 stress claims would change, so Section 7.2 reports results with and without them.

**E10 · report page 11, section 4.4**
OLD: Every result file records the script, code version, random seed, package versions and input hashes, so that any reported number can be traced to the data and code that produced it.
NEW: Every result file records run metadata: the script and its arguments, the code version, the random seed, package versions and input hashes. For runs made before the repository's first commit (September 2026), the code version is a digest of the source files. Table A.1 lists, for every model in this report, the model identifier as sent, the API and its version, and the temperature, reasoning-effort and output-length settings. The model snapshot string returned by each API was not stored.
(Table A.1 = the first table of `reports/review/model_ids_table.md`, as an appendix.)

**X13 · report page 13, section 5.3 (after "...so the engine warns instead of guessing.")**
OLD: so the engine warns instead of guessing.
NEW: so the engine warns instead of guessing. A disease named in a waiting-period list or a sub-limit is matched to the diagnosis by a fixed table of 34 ICD-10 (WHO 2019) disease groups, each term cited to its code. The literal word also still matches.

**A1 · report page 17, Figure 7.3**
OLD: (label) Deterministic engine
NEW: (label) Deterministic engine (defines the reference)
OLD: Figure 7.3: Exact-match accuracy of prompting methods on 150 synthetic claims (older models). PAL bars are dark.
NEW: Figure 7.3: Exact-match accuracy of prompting methods on 150 synthetic claims (Claude Haiku 4.5 and Gemini 2.5 Flash-Lite through OpenRouter, September 2026). The engine scores 100% by construction, because the reference answers are its output. PAL bars are dark.
(H8 owns the move-or-name decision; this caption is consistent with naming.)

**E8 · report page 17, section 7.2**
OLD: A fresh 300-claim holdout (9,000 calls) agreed: Sonnet 5.5 and Opus 5.5 reached 0.98 to 0.997 on every method, and the PAL advantage for Haiku 4.5 replicated at +0.277 [0.22, 0.33].
NEW: A separate 300-claim holdout gave the same picture. It was drawn from the earlier single-policy generator with a new seed and is distinct from the stratified test set below (9,000 API calls, six models). Sonnet 5.5 and Opus 5.5 reached 0.98 to 0.997 on every method, and the PAL advantage over chain-of-thought for Haiku 4.5 replicated at +0.277 [0.22, 0.33].

**A4, G1, G2, E4, X6, X13 · report page 17, section 7.2**
OLD: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). The best configuration reached 99.0% exact match. A post-hoc audit marked 11 of the 300 answer keys as generator wording defects; without them Fable 5.2 and Opus 5.5 both score 100.0%, but because the audit came after the check the unadjusted score stays primary.
NEW: The stratified 300-claim test set is the primary comparison (Table 7.1, Figure 7.4). Each model received the policy and the claim as a short text sheet, with the policy terms, the claim facts and the itemised bill, in which non-payable lines were already marked. A system prompt listed the deduction order. The engine received the same facts as typed fields. The task therefore measures reading a fixed-format sheet, applying the stated rules in order and doing the arithmetic. Extraction from policy wording and the identification of non-payable items are evaluated separately (Section 7.6). The reference answers were first computed with a literal keyword match of the specified-disease list. We later matched that list by cited ICD-10 disease group, which moves five test claims to repudiation. Table 7.1 reports both sets of reference answers. With the medical match, Fable 5.2 agreed with the reference on 99.7% of claims with direct answers and on 99.3% with PAL, and Opus 5.5 on 98.0% with PAL. With the keyword match the figures are 98.7%, 99.0% and 98.3%. Paired McNemar tests between models within each method (50 comparisons, Benjamini–Hochberg correction) were significant for 45 pairs with the medical match and 43 with the keyword match. Fable 5.2 and Opus 5.5 do not differ with PAL (adjusted p = 0.14; keyword match 0.65). Fable 5.2's PAL and direct answers differ on one claim (p = 1.0). With direct answers Fable 5.2 is ahead of Opus 5.5 (adjusted p < 0.001; keyword match 0.008). A post-hoc audit found errors in the generated claim descriptions of 11 test claims, where the sheet left the engine's rule unstated or open to another reading. In 8 of them the sheet listed "calculus" and the diagnosis was cholelithiasis. In the other 3 the engine lifted a waiting period for an accident, which the sheet did not state. Without these claims (keyword match, post hoc), Fable 5.2 scores 100.0% [98.7, 100.0] with both methods and Opus 5.5 scores 99.0% [97.0, 99.7] with PAL. The unadjusted scores stay primary. Another 36 test claims carry an ambulance line that the frozen reference pays and the later ambulance rule would not (Section 4.3). Without them, Fable 5.2 (both methods) and Opus 5.5 with PAL each score 99.6% [97.9, 99.9] with the keyword match. On the 100-claim stress set, which has at least four interacting rules per claim and was run on Haiku 4.5, Sonnet 5.5 and Opus 5.5 only, no configuration reached 100%. The highest was Sonnet 5.5 with chain-of-thought, at 99% [94.6, 99.8] with either match.

**A1, A3, X3 · report page 17, section 7.2**
OLD: In addition, 40 test claims were worked by hand without a model and the engine matched all 40 within Rs. 1 [91.2, 100.0], though with a single reader.
NEW: Both authors also computed the payable amount for 40 stratified test claims by hand. They worked independently, from the same sheets the models received and without the engine's answers, and then adjudicated their judgement notes together. Their submitted figures agreed with each other on all 40 claims. The engine agreed within Rs 1 with the adjudicated answer on 39 of 40 claims with the keyword match [87.1, 99.6] and on 40 of 40 with the medical match [91.2, 100.0]. The one difference, claim 00093, is the waiting-period reading described above. Because the sheets state the engine's rule order, this manual verification checks the implementation of the stated rules. Whether those rules match insurer practice is not tested.

**G2, X13, E9 · report page 17, Table 7.1 (replace the table and caption)**
OLD: Configuration or finding | Reported result / Fable 5.2, PAL 99.0% [97.1, 99.7] / Opus 5.5, PAL 98.3% / Opus 5.5, PAL, pass3 on hard claims 99.0% / Both, PAL, 11 flagged keys excluded (post hoc) 100.0% / Sonnet 5.5, direct, low / medium effort 78.3% / 73.3% / Haiku 4.5, direct 8.0% [5.4, 11.6] / Table 7.1: Model-ladder results on the 300-claim stratified test set.
NEW:

| Configuration | Keyword match (as first reported) | Medical match | Cost per claim (USD) |
|---|---|---|---|
| Fable 5.2, direct | 98.7% [96.6, 99.5] | 99.7% [98.1, 99.9] | 0.014 |
| Fable 5.2, PAL | 99.0% [97.1, 99.7] | 99.3% [97.6, 99.8] | 0.040 |
| Opus 5.5, PAL | 98.3% [96.2, 99.3] | 98.0% [95.7, 99.1] | 0.015 |
| Opus 5.5, PAL, pass^3 on hard claims (n = 100) | 99.0% [94.6, 99.8] | 100.0% [96.3, 100.0] | |
| Sonnet 5.5, direct, default effort | 97.3% [94.8, 98.6] | 97.7% [95.3, 98.9] | 0.0044 |
| Sonnet 5.5, direct, low effort | 78.3% [73.3, 82.6] | 77.3% [72.3, 81.7] | 0.0041 |
| Sonnet 5.5, direct, medium effort | 73.3% [68.1, 78.0] | 72.7% [67.4, 77.4] | 0.0042 |
| Haiku 4.5, direct | 8.0% [5.4, 11.6] | 8.0% [5.4, 11.6] | 0.0006 |

Table 7.1: Agreement within Rs 1 with the reference answers on the 300-claim stratified test set (one run; Wilson 95% intervals). Keyword match: the specified-disease list matched as a literal word. Medical match: the list matched by cited ICD-10 disease group; this moves claims 00059, 00093, 00097, 00365 and 00597 to repudiation. pass^3 is the fraction of claims answered correctly in all three independent runs. Cost is the Message Batches API cost divided by 300. Excluding the 11 claims flagged after the run (keyword match, n = 289), Fable 5.2 scores 100.0% [98.7, 100.0] with both methods and Opus 5.5 PAL scores 99.0% [97.0, 99.7].

**G2 · report page 18, Figure 7.4 (replace bars)**
OLD: (bars) Fable 5.2, PAL 99.0%; Opus 5.5, PAL 98.3%; Opus 5.5, PAL, pass^3 on hard claims 99.0%; Both PAL, 11 keys excluded (post hoc) 100.0%; Sonnet 5.5, direct, low effort 78.3%; Sonnet 5.5, direct, medium effort 73.3%; Haiku 4.5, direct 8.0%
NEW: (bars, medical match, with Wilson intervals as error bars) Fable 5.2, direct 99.7%; Fable 5.2, PAL 99.3%; Opus 5.5, PAL 98.0%; Sonnet 5.5, direct, default effort 97.7%; Sonnet 5.5, direct, low effort 77.3%; Sonnet 5.5, direct, medium effort 72.7%; Haiku 4.5, direct 8.0%. Drop the "Both PAL, 11 keys excluded" bar: it is wrong for Opus 5.5 (99.0%). Drop the pass^3 bar: it is on a different denominator, and Table 7.1 keeps it.
OLD: Figure 7.4: Exact-match agreement with the engine reference on the 300-claim test set.
NEW: Figure 7.4: Agreement within Rs 1 with the reference answers on the 300-claim test set (medical match; Table 7.1 gives both matches).

**G3 · report page 18, section 7.2**
OLD: Reasoning effort mattered for Sonnet 5.5: direct answers fell to 73.3% at medium and 78.3% at low effort, where it used no thinking tokens. Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.
NEW: Reasoning effort mattered for Sonnet 5.5. At its default setting it answered 97.7% of claims correctly with direct answers. At low and medium effort it produced no thinking tokens and fell to 77.3% and 72.7% (keyword match: 78.3% and 73.3%). Both falls are significant (adjusted p < 0.001; McNemar, Benjamini–Hochberg over the seven effort comparisons). Low and medium effort do not differ after correction (31 against 17 discordant claims, adjusted p = 0.11; keyword match 0.07). Opus 5.5 did not change with effort (95.7% to 97.3%, all adjusted p > 0.3).
(H9 asked to footnote or cut the "Low effort did not switch thinking off" sentence. This NEW text drops it.)

**X7, E3 · report page 18, section 7.3** (this replaces the X7-only edit from the first merge)
OLD: Re-introducing each known silent bug into the code was caught 23 of 23 times, and all 1,952 tests pass.
NEW: Each of the 30 numbered silent failures (Section 7.7) is re-introduced into the code one at a time by a script, and the test suite catches all 30. All 3,432 tests pass.
(J may rename "silent failure". The 3,432 count predates the 7 tests added for bugs 22, 23, 25 and 27 (`tests/test_a1_runner_rows.py`, `test_a1_runner_unsent.py`, `test_scorecard_gaps.py`, `test_a3_v2_complete_arms.py`). The lead should restate the count after the next full run, and confirm 30/30 with a full `python scripts/verify_silent_bugs.py`; I checked only the 7 new entries.)

**E2 · report page 11, section 4.2**
OLD: Of the 214 health-policy PDFs located, 205 were distinct. Three travel policies were later removed, leaving 130 executable specifications, of which only 110 are standalone hospitalisation products.
NEW: Of the 214 health-policy PDFs located, 205 were distinct; the other 9 were byte-identical copies. The parser classifies each document by its content, and it classified 72 of the 205 as outside health indemnity: 17 fixed-benefit, 15 travel, 11 personal accident, 6 motor and 2 life covers, and 21 documents with no clear health or hospitalisation terms, 4 of them from a health insurer. Another 3 have no extractable text. The remaining 130 documents (69 policy wordings and 61 customer information sheets) give 130 executable specifications. Several products appear more than once, for example as a wording and its customer information sheet: the 130 carry 96 distinct product identifiers (UINs), and 7 carry none. Of the 130, 110 are standalone hospitalisation products. The rest are 8 add-ons, 3 narrow in-patient covers, 1 package policy and 8 that are not hospitalisation cover. This categorisation was made by a model and has not been checked by a person.

**E2 · report page 10, Table 4.1, row "Executable PolicySpecs"**
OLD: Executable PolicySpecs | 130 (110 standalone hospitalisation) | Structured policy records
NEW: Executable policy specifications | 130 from 130 documents (96 distinct UINs; 110 standalone hospitalisation) | Structured policy records

**E5 · report page 10, Table 4.1, row "Bill-reading benchmark"**
OLD: Bill-reading benchmark | 600 images, 200 letters | Bill and settlement-letter reading
NEW: Bill-reading benchmark | 200 synthetic claims, each as 3 images (600) with a settlement letter | Bill reading
ADD ROW: Claim-reader set | 200 synthetic claims with settlement letters (60 dev, 140 test) | Settlement-letter reading and wrongful-deduction detection
(RB's E6 adds the gate's 200-claim set to the same table. The lead should merge the rows.)

**E5 · report page 20, Table 7.3, row "Claim reader"**
OLD: 140 test claims:
NEW: 140 test claims of a separate 200-claim set (60 development):
(F4 owns the rest of this row.)

**E7, E9 · report page 19, section 7.5**
OLD: LLM checkers did worse: chain-of-verification flagged 25% to 37% of correct drafts, a Haiku judge flagged nothing, and a Gemini judge lowered accuracy by 27 and 29 points.
NEW: LLM checkers did worse. Chain-of-verification flagged 25% to 37% of correct drafts. A Claude Haiku 4.5 judge flagged none of the 100 Anthropic drafts and 1 of the 100 Google drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 27 points on Anthropic drafts and by 29 points on Google drafts.

**E7, E9 · report page 19, Table 7.2**
OLD: Judge: Claude Haiku | 47% | 47% | 100% | 0%
NEW: Judge: Claude Haiku 4.5, Anthropic drafts | 47% | 47% | 100% | 0%
OLD: Judge: Gemini, Anthropic drafts | 47% | 20% | 68% | 60%
NEW: Judge: Gemini 2.5 Flash-Lite, Anthropic drafts | 47% | 20% | 68% | 60%
ADD ROW: Judge: Gemini 2.5 Flash-Lite, Google drafts | 52% | 23% | 67% | 58%
OLD (caption, first sentence): Table 7.2: Checker comparison on 100 drafted claims.
NEW: Table 7.2: Checker comparison on 100 drafted claims. Anthropic drafts were written by Claude Haiku 4.5 and Google drafts by Gemini 2.5 Flash-Lite (OpenRouter, temperature 0, September 2026).
(Figure 7.6 needs the same added row. C2 owns the lead-with-miss-rate change.)

**X12 · report page 20, Table 7.3 (add a row after "Claim reader")**
NEW ROW: Wrongful-deduction detection | 140 synthetic test claims, 122 settlement letters: 115 of 116 wrongful deductions found and none flagged wrongly (0 of 434 correct deductions called unsupported); F1 0.996 [0.986, 1.000]

**A1, X3 · report page 21, section 8**
OLD: The synthetic reference comes from the same rule framework as the engine, so we test implementation agreement and not agreement with an insurer; the 40-claim hand check is only a small step away from that circularity.
NEW: The synthetic reference comes from the same rule framework as the engine, so these experiments measure implementation agreement. The 40-claim manual verification by the two authors uses the engine's stated rules, so it also checks the implementation of those rules. Neither measures agreement with an insurer.
(Overlaps H15. The lead should keep one version.)

**X3 · report page 21, Limitation 5**
OLD: 5. Hand checks used a single reader, so no inter-rater agreement exists.
NEW: 5. The manual verification of the engine covers 40 claims worked by the two authors, who also designed the rules it checks. No assessor outside the project took part.

**E10, H16 · report page 21, Limitation 6**
OLD: 6. Exact model identifiers, API versions and decoding settings are incomplete, and no user study has tested whether policyholders understand the explanations or decide better.
NEW: 6. The model snapshot returned by each API, and the effort level the newer Claude models used when none was sent, were not recorded (Table A.1 lists what was sent). No user study has tested whether policyholders understand the explanations or decide better.

## New evidence

| Path | What | Provenance (as stamped) | Cost |
|---|---|---|---|
| `results/review_b3_stats.json` | Per arm on v1 / v2_wait / v2_both: exact, Wilson CI, catastrophic, MAE, cost per claim. McNemar families: between models (50, pre-specified; reproduces `b3_analysis.json` p_BH and the 43 / 45 / 45 counts, or the script stops), within model across methods (31, post hoc), effort (7, post hoc). Top-arm errors with flags. | script `scripts/review_b3_stats.py`; git `458b9fce55cc` (marked dirty only because the result file was untracked at run time), branch `lead/ra`, 2026-11-28T01:43:43Z; no seed; inputs `keys_v2.json` 27cde50b2621498c, `b3_rescore_medical.json` 48c26eb05ec4c12d, `b3_analysis.json` 3eca487d0e3b1bc6, `b3_answer_key_audit.json` e16ad83f3acdfc27, rows main 74485d066241f6f1, hard_repeats df110c8251104d49, stress 54045bd3ec68feca, others d3d2b0da4691adc3, others_sonnet46 d5a501be46d785e9, reserve_fable52 aa7d0d58df2b0110, m2_low c86ead5c52711592, m3_high c7e48f4d98798e14, m3_medium 239b69d2c78df15d (copied read-only from `bima-sahayak/runs/lead_medmatch_b3/`, hashes equal to the stamp) | $0 |
| `results/review_award_lines.json` | 15,305 = 3,254 health + 11,441 life + 508 misc + 57 fire + 40 motor + 5 unknown; reproduces `award_dedup.json` | script `scripts/review_award_lines.py`; git `458b9fce55cc`, 2026-11-28T01:43:42Z; inputs `awards.jsonl` ec1a909cc828aad9, `awards_recent.jsonl` a305f9ac4b954fda, `award_dedup.json` b4df83f27a1502e5 | $0 |
| `reports/review/model_ids_table.md` | Table A.1: model ID as sent, transport, API version, temperature, thinking/effort, max_tokens, provenance per run (Fig 7.3, Table 7.2, ladder, holdout, Table 7.1), plus 7.6 components where recorded | read from result files and code | $0 |
| `tests/test_review_b3_stats.py` | 2 tests on hand-made rows (exact binomial McNemar p = 0.0625 for 5 v. 0; BH; Wilson; cost per claim) | passes; ruff clean | — |

**Full test-set grid (run 0, default effort; exact / 300, Wilson 95%, catastrophic, cost per claim USD), v1 | v2_wait:**

| Arm | v1 | v2_wait | Cat. v1 / v2_wait | $/claim |
|---|---|---|---|---|
| Fable 5.2 direct | 0.987 [0.966, 0.995] | 0.997 [0.981, 0.999] | 4 / 1 | 0.0136 |
| Fable 5.2 PAL | 0.990 [0.971, 0.997] | 0.993 [0.976, 0.998] | 3 / 2 | 0.0395 |
| Opus 5.5 direct | 0.953 [0.923, 0.972] | 0.957 [0.927, 0.975] | 9 / 8 | 0.0063 |
| Opus 5.5 CoT | 0.970 [0.944, 0.984] | 0.973 [0.948, 0.986] | 4 / 3 | 0.0173 |
| Opus 5.5 structured | 0.963 [0.935, 0.979] | 0.960 [0.931, 0.977] | 4 / 5 | 0.0149 |
| Opus 5.5 PAL | 0.983 [0.962, 0.993] | 0.980 [0.957, 0.991] | 2 / 3 | 0.0153 |
| Sonnet 5.5 direct | 0.973 [0.948, 0.986] | 0.977 [0.953, 0.989] | 6 / 5 | 0.0044 |
| Sonnet 5.5 CoT | 0.967 [0.940, 0.982] | 0.977 [0.953, 0.989] | 8 / 5 | 0.0091 |
| Sonnet 5.5 structured | 0.980 [0.957, 0.991] | 0.977 [0.953, 0.989] | 6 / 7 | 0.0082 |
| Sonnet 5.5 PAL | 0.923 [0.888, 0.948] | 0.927 [0.892, 0.951] | 13 / 12 | 0.0067 |
| Sonnet 4.6 direct | 0.787 [0.737, 0.829] | 0.797 [0.748, 0.838] | 30 / 27 | 0.0057 |
| Sonnet 4.6 CoT | 0.763 [0.712, 0.808] | 0.770 [0.719, 0.814] | 32 / 30 | 0.0116 |
| Sonnet 4.6 structured | 0.847 [0.801, 0.883] | 0.857 [0.813, 0.892] | 19 / 16 | 0.0078 |
| Sonnet 4.6 PAL | 0.730 [0.677, 0.777] | 0.740 [0.688, 0.786] | 50 / 47 | 0.0117 |
| Haiku 5.5 direct | 0.653 [0.598, 0.705] | 0.643 [0.588, 0.695] | 40 / 43 | 0.0004 |
| Haiku 5.5 CoT | 0.577 [0.520, 0.631] | 0.580 [0.524, 0.635] | 51 / 50 | 0.0007 |
| Haiku 5.5 structured | 0.767 [0.716, 0.811] | 0.750 [0.698, 0.796] | 37 / 42 | 0.0006 |
| Haiku 5.5 PAL | 0.613 [0.557, 0.667] | 0.610 [0.554, 0.664] | 52 / 54 | 0.0008 |
| Haiku 4.5 direct | 0.080 [0.054, 0.116] | 0.080 [0.054, 0.116] | 195 / 196 | 0.0006 |
| Haiku 4.5 CoT | 0.700 [0.646, 0.749] | 0.687 [0.632, 0.737] | 49 / 54 | 0.0025 |
| Haiku 4.5 structured | 0.170 [0.132, 0.217] | 0.167 [0.129, 0.213] | 180 / 183 | 0.0027 |
| Haiku 4.5 PAL | 0.717 [0.663, 0.765] | 0.700 [0.646, 0.749] | 46 / 51 | 0.0036 |

**Errors of the top arms (v2_wait), with flags** (`top_arm_errors`). Fable 5.2 direct: 00365 (calculus, ambulance). Fable 5.2 PAL: 00093, 00365 (both calculus and ambulance). Opus 5.5 PAL: 00059, 00093, 00365 (calculus) and 00011, 00026, 00214 (ambulance only). Sonnet 5.5 direct: 7 errors, 4 of them unflagged (00068, 00073, 00083, 00260). On v1, every error of Fable 5.2 (both methods) and of Opus 5.5 PAL falls on a flagged or ambulance claim.

**Outside the pre-specified families, for the viva only:** Fable 5.2 direct against Opus 5.5 PAL (v2_wait) has 5 against 0 discordant claims, exact p = 0.0625 unadjusted.

**Moved claims (X13).** B3 test, v2_wait: 00059, 00093, 00097, 00365, 00597, all to 0.00. v2_both adds 00003 (112,900.00 → 45,000.00), 00275 (87,484.90 → 45,000.00) and 00352 (130,540.50 → 22,500.00). Hard: 01247, 05148 (v2_wait); v2_both adds 02083. Dev: 00031; v2_both adds 00010. C3 kit: 00093 (v2_wait), 00003 (v2_both). A4: C098 (E5b). B7: none on v2_wait; 7 cases on v2_both (N-B7-7).

**E3: the 7 bugs added to `REVERTS` (28 Nov, `0cc01df`).** Descriptions are from `docs/EXPLAINED.md` §8. Before this change, 22, 23, 25 and 27 had no dedicated test. Their fixes sat inline in a script's `main()`, so I moved each into a named helper with the same behaviour and wrote a known-answer test first, each in its own commit. Each entry was checked by itself with a wrapper: import the harness, keep only the new labels, plant, run the selector, restore bytes. I did not run the full harness. Each selector passed before planting and after restoring, and `git status` was clean afterwards.

| # | File | Planted bug (the original defect) | Selector (fails with the bug) | Result |
|---|---|---|---|---|
| 22 | `scripts/run_a1_scaled.py` `append_rows` | rows held in memory, nothing written per cell | `tests/test_a1_runner_rows.py` (new, `86606e5`) | caught |
| 23 | `scripts/run_a1_scaled.py` `unsent_warning` | budget-stopped calls counted as 0, so they read as unparsed | `tests/test_a1_runner_unsent.py` (new, `a0c57d2`) | caught |
| 24 | `src/bima/scorecard/disclosures.py` `_pick_block` | an ambiguous-period block is used | `tests/test_scorecard_disclosures.py -k ambiguous` (existing) | caught |
| 25 | `scripts/build_scorecard.py` `not_published_gaps` | cashless gap says "not published by IRDAI or insurers" | `tests/test_scorecard_gaps.py -k cashless` (new, `e6a077d`) | caught |
| 26 | `scripts/dedupe_awards.py` `original` | missing stamp read as a fresh parse; output moved over the kept original | `tests/test_dedupe_awards.py -k missing_stamp` (existing) | caught |
| 27 | `scripts/analyse_a3_v2.py` `complete_prompted_arms` | an arm cut short by its budget counts as a result | `tests/test_a3_v2_complete_arms.py` (new, `2004f28`) | caught |
| 29 | `src/bima/parsing/wording_spec.py` `TRAVEL_TERMS` | backspace bytes in place of `\b` | `tests/test_no_control_bytes.py -k wording_spec` (existing) | caught |

7 of 7 caught; `REVERTS` now holds 30 entries. None of the 7 touches the settlement engine or the gate. The scorecard, A1-runner and A3-analysis refactors change no output: each helper is the removed inline code, moved as it was.

## Viva answers

**(1) What independent standard was the engine checked against?** None outside the project for adjudication: the reference answers are the engine's output, so its 100% holds by construction and the LLM scores measure agreement with our rule set (Section 3 calls this implementation agreement). Three checks do not come from the engine code. Both authors worked 40 claims by hand from the stated rules, and the engine agreed with their adjudicated answers on 40/40 with the medical match (39/40 with the keyword match, `results/b3_handcalc.json`). Every rule cites IRDAI text (18/18 exclusion codes; 145/146 list items plus the ambulance rule). The award comparison (A2) gives the only real-outcome evidence. The manual check is not a rubber stamp. It found one real reading disagreement (claim 00093), which changed how the engine matches disease lists.

**(2) Who did the hand check, and did they write engine code?** Both authors, independently, then adjudicated together: 40/40 figures agreed between them, and 4 of the 5 judgement notes were confirmed. Daksh wrote the engine. Every commit to `src/bima/engine` is from his account, and the record attributes no engine code to Amey. The sheet states the engine's rule order, so the check verifies the implementation of those rules. It does not show that the rules are right. Amey entered his answers from Daksh's claude.ai account (owner's statement, lead prompt L2), and no timings were recorded. For clause labels (C4) the two disagreed on 30 of 300 clauses (kappa 0.488 to 0.893), which shows the two label sets are not copies.

**(3) Did the LLM and the engine get different inputs?** They got the same facts in different forms. The engine read the typed policy specification and claim record. The LLM read a fixed text rendering of that record (`describe_policy`, `describe_claim`) plus the deduction order, with non-payable lines already marked. So Table 7.1 measures sheet reading, rule application and arithmetic, without extraction from policy wording. The 11 flagged claims are cases where the engine applied a rule that the sheet did not state (accident carve-out, 3) or left open to another reading ("calculus", 8). On the medical match, all remaining errors of Fable 5.2 fall on such claims.

**(4) Is Fable 5.2 the best configuration?** No test supports "best". Fable 5.2 and Opus 5.5 do not differ with PAL (3 against 1 discordant claims, adjusted p = 0.65 on the keyword match; 4 against 0, p = 0.14 on the medical match), and Fable's own PAL and direct answers differ on one claim. Fable 5.2 direct is ahead of Opus 5.5 direct (adjusted p < 0.001 on the medical match). Fable 5.2 costs $0.014 per claim direct and $0.040 with PAL, against $0.015 for Opus 5.5 PAL (`results/review_b3_stats.json`).

**(5) Is the 300-claim holdout the same as the test set?** No. The holdout (22 Oct, 9,000 API calls, six models) used the October generator with one fixed policy and seed 20261231. The test set (11 Nov) used the varied-policy generator, seed 20261111, stratified by difficulty, and its hashes were committed before any model call (`reports/holdout_design.md`, `reports/B3_design.md`).

## Terminology

| Old | New | Reason |
|---|---|---|
| single reader | two annotators (the authors), working independently, then adjudicated | X3: matches the record |
| hand check / worked by hand | manual verification; manually computed reference values | J standard term |
| answer keys | reference answers | J |
| generator wording defects | errors in the generated claim descriptions | J |
| best configuration | the named configuration with its interval | G2: no test supports "best" |
| exact match ... within Rs. 1 | agreement within Rs 1 | J |
| pass3 / pass^3 (undefined) | pass^3: the fraction of claims answered correctly in all three independent runs | E9 |
| Judge: Claude Haiku / Gemini | Claude Haiku 4.5 judge; Gemini 2.5 Flash-Lite judge | E9: exact model names |
| frozen keys v1 / v2_wait | keyword match / medical match (of the specified-disease list) | plain terms for the paper |

## Records

**HEADLINE_NUMBERS.md** (new rows, Track B / review section):
* `| N-RA-1 | **McNemar within model across methods (post hoc, 28 Nov review)**: 31 pairs, BH; significant 15 (v1), 14 (v2_wait), 14 (v2_both). Fable 5.2 PAL v. direct: discordant 0/1 (v1), 1/0 (v2_wait), p 1.0 | 300 claims | results/review_b3_stats.json → readings.*.within_model_methods | python scripts/review_b3_stats.py |`
* `| N-RA-2 | **Between models (pre-specified family) on v2_wait**: Fable 5.2 v. Opus 5.5 PAL +0.013 (4/0) p_BH 0.136; direct +0.040 p_BH 0.000626; Fable 5.2 v. Sonnet 5.5 direct +0.020 p_BH 0.0347 (v1 0.238). Full 50-pair tables for v1, v2_wait, v2_both | 300 | same → between_models | same |`
* `| N-RA-3 | **Effort, direct (post hoc family of 7, BH)**: Sonnet 5.5 low v. medium 31/16, p 0.041 raw, 0.072 BH (v1); 31/17, 0.061 / 0.106 (v2_wait); default v. low and v. medium p_BH < 1e-6; Opus 5.5 all p_BH ≥ 0.317; Haiku 5.5 default v. low p_BH 0.065 (v1) | 300 | same → effort_direct | same |`
* `| N-RA-4 | **Report correction:** Opus 5.5 PAL excluding the 11 flagged claims is 286/289 = 0.990 [0.970, 0.996], not 100%; Fable 5.2 289/289 both methods; Opus 5.5 reaches 1.000 only excluding flagged and ambulance claims (n 259) | 289 | results/b3_analysis.json → test_excl | — |`
* `| N-RA-5 | Awards: other lines 610 = misc 508, fire 57, motor 40, unknown 5 | 15,305 | results/review_award_lines.json | python scripts/review_award_lines.py |`

**PAPER_FACTS.md** §7, after the November paragraph: "Anthropic transport: `https://api.anthropic.com/v1`, `anthropic-version: 2023-06-01` (both clients). The model string the API returned is not stored for any run. Per-run model IDs, temperature, effort and max_tokens: `reports/review/model_ids_table.md`. Three stamped B3 commits (`3c730646c9a7`, `f5f01a4bbe39`, `a9f34a9ab98d`) are not in the object store; rows are checked by SHA-256."

**LIMITATIONS.md**: replace "model identifiers, API versions and decoding settings incomplete" with the NEW Limitation 6 text above. Limitation 5 as above.

**PROGRESS.md**: last green on main `2347b72`: 3,432 passed (lead's run); 23/23 bug reverts.

**HEADLINE_NUMBERS.md** (added for E2, E3, E5):
* `| N-RA-6 | Health PDFs: 214 on disk → 205 distinct (9 byte copies) → 130 parsed (69 wordings, 61 CIS) + 72 not health indemnity by content (fixed-benefit 17, travel 15, PA 11, motor 6, life 2, unclear 21) + 3 no text; the 130 carry 96 distinct UINs (7 none) | 205 | results/v1_step1_parse.json → summary; results/spec_product_lines.json | python scripts/parse_health_wordings.py |`
* `| N-RA-7 | Silent bugs numbered 30, all in the revert harness (28 Nov, lead/ra 0cc01df): the 7 new entries (22–27, 29) each caught by their selector, checked one by one; 30/30 to be confirmed by a full python scripts/verify_silent_bugs.py on main (supersedes G8b's 23/23) | 30 | scripts/verify_silent_bugs.py; docs/EXPLAINED.md §8 | python scripts/verify_silent_bugs.py |`
* `| N-RA-8 | Two 200-claim letter sets: B7 (seed 20261120; 600 images, 200 letters, 113 clean v1 letters) and A4 (seed 20261112; 60 dev / 140 test; 18 test claims repudiated by the reference, 122 with an amount owed) | 200 + 200 | results/b7_benchmark.json; results/a4_claims_eval_text_medical.json | — |`

**REPORT_FOR_REVIEW.md**: point E10 at `reports/review/model_ids_table.md`, and A4 at the N-RA-4 correction.

## Blocked

1. **Independence of the second annotator (A3, strongest for the viva).** Amey's C3 and C4 answers were entered from Daksh's claude.ai account (L2). A short signed statement from Amey, or his confirmation from his own account, would let the paper call the two checks independent without qualification. Better still, a non-author could work 10 to 20 C3 sheets, which also helps A1.
2. **C3 claim 00003.** RUN_NEXT says to treat 45,000.00 as confirmed. `results/b3_handcalc.json` still records 39/40 on v2_both, pending. Once the lead records it, v2_both becomes 40/40 and the paper sentence can say "40 of 40 with either medical reading".
3. **An external standard for A1.** Insurer-settled claims, or IRDAI worked examples with stated answers, would allow a non-circular check. This needs data the project does not have. A2 (another agent) covers the awards.
4. **Fable 5.2 CoT and structured (O1a)**: paid; belongs to the paid-runs agent.
5. **Bugs 22 to 27 and 29 in the revert harness (E3): closed 28 Nov** (`0cc01df`; 7 of 7 caught). For the lead: one full `python scripts/verify_silent_bugs.py` on main to record 30/30, and a full suite run for the new test count.
6. **The 4 Care Health documents classified "unclear" (E2).** Extra Care CIS, Instant Care CIS and wording, and Special Care CIS may be health indemnity products the content classifier missed. A person should check them before the paper says the 72 are all outside health indemnity; the NEW text avoids saying so.
