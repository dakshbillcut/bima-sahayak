# PROGRESS

Running log for both tracks. Each track writes **only under its own heading**.
Keep this current enough that a fresh session can resume from it alone.

---

## Lead (one agent from 27 Nov 2026, `AGENT_LEAD_PROMPT.md`)

The lead owns `main` in `Desktop/bima-sahayak`. Subagents work in worktrees `Desktop/bima-lead-<name>` on branches `lead/<name>`; the lead reviews, merges and pushes. The Track A and Track B sections below are history.

### Status

| | |
|---|---|
| Last green commit | `bafadac` on `lead/records` (rebased on `lead/integ` `126212d`, 28 Nov): 3,043 passed, 35 skipped, exit 0 (web/dist rebuilt first); ruff clean; 23/23 bug reverts (`scripts/verify_silent_bugs.py`). Earlier: `4aca1ab` (28 Nov): 2,443 passed, 35 skipped on the integration run; ruff clean; 23/23 bug reverts. Before each merge check, rebuild `web/dist` (`cd web && npm run build`): a stale build failed the A7 smoke test once |
| Merged (27–28 Nov) | `lead/research` (B2 report; Sonnet/Opus arms, approved by the owner; B9 public, research use only, Aadhaar- and PAN-shaped numbers masked) · `lead/handchecks` (C1, C2, C3 with two people, C7, letter faults, L8a) · `lead/library` (L6 on the 110, eligibility facts, Care Heart) · `lead/engine` (L8b–e, ambulance rule, frozen keys flagged, L9 not settled) · `lead/a7` (ULIP true cost) · `lead/claims` (Flash-Lite default reader, word-join fixes, generator v2). Worktrees removed, run outputs copied into `runs/`, remote branches deleted |
| Consolidation (2.1) | `origin/main` pulled. Record-page hand-check CSVs committed (`0b2dc0f`); they replace the hub set of `387f786`. `slice/A1-advisor` merged (`d42b0ce`). The A7 WIP was cherry-picked to `lead/a7` and the `bima-A7` worktree removed (`trackA/a7-ulip` is on origin). `.gitignore` fixed. Caps `B2_frontier_arms` $40 and `A1_voice_adapt` $20 added (L10, L11). Waiting: Track B's `HANDOVER_TRACKB.md` (not pushed yet); then the `bima-trackB` worktree comes out and the merged remote branches are deleted |
| Merged (28 Nov, on `lead/integ`) | `lead/a1-advisor` (A1 steps 2–3, `d169e41`) · `lead/data` (B4 crawl and coverage, L7 scorecard, B5 premiums) · `lead/f1` (F1 everywhere, items 1–4) · `lead/paper` (model cards, `docs/prompts/`, figure CSVs, spend reconciliation, parking lot) · `lead/product` (pre-auth on My policy, procedure picker, ICU-only bills, co-pay misreads, voice ledger, smoke-test hang) · `lead/a6` (My policies) · `lead/appeal-ui` (A5 PDF fonts, claim number, model estimates, BM25 kept, fact-lock F1) · `lead/b6` (C4 two annotators, B6 per 2.4) · `lead/voice` (section 3, `b708d0e`) |
| Merged (28 Nov, later, on `lead/integ`) | `lead/a1fix` (`cd25b11`, A1 step-5 fixes and the v2 test) · `lead/a1-scen` (`185357b`) · `lead/a1-v3sets` (`151dfce`) · `lead/a1-sex` (`c10b726`) · `lead/a1rec` (`d69d72b`) · `lead/tagfix` (`f21d0bb`) · `lead/c3rec` (`c3d1ae2`) · `lead/b6adj` (`c3afbef`); then the A1 v3 result (`395fb73`). See "28 Nov (later)" below |
| Running streams (28 Nov, B10) | `lead/records` (this refresh). Merged since the line above: `lead/a1-evals` (`11518e6`, A1 step 5), `lead/a8` (`d1793cf`, A8 part 1). Integration worktree: `bima-lead-integ` |

### 28 Nov: lead summary after the merges (B10 and 2.8 records, `lead/records`)

**Merged since 27 Nov** (merge commits on `lead/integ`, oldest first): `d42b0ce` slice/A1-advisor (explainer, voice, advisor design) · `9575ea6` lead/research (B2 report; Sonnet 5.5 and Opus 5.5 arms on A3 v3, L10; B9 private upload) · `f8eb195` lead/handchecks (C1, C2, C3 two people, C7, the two letter faults, L8(a) Haiku 5.5) · `5b7252b` lead/library (L6 on the 110, eligibility facts, Care Heart) · `b4dfee0` lead/engine (L8(b)–(e), ambulance rule, frozen keys flagged, L9 not settled) · `cc664ff` lead/a7 (ULIP true cost) · `a9b0649` lead/claims (Flash-Lite default reader, word-join fixes, generator v2) · `331960f` lead/research (B9 public, ID-shaped strings masked, research use only) · `d169e41` lead/a1-advisor (steps 2–3) · `0878ce6` lead/data · `ab016a4` lead/f1 · `52a362b` lead/paper · `eb2d9a2` lead/product · `e1c10da` lead/a6 · `5f1a0f6` lead/appeal-ui · `c1ae786` lead/b6 · `b708d0e` lead/voice · `11518e6` lead/a1-evals · `d1793cf` lead/a8 (part 1).

**This refresh (`lead/records`, rebased on `lead/integ` at `126212d`):** HEADLINE (header, Track A November rows, G6b, G8b, superseded marks; voice placeholders filled from N-V-1..6), PAPER_FACTS (refreshed; two merge-damaged tables repaired; new §20c for Track A), LIMITATIONS (kits done by hand by the two authors; L9 with the 2020 guideline supplied; voice), PERMISSIONS (corpus public), the B6 and voice model cards, the working paper (now the project's paper; `docs/paper/track_b_paper.html` keeps its name because reports link to it), parking-lot item 6 (MODELS.md B1, retrieval docstring), TASKS, and REPORT_FOR_REVIEW (A5, A3, A1 entries and the combined report with the F1 table).

**Headline numbers as of this refresh** (all in `reports/HEADLINE_NUMBERS.md`): library 130 parsed / 110 standalone (V1-1c); A3 v3 best prompted arm 3-shot Opus 5.5 0.793, every fine-tuned encoder below it after BH (N-A3-8, N-A3-9); hand checks C2 30/30, C3 40/40 for each person, C4 kappa 0.49–0.89, C7 16/30 fine (N-C2-1, N-C3-1b, N-C4-1, N-C7-1); B6 on human labels owner macro-F1 0.359, no threshold supported (N-B6-8, N-B6-12); voice: Sarvam + normaliser 28/30 stays the product path, adapted whisper-medium 27/30 (N-V-1, N-V-2); A1 step 5: neither orchestrator passes, the template stays the default (N-A1-1), the lock on natural replies F1 0.280 (N-A1-12); spend $315.27 all time after the last paid runs (S5; $298.39 at the 18:30 UTC snapshot, S4).

**Open items** (the owner's are in REPORT_FOR_REVIEW, combined report item 8):

1. *Done 28 Nov:* A1 step 5 merged (`11518e6`, N-A1-1..15); every A1 placeholder filled; `scripts/spend_reconciliation.py` re-run (S5, $315.27); paper rebuilt.
2. *Done 28 Nov (S1):* clean unpack of `dist/bima-laptop.zip` in a fresh venv with only the demo requirements; two crashes fixed with tests (doctor: httpx; appeal letter: pymupdf); zip 432 files, sha256 `64ae81e1...` (built at `09e4c8d`). The final tag remains. (Was: A8 part 2: clean-unpack check and the final tag.)
3. *Done 28 Nov (later; see below):* C3/C4 adjudication by the owner and Amey (30 clauses; 5 C3 judgement notes). Then run `python scripts/run_b6_human_eval.py` on the adjudicated gold and replace the interim-gold rows (N-C4-3, N-B6-8..12).
4. *Done 28 Nov (S1):* A3 market flags restated on the 110: 16 / 110 (24 flags) v. 18 / 123 (27) (`results/a3_market_flags_110.json`); the screen still uses the 123. *(Was: A3 market flags still compare against the 123 in-patient specs, not the 110 of L6 (HEADLINE N-A3T-1; `tests/test_terms_market.py` pins 123).)*
5. *Done 28 Nov (S1):* the 2020 guideline line written into REGULATORY_FINDINGS §5 and A0b §5 (no 'proportionate' in 194/07/2020; CIS row p. 44, definition item 39 p. 107 quoted). *(Was: `docs/REGULATORY_FINDINGS.md` §5 and `reports/A0b_engine_rules.md` (L9) still say only the 2016 guideline is on disk. The 2020 one is supplied and `PFG_2020_NOTE.md` finds no rule, so the decision (range kept) stands; the text needs a line.)*
6. *Done (lead, 28 Nov):* the retrain's run records are at `bima-sahayak/runs/b6_b6_model_v2/`, the voice adapters at `bima-sahayak/models/voice_adapt/{encdec,dec}`, and `bima-trackB` was moved into `bima-sahayak` (`models/a3_v3`, `models/b6`, `runs/trackB_*`) and removed; the model cards give the new paths.
7. *Done:* N-A1V-2 (scratch re-score) is superseded by N-A1-15, the official re-score with the same 28/30 and 24/30.
8. *Done 28 Nov (S1):* letters v2 re-priced with the medical match beside the locked file (`letters_v2_medical.json`); F1 restored (N-B7-8). (Was: B7 letters v2 must be re-priced before any new end-to-end B7 score.)
9. *Done 28 Nov (later; v2 then v3, see below; the model still fails, now on P6, P8, P9):* A1's model path: the obvious prompt fix for P5 (summarise the fit report when the profile is complete) needs fresh dialogues, because the step-5 set is now spent (`reports/A1_advisor.md` §3).

### 28 Nov (later): A1 fixes and the v3 test, C3/C4 adjudication, B6 on the adjudicated gold (`lead/records`)

Commits on `lead/integ` after `109f2ee` (`git log --oneline 109f2ee..395fb73`). Synthetic data throughout for A1 and C3.

* **Merged.** `lead/a1-scen` (`185357b`: typed-scenario route, `e2af031`; orchestrator rule 8, `dcefdc6`), `lead/a1-v3sets` (`151dfce`: v3 sets and pre-registration `f70b33c`, runner `9ec293a`), `lead/a1-sex` (`c10b726`: sex from the user's words, tests `63abd5b` `6e680aa`, code `7decf41`), regenerated `7380668`; `lead/a1rec` (`d69d72b`: `af193b3`, A1_advisor 6.6 and LIMITATIONS advisor items 7, 10-12, 14); `lead/tagfix` (`f21d0bb`), `lead/c3rec` (`c3d1ae2`), `lead/b6adj` (`c3afbef`); ruff fix `a817c18`.
* **A1 v3 amendment A** (`48f892a`, before any v3 call): on the 75 complete typed scenarios a reply that states the engine's figure also counts for P7; nothing else changed.
* **Ledger incremental read** (`6e2f3a9`): the ledger reads only the lines appended since its last read (a rewritten or truncated file is read again); each lock hold ~0.2 s → ~0.05 s on the 66k-event ledger. This fixes the starvation that made parallel paid runs time out on the 60 s lock (one v3 dialogue turn fell back to the template before the fix).
* **Scorer crash fix** (`e70c711`, `62c398f`): `evalkit.slot_accuracy` (strict) sorted (age, sex) pairs with an unset sex beside a set one; found when v3 scoring started, before any metric was computed; a sort key with the same multiset comparison. `runprov.write_json` writes LF.
* **A1 v3 result** (`395fb73`, `results/a1_v3_eval.json`, `reports/A1_advisor.md` 6.7; HEADLINE N-A1-21..27): Haiku 5.5 passes P1-P5, P7, P10 (slots 182/184 = 0.989, task success 48/50, report described 50/50, scenario restated 587/600 = 0.978, fallback 1/1,699) and **fails P6 (field + Hindi 392/750 = 0.523), P8 (abstention F1 0.444, P 0.289, R 0.953; TP 143, FP 351, FN 7) and P9 (447/500 = 0.894)**, so the template stays the default and the model is opt-in. The template's P6 fell too (0.740 step 5 → 0.432), and the post hoc audit (`reports/A1_advisor.md` 6.8) found the cause is the explainer's keyword router (it reaches the field for 109 of 250 v3 wordings; 108/109 and 327/327 right when it does), not the gold (6 of 142 template and 15 of 358 Haiku wrong rows). The explainer samples were restarted with more worker threads after the ledger fix (concurrency only). $1.303 on `A1_advisor` (dialogues $0.282, explainer $1.021).
* **Typed bill is the total** (owner decision, 28 Nov; `lead/bill`): `run_scenario(bill_total)` takes room = days × rate (given, or the entitlement / ₹5,000, said to be assumed), the rest is treatment; room ≥ bill is asked with no figure. Reply: "₹X total, of which ₹Y room" (EN/HI). `/api/assistant/scenario` takes `bill_total` (`procedure_cost` kept); form relabelled "Total bill, room included"; rule 8 updated; fixtures, contract and prompts regenerated. **Amendment B** (`reports/A1_v3_prereg.md` §5b, recorded after the v3 score `395fb73`): all 75 complete items' engine figures change, 1 becomes an ask (`data/benchmarks/a1_v3/a1_scenario_engine_amendment_b.json`). Template post hoc (`results/a1_v3_amendment_b.json`): 46/75 state the engine figure with the room figure allowed (0/75 strict), 56/75 correct under amendment A as before. Haiku not re-scored; the v3 decision is unchanged. $0.
* **Medical match** (owner decision, 28 Nov; `lead/medmatch`): waiting-period lists and sub-limits are matched by a fixed, cited ICD-10 table (`src/bima/engine/disease_synonyms.py`; 34 groups, 81 terms, each checked against the WHO ICD-10 2019 browser; 16 left out with reasons; the literal keyword still matches). B3/B7 re-keyed in `keys_v2.json` (locked v1 keys untouched, reproduce every committed number): B3 test 5 claims on the waiting period (00059, 00093, 00097, 00365, 00597), 8 with sub-limits; dev 2, hard 3, B7 7. B3 test exact, v1 / waiting-period re-keyed / both: Fable 5.2 direct 0.987 / 0.997 / 0.987, Opus 5.5 PAL 0.983 / 0.980 / 0.970 (the 'both' reading penalises models that followed the sheet's keyword sub-limit wording; N-B3-11..13). B7: payable exact +1 to +4 per arm, deduction F1 -0.006 until letters v2 are re-priced (N-B7-7). C3: 40/40 (waiting period), 39/40 with sub-limits (00003 -> 45,000.00, for the owner and Amey to confirm; N-C3-1d). A4 reference calculator on the medical match (reads the published table, own matcher): E5b 140/140, wrongful 115/116, F1 230/231 = 0.996; C098 repudiated by both. Real library: 179 of 26,000 policy-claim pairs newly repudiated, all cholelithiasis. $0.
* **v3 beside-readings** (`results/a1_v3_beside.json`): members right however the sex is stated (Haiku: relation 54/56, grammar 7/7, explicit 17/17, not stated 25/25); on the 75 complete scenarios the engine figure is stated by 136/225 Haiku and 47/75 template replies (the rest ask).
* **C4 adjudication imported** (`031223a`): Daksh and Amey settled 34 of the 36 disputed labels on 30 clauses; 2 left blank on purpose stay out of the gold for that flag (N-C4-6). Test positives now ambiguous 7, discretionary 7, undefined term 22, hidden limitation 7 (186 clauses, N-C4-3b).
* **B6 re-run on the adjudicated gold** (`61953c8`, `d1dcc5a`, `2b1b78f`, `78c0cd4`; `results/b6_gold_scores.json`): retrained classifier on the human test set macro-F1 **0.347** [0.229, 0.435], micro **0.346** [0.258, 0.426] (N-B6-8b); Claude pre-labels 0.384, Sonnet 5.5 zero-shot 0.393 (no new spend), Gemini 0.288 (N-B6-11b); thresholds by grouped CV: **no flag supported** (N-B6-12b), so A3 is unchanged (every flag "possible", N-A3T-2).
* **Insurer tag fix** (`33c344b`, `8de0183`): a clause's insurer tag now comes from its own document; the sampler had taken `insurers[0]` of the text's sorted insurer set, so 2 gold clauses read `aditya_birla_health` for Niva Bupa. Display only: same ids, splits, strata and labels.
* **Guideline copy** (`945ae31`): the C4 guideline in `tools/handchecks/c4.json` is rebuilt from `docs/TERM_LABELS.md` (it had "(none yet)" under Changes) and a test keeps them equal.
* **C3 adjudicated** (`c4b0ec5`, `2a006ef`, `7ae35a6`): 4 confirm, 1 differ (`B3-20261111-00093`: the waiting-period list read as covering cholelithiasis, repudiated, 0.00 v. the engine's 119,760.00). Engine v. the adjudicated answer **39/40** [0.871, 0.996]; **36/36** [0.904, 1.0] without the 4 ambulance-rule claims (N-C3-1c). Finding (`b03c0d4`, `b9e79e3`; `results/b3_waitlist_medical_impact.json`): with the waiting-period list matched medically instead of by keyword, B3 test keys would move on 5/300 (dev 1/60, hard 2/100, B7 0/200), all already carrying the `calculus` audit flag; **not applied**, owner decision (N-C3-2).
* **Spend:** all time **$317.74** (reconciliation re-run on `lead/integ` `b6b8d31`, `reports/SPEND_RECONCILIATION.md`): $18.00 before the ledger + $269.71 billed + $30.00 estimate + $0.04 open reservations; +$2.47 since S5 ($315.27): `A1_advisor` +$2.44 in the ledger ($17.13 → $19.58; the A1 v2 and v3 runs, whose runners record $0.97 and $1.30) and $0.04 open reservations. `A1_advisor` $19.58 settled + $0.04 reserved of $40.

**Open after this:** the A1 v4 follow-ups (TASKS); Amey to check the one rule (disease keywords mean the disease), which decides 00093 and 00003; rewriting pushed history to drop the Claude trailers (owner: after the final report). The typed-bill and medical-match decisions are built (above), and the v3 audit is done (A1_advisor 6.8).

### 28 Nov owner answers (final assembly, `lead/final`)

The owner answered section 6 of the review response and the lead's questions (`OWNER_ANSWERS_28NOV.md`; key sets split
by section, 28 Nov). Agents applied them in worktrees and were merged into `lead/integ` (`3acb0be`): **AV3** (wording
order as the engine's default for every policy; keys_v3 for B3 and B7, 18/5/20/5 moved, = RD's sensitivity; every
stored run re-scored on v3 at $0; gate ICU-head defect found and fixed, silent-bug entry 31), **AREG** (June 2020
circular held and quoted with pages; engine warnings cite clauses 4, 6, 7; ICU-stay carve-out field; parser reads
spared heads from 20 wordings; A3 on the 110 16 → 18; demo claim Rs 1,38,400 → Rs 1,40,000), **AMISC** (hand-check
wording and the independence statement; A2 awards single-annotator, a coding agent; Fable 5.2 structured "not run (no
API credit)"; LLM latency not measured, pilot medians quoted; title, Figure 1.1, AI statement, references [26] to [28]
checked against arXiv; A3 market on the 110, `3f2704e`), **AFIG** (`scripts/make_report_figures.py`, 12 figures,
Indian grouping), **AHF** (datasheet, Hub `484d3b4`, robots.txt 404, Ethics), **RENC** (InLegalBERT 0.283, legal-bert
0.264, ModernBERT-large 0.347 macro-F1 on the B6 human test; $0; weights deleted).

The final assembler (`lead/final`): applied the **owner's split** (Section 7.2 model accuracy and C3 lead with v2_wait,
v3 beside with the 282-unmoved figure; engine, gate, A2/A4/A6, Section 7.5 and the product on v3; v1 and the other
readings in Table A.4), **Indian number format** in all new paper text, the records rows of all six files (HEADLINE
section "Owner answers of 28 Nov 2026 applied"; PAPER_FACTS §20e; LIMITATIONS Track A 19 to 21, Track B 36 and
updates), redrew Figures 7.4 (v2_wait bars, v3 markers) and 5.2 (wording order) with a new `--beside` /
`--stage-keys` option (Figure 7.5 unchanged: the v3 gate study gives the same counts), and updated
`reports/REPORT_REVIEW_RESPONSE.md` §1 to §6. Paid spend in the review round stays $10.38. Then, after `OWNER_NOTE_HANDCHECKS.md` and RSLM's
merge, the response file's §1 to §6 were finished (owner's split in every model-accuracy and C3 edit, AV3-1 to AV3-17
adapted, AREG, AMISC, RENC and RSLM edits, Indian grouping, reference [1] deleted and citations renumbered, P102 to
P106 added, every OLD string re-checked), Figure 7.6 redrawn on the v3 re-score, and the owner's decisions recorded
(clause 7 not applied; N3 as released; no statement from Amey needed). Open: [TESTS], [TAG] (v1.2), [REVERTS] (31
entries), [PHI] (Phi-3.5 PAL), [B7V3] (B7 letters re-priced in the wording order), and the Insurance Products
Regulations 2024 and Health MC annexure (not supplied).

### 28 Nov: examiner review (`reports/REPORT_REVIEW_RESPONSE.md`, `lead/assemble`)

The examiner's findings (A1 to J) and the owner's addendum (O1a to O1c, X1 to X14) were answered by review agents in
worktrees and merged into `lead/integ`: S1 (RUN_NEXT item 1), RA (A1, A3, A4, E1 to E10, G1 to G3, X3, X6 to X10,
X12, X13), RAW (A2), RB (B1 to B4, E6, X1, H6, H10, gate fixes P2/P2b, gate v2), RC (C1 to C4, O1b, X14, H4, H7 to
H9), RD (D1 to D5), RF (F1 to F9, H1 to H3, H5, H11 to H16, I1 to I5, X2, X4, X5, X11, 1c text), RJ (section J),
RP (O1a, G2; paid). RSLM and RENC (addendum §1c items 1 and 2) are still running; their places are marked
**[RSLM result]** and **[RENC result]**. The assembler merged the eleven files into one response (88-row log, 101
paper-edit blocks of which 36 merge two or more agents, viva sheet, terminology table, blocked items) and applied
the records rows (HEADLINE "Examiner review" section and G9 to G13, N-B3-14 to N-B3-21, N-B7-8, N-C3-1e; PAPER_FACTS
§7, §9, §12, §19, §20d; LIMITATIONS Track A 15 to 18, Track B 29 to 35, P2, P2b, P3, P3b; TASKS; REPORT_FOR_REVIEW).

* **New results ($10.38 paid, R_review; the rest local):** Fable 5.2 chain-of-thought 0.983 v1 / 0.993 v2_wait
  (N-B3-14); grid and McNemar families (N-B3-15 to N-B3-17, N-RA-1 to N-RA-3); cost and engine time per claim
  (N-B3-18 to N-B3-21; engine 0.082 ms); award sample 11/80 recomputable, engine = insurer 5/11 (A2-awards); gate
  structural errors and the P2/P2b fixes (G9 to G13; v1 false alarms 0/7,220); top-up order and differential billing
  in the engine (N-RD-1 to N-RD-5, E2a, E2b; no stored key moved); C3 00003 confirmed, 40/40 on both medical readings
  (N-C3-1e); B7 letters re-priced (N-B7-8); A3 flags on the 110; laptop zip clean unpack (N-A8-1).
* **Report errors found:** Opus 5.5 PAL without the 11 flagged claims is 99.0%, not 100% (N-RA-4); "+50% and
  above" caught is 161/176 and 171/176, not all (G2); the demo uses BM25, not RRF (F1); single reader → two
  annotators (X3); the stage order has no TPA source (D1).
* **Test count and bug reverts:** RA reported the lead's run on main `2347b72` as 3,432 passed with 23/23 bug
  reverts; 7 tests and 7 revert entries were added since. The lead restates both after the final suite and one full
  `python scripts/verify_silent_bugs.py` ("[TESTS]" and "[lead: confirm after the final harness run]" in the
  paper text).
* **Open after this** *(superseded by the "28 Nov owner answers" entry above)*: owner items in REPORT_REVIEW_RESPONSE section 6 (the one rule; API
  credit for the Fable 5.2 structured arm and the latency sub-run; pages 1 to 6; title; figure sources; Fig 1.1
  sources; repository availability; datasheet wording; three references; circular 151/06/2020; wording-order
  decision; the 4 Care "unclear" documents); RSLM and RENC results; the lead's final suite and harness run.

### RUNNING jobs

- 28 Nov: none. `lead/a1-evals` finished ($16.87 on `A1_advisor`); the GPU jobs (`lead/voice` LoRA, `lead/b6` retrain) are finished and merged. *(Was: GPU `lead/voice` and possibly `lead/b6`, sharing `GPU_LOCK.txt`.)*

### Differences between the lead prompt and the repository (27 Nov)

- `HANDOVER_TRACKB.md` is not on `origin/main` yet. *(Superseded 28 Nov: the lead wrote it on 27 Nov, `e5aaf53`, because Track B did not; every queue item it lists is merged or in the open items above.)*
- 28 Nov (B10): the lead prompt's section 5 expected C1 F1 "about 0.91 / 0.83 / 0.62"; from today's counts they are 0.888 / 0.831 / 0.607 (N-R6-10; the expectation came from the superseded hub P/R). Its A4 counts 122 / 123 are the 11 Nov run; after the Excl02 re-run they are 116 / 117, F1 0.996 either way (E5-F1). L6 asks for every coverage figure on the 110; the A3 market comparison still uses the 123 in-patient specs (N-A3T-1). HEADLINE G8 said 20 / 20 bugs; the revert table has 23 (G8b).
- `387f786` (26 Nov) imported the hand checks from Track B's hub, which holds a different answer set from the record page. Against the record: C1 differs on 19/161 items, C3 on 1/40, C4 on 48/300 flag sets and C7 on 7/45; C2 matches on 30/30.
- `bima-sahayak/.env` had only the Sarvam key. The other API keys were copied from the data checkout's `.env`. The owner's new `HF_TOKEN` (account `dakshchpra12`) and `BIMA_SPEND_LEDGER` (the shared ledger) were added. No secret is in git.
- The rendered-page smoke test failed while a normal Chrome window was open, because headless Chrome handed the request to the running browser. Fixed with a throwaway profile (`d9089f0`).

---

## Track A

### Status

| | |
|---|---|
| Current task | **November queue (owner's order of 16 Nov).** A0, A2, A4, A5 done; A3 built (provisional threshold); A1 next, then A6, A7, A8. One Track A session, in `Desktop/bima-sahayak` only. See "16 November" at the end of this Track A section |
| Last green commit on `main` | see `git log` (16 Nov); 1,372+ passed, 2 skipped; 22/22 bug reverts on the A5 merge |
| Branch | slice branches off `main`, one per task |
| Remote | **`https://github.com/dakshbillcut/bima-sahayak` — private, pushed** |
| Backup | `~/Desktop/bima-backup-20261014.bundle`, verified restorable |

### T0 done at `2cd3976`

**13–14 October 2026.** The repository had never been committed. It now has 11
commits on `main`, 4.8 MB of history, and a clean working tree.

What was done, in order:

1. **Checked before staging, not after.** `.env` confirmed ignored; a regex scan
   for `sk-or-v1-`, `sk-ant-`, `sk-proj-`, `AIza` over every staged and untracked
   file returned nothing; the largest candidate file was 15.8 MB and nothing
   approached the 50 MB limit. Total staged: 25.8 MB across 208 files.
2. **Renamed `master` → `main`.**
3. **Added to `.gitignore`:** `dist/`, `web/dist/`, `node_modules/`, `*.bundle`,
   and the Playwright caches T2 will create. The zips in `dist/` are build
   artefacts rebuilt by `scripts/make_bundle.py`; they do not belong in history.
4. **Added `.gitattributes`** (`* text=auto eol=lf`, `*.ps1 eol=crlf`). Two
   tracks working from separate worktrees on one Windows machine would otherwise
   see every touched file as fully rewritten, and merge on whitespace alone.
5. **Eleven logical commits**, not one: scaffolding, line endings, engine,
   eval/gate, parsers+models, tests, scripts, reports+results, prototype,
   docs+manifests, plan documents.
6. **`.env.example` extended** with `SARVAM_API_KEY`, `GEMINI_API_KEY` and
   `BIMA_MODE=offline`, all empty.
7. **`docs/BUILD_PLAN.md`** and **`docs/TRACK_B_KICKOFF.md`** committed, so both
   tracks read the same plan from the repository rather than from a chat message.
8. **`docs/PERMISSIONS.md`** written — see the decision note below.

### Decisions made on my own (T0)

| Decision | Reason |
|---|---|
| `data/processed/` stays out of git (447 MB, already in `.gitignore`) | Regenerable from `data/raw`. Consequence: `tests/test_locked_splits.py` and three other data-dependent tests **skip** on a fresh clone rather than fail. `dist/bima-handoff.zip` carries the entailment splits for anyone who needs them. Flagging because it means a clone is not byte-identical to this machine |
| Kept `data/manifests/insurer_docs_wayback.csv` (15.8 MB) in history | It is the provenance record of what was retrieved and when. Re-crawling the Wayback Machine would not reproduce it exactly. Under the 50 MB limit |
| Used the git identity already configured in the repo (`dakshdoesnotrox` / `dc163@snu.edu.in`) | It was already set; the plan permits the owner's details for authorship. Say if you want a neutral identity instead and I will rewrite the authorship |
| Committed the original `AGENT_A_PROMPT.md` / `AGENT_B_PROMPT.md` at the root as well as the `docs/` copies | Duplicating two markdown files is cheaper than losing the verbatim originals |
| `docs/PERMISSIONS.md` records the professor's permission as **reported, not evidenced**, and states the corpus is **not cleared for release** | Decision D7 says the professor obtained permission. No written artefact exists yet, and permission to *use* is not permission to *redistribute* — a university cannot grant that over IRDAI's or an insurer's copyright. The file has a blank confirmation block for the owner to fill in. **This does not block any build work** |

### Disagreements between the plan and the repository

The plan says to record these (BUILD_PLAN §9). Found so far:

1. **"Nothing committed. About 190 changed paths."** — Correct that nothing was
   committed. The actual count was **208** paths (135 staged + 73 untracked).
2. **`gh` CLI is not installed and cannot be installed on this machine.**
   `winget install GitHub.cli` and a direct MSI download both fail at
   `objects.githubusercontent.com` (`0x80072eff`). `github.com` itself is
   reachable and `git ls-remote` against a public repo works, so the git
   transport is fine — only the release-asset CDN is blocked. **Consequence:**
   T0 step 4's `gh repo create` path is unavailable; the owner creates the repo
   in a browser and I add the remote and push.
3. **The repository was on branch `master`, not `main`.** Renamed.

### GitHub connected — 14 October

The owner signed in through Git Credential Manager; the repository was created
through the GitHub API (`gh` cannot be installed here, see disagreement 2) and
pushed.

```
repo       https://github.com/dakshbillcut/bima-sahayak
owner      dakshbillcut
private    true          <- verified via GET /repos/{owner}/{repo}
default    main
```

The token was read from Git Credential Manager for the one API call that
created the repository, and the temporary file holding it was wiped
immediately. It was never written to the repository, a log, or any file that is
tracked. Pushes from here on use the credential manager directly.

**Both tracks: push after every merge to `main`.** The Desktop bundle stays as a
second copy but is no longer the only one.

### Open questions for the owner

1. **Permissions.** The blank block in `docs/PERMISSIONS.md` §1 needs the
   professor's written confirmation, and specifically whether it covers
   *release* or only *use*. The paper's data-availability statement depends on
   it. Not blocking any build work.

### T2 done: the laptop demo

Tagged `v0.1-demo`. `dist/bima-laptop.zip` is 0.29 MB, unpacks on a machine
with no access to this tree, and runs offline: verified by
`scripts/verify_bundle.py`, which is the only check that answers "will this run
somewhere else".

Track B's offline models are copied in and wired (ec1423f): entailment, outcome
and BM25 all verify and run on CPU.

### Next

- V0 pre-admission estimate, then W2 pre-authorisation pack.

### November (plan of 11 November, `AGENT_A_PROMPT_NOV.md`)

**This section supersedes the status lines above it**, which stopped being
updated after T2. V0, W2, V1 steps 2 to 4 and the V2 core were built in
October; `FEATURES.md` has the verified state of every row.

**Queue:** A0 ✔, A2 ✔, A4 ✔, A5 ✔, A3 ✔ (provisional), A1 (step 1 of 5 on `main`), A6, A7, A8.

#### A0 done: engine fixes

- The engine reads `PolicySpec.exclusions` (`src/bima/engine/exclusions.py`).
  44 known-answer tests, all 18 IRDAI codes.
- MR4, MR5, MR9, MR13 added, each killing a planted mutant; thirteen relations.
  Ten of the thirteen have a mutant test (`tests/test_metamorphic.py`);
  MR2, MR8 and MR11 have none (corrected 18 Nov; `PARKING_LOT.md`).
- ICU branch under test; mixed ward-plus-ICU stays are a pinned limitation.
- **No headline number moved**: fixtures and 133/133 coverage scores
  regenerated and compared. Report: `reports/A0_engine_fixes.md`.

#### A2 done: "My policy" and the personalised estimate

- `bima.personal`: `PersonalPolicy` (every value carries its source), the
  schedule reader, and the estimate, which prices each skipped field both
  ways. `bima.bills.lines`: bill text to lines, reconciliation reported and
  never repaired. Six `/api/mypolicy` routes, the "My policy" screen, fixtures,
  contract, demo step.
- Evaluation: **30/30 synthetic users** exact against an independent
  calculator; the evaluation is itself tested to fail on four planted faults.
  `reports/A2_personal_estimate.md`.
- Found on the way: the wording's bonus accrual rate was being credited as
  bonus earned; specified-disease waiting periods are parsed without their
  list (74 of 74); "Nil" co-pay on a schedule must not cancel the wording's.
- Not done, said in the report: a person's hand check of the 30; real
  schedules; PDF upload in the laptop demo (pasted text works).

#### A4 done: claim understander and claim writer

- `bima.bills` (line reader, OCR reader with deskew), `bima.claims`
  (settlement letter reader, audit, claim pack), four `/api/claim` routes,
  the "My claim" screen, fixtures, contract, demo step.
- The claim form is Annexure 30 of the 2020 TPA Master Circular (retrieved
  11 Nov 2026 from irdai.gov.in), filled only from known data. No model
  writes any part of the pack.
- Evaluation, 200 synthetic claims, 60 dev / 140 test. Untuned first run:
  payout exact on 26 of 140. After eight fixes found on dev: 140 of 140,
  wrongful deductions found 122 of 123, none flagged wrongly. Both are in
  `reports/A4_claim_understander.md`, with why the second is not a first
  look and does not show generalisation.
- Engine: `ClaimInput.room_days` (additive; nothing moves).
- Found: the engine's default exempt heads leave investigations scalable,
  against IRDAI's 2020 norm. Unchanged, flagged in the audit, question 5.

#### Two Track A sessions (11 November, evening)

A second Claude session resumed from the same conversation and began A2 in
this same checkout; each overwrote one of the other's files once before we
noticed. Agreed between the sessions: this one keeps A2 then A4 in
`Desktop/bima-sahayak`; the other does A5 then A3 step 1 in the worktree
`Desktop/bima-trackA-a5` (branch `slice/A5-appeal`). Shared files get
add-only edits under each task's heading; whoever merges second rebases.
Nothing was lost: the overwritten file was the other session's first draft
of `personal/policy.py`, superseded by the one on `main`.

#### Disagreements between the November plan and the repository

1. **Feature 4.** The plan says V0 estimates "for a policy picked from the
   parsed library". `/api/estimate` takes a typed-in sum insured and room-cap
   percent and reads none of the 133 specs. A2 connects the library.
2. **Feature 7.** The plan lists what V2 is missing; two more gaps: the two
   appeal endpoints are not in `web/API_CONTRACT.md`, and there is no
   `reports/V2_*` file (only `results/factlock_eval.json`).
3. **`PROGRESS.md`, `TASKS.md` and `FEATURES.md` were a month stale** on Track
   A's side (they said "starting T2" and "V2 not started"). Corrected.
4. **Where Track A runs.** BUILD_PLAN 4.7 says Track A works in the main
   checkout. This session was started in a fresh clone
   (`Desktop/bima-sahayak`, cloned 11 November), while the checkout that holds
   the data, the models, `.env`, `dist/` and Track B's worktree is
   `Desktop/Minor Project_DakshAmey`. Both are at `be1bb37`. Work is being
   done in the clone and pushed through `origin`. Consequences: (a) `models/`
   was copied in (gitignored), which is what made the suite green here; (b)
   anything that reads `data/raw` or `data/processed` (clarity scores, award
   retrieval rebuilds) reads the original checkout read-only; (c) the spend
   ledger resolves per clone, so paid calls pass the original's ledger path
   explicitly (`NEEDS-B` in `TASKS.md`).
5. **The October laptop zip** is in the original checkout's `dist/`, not here.

#### 16 November: one session; A5 finished; A3 built; owner's decisions applied

* **One Track A session.** The A5 worktree's draft was committed (WIP commit
  for tests written before their route), rebased onto `c256ee2` (one router
  conflict, both sides kept), suite green, 22/22 reverts, merged as
  `1ad92e9`, worktree removed. `data/raw` and `data/processed` are linked into
  this clone read-only (gitignored junctions). The data checkout's own `main`
  keeps a stash of a superseded A0 draft.
* **Owner's decisions:** V1 coverage applies exclusions (24/35 moved, all via
  Excl18; `reports/V1_exclusions_amendment.md`); exempt heads: the circulars on
  disk do not settle it (the Product Filing Guidelines are the 2016 edition),
  range kept; claim form checked against Annexure 30 (patient phone and e-mail
  added; G/H not checkable on this copy; no insurer forms held); C2 kit
  `tools/handcheck_a2/` (10 users, about 2 h); award text redacted where shown
  (A3 excerpts, tested).
* **Track B hand-offs taken:** bonus split (A2 workaround dropped, 30/30
  unchanged); A2 demo example moved to 15/03/2024 for the Excl02 switch
  (`NEEDS-B` to flip it).
* **A5** (`reports/A5_appeal.md`, tag `v0.6-appeal`): Appeal screen, export,
  bill -> claim -> appeal, precedents offered not inserted, 450-letter run
  ($15.18 of `A4A5_claims` incl. pilot): under the fixed lock 2/150 Haiku,
  0/150 Sonnet and Opus first drafts rejected; every delivered letter clean.
  Seven defects fixed on the way (report section 2, plus four lock patterns
  found by the run). C7 page `tools/letter_review.html` (about 105 min).
* **A3** (`docs/TERM_FLAGS.md`): market flags (18/123 policies), B6 clause
  flags with provisional silver-dev thresholds, dispute evidence; Terms to
  watch screen and inside My policy. GPU used 03:49-04:01 IST.

#### 18 November: A1 started; one Track A session (owner, again)

* **Owner's decision (18 Nov), asked directly:** one Track A session. Two
  other sessions in the build checkout offered to take A6/A7 in parallel; both
  stood down and wrote nothing. A draft of A7's primary-source reading is in
  `Desktop/bima-A7` (`src/bima/ulip/source.py`, untracked, branch
  `trackA/a7-ulip` at `dac5ba5`, not pushed); A7 starts from it after
  checking its hashes.
* **Hand checks C2 and C7:** no results yet (`tools/handcheck_a2/results_daksh.csv`
  and `tools/letter_review_answers_daksh.csv` absent on 18 Nov). Nothing changed.
* **A1 step 1 (explainer walking skeleton) on `main` at `e3ce3a8`:**
  `bima.assistant` holds IRDAI's 46 standard definitions with the 2020
  corrigendum to definition 33, the clause store for the 130 library
  policies (3.4 MB), BM25 per policy, `get_field` (23 fields, English and
  Hindi), tools, the fact lock (amounts and dates from the appeal lock, plus
  percentages, periods, sections and UINs), a keyword router and
  `/api/assistant/ask|scenario`. Also the Ask screen, 5 fixtures and the demo step.
  Every template answer passes the lock on all 130 policies (12 questions
  each, tested). Suite 1,952 passed, 3 skipped; 23/23 bug reverts.
* **Found:** (1) "not stated in document" in a spec means the regex missed
  it, so the explainer shows the matching clauses instead of saying the
  policy is silent. (2) Some evidence quotes are extractor notes, so a
  citation is shown only if its quote is in the document. (3) Care Heart's
  co-pay is mis-read (`NEEDS-B`). (4) `voice.py` sends `saarika:v2`, which
  docs.sarvam.ai no longer lists (`saaras:v4` is the default; 30 s per REST
  call). Fixed in A1 step 4.
* **Corrected:** "thirteen relations, each kills a planted mutant" → ten of
  thirteen (`0972a97`).
* **Next:** A1 step 2 (advisor tools and fit report, on the 110 standalone
  hospitalisation products), then the model path, voice, evaluations.

#### 26 November: A1 voice evaluation run (owner asked the data-checkout session)

* **Clips:** 30 (15 en, 15 hi), from several speakers, not the owner, in
  `data/voice/daksh/` and committed at the owner's request. The script they
  read is in `data/voice/references.csv`; the owner says about 95% follow it.
* **Sarvam:** `saaras:v4`, `mode=transcribe`, checked against docs.sarvam.ai
  on 26 Nov. Cost $0.0147 for 138 s, through the `A1_advisor` ledger.
  `SARVAM_API_KEY` is in `.env` (gitignored).
* **Result** (`reports/A1_voice.md`): the transcript gives the same answer as
  the script on all 130 policies for **24/30** clips (17/18 in explainer
  scope). With the script's number words written as digits ("64" for "sixty
  four"), **28/30**. The remaining two are `hi_10`, heard as "डिस्कशन" for
  "डिडक्शन" (Whisper hears the same), and `en_08`, "from a bill" for "from
  my bill" (Whisper too, so probably the speaker). Local Whisper large-v3 as
  a comparison: 20/30, and 23/30 with digits.
* **Found:** the explainer's clause search answers "64" and "sixty four"
  differently. Speech-to-text writes digits, so this costs voice users.
* **A1 step 4 (voice) done, same day** (`24b31e4`, `6b4964a`): `voice.py`
  now sends `saaras:v4` with `mode=transcribe` (the retired `saarika:v2` is
  gone), records the Sarvam facts with the date, and passes on the browser's
  audio type. Text to speech is new: `POST /api/voice/speak` (`bulbul:v4-flash`,
  2,500 characters max, cut at a sentence end). The Ask screen has **Speak**
  and **Listen**, both off with the server's reason when voice is
  unavailable. `tests/test_api_voice.py` (27 tests, fake Sarvam, no network);
  suite 1,979 passed, 3 skipped. Live check through the routes: m4a and
  WebM/Opus (auto-detected Hindi) transcribed right; read-aloud in English and
  Hindi transcribes back to the exact sentence.
* **No voice model is trained.** Decision D2 is "voice input through a
  Sarvam API key; no voice model running on the laptop". The 30 clips are the
  test set.
* **Cost per minute (prompt T2):** speech to text Rs 0.49 a minute of audio;
  read-aloud Rs 2 per 1,000 characters (`docs/LAPTOP_SETUP.md` §7).

#### Decisions made on my own (November)

| Decision | Reason |
|---|---|
| Excl01 to Excl03 are decided by `waiting_periods` only; the parsed `permanent` flag is ignored for standard codes | All 1,638 parsed exclusions carry `permanent=True`. Trusting it would repudiate every pre-existing claim for ever |
| Five exclusions (Excl04, 09, 10, 11, 16) fire only on a stated fact, never on a diagnosis phrase | No diagnosis string establishes "primarily for evaluation" or "professional sportsperson" |
| Conditional exclusions apply by default and print what lifts them | The engine cannot see a BMI or a dioptre reading; the user states it (`exclusion_exceptions`) |
| An exclusion asserted against a policy that does not list it is not applied, with a warning | An insurer may only rely on an exclusion the policy contains |
| MR13 claims equality only under an ample sum insured | With a co-pay, a split claim lawfully draws more than an unsplit one at the ceiling; the docstring derives it |
| The mixed ward-plus-ICU limitation is pinned, not fixed | The rule for the proportionate ratio on a mixed stay must come from the primary source |
| A schedule's "Nil" co-pay leaves the wording's own co-pay in place; a positive one replaces it and is flagged when the wording has one too | A schedule records the voluntary co-pay chosen; it cannot cancel one the wording imposes. The engine holds one co-pay |
| A wording's bonus rate is not credited as bonus earned in the personal estimate | It is a rate per claim-free year, not an amount this customer has |
| A2's 30 users are checked against a second calculator, and that is reported as what it is | The plan says hand-checked; I cannot be the hand. Three are worked by hand in the report |
| The A2 evaluation gained a third stratum after its first run scored 30/30 | No case had reached a proportionate deduction, so the run could not have failed on a mis-classified bill line |
| PDF upload is optional, pasted text always works | `pdfplumber` and `pymupdf` are not in `requirements-demo.txt`; each is one more install to fail offline |
| "Unclear" is a verdict, used for anything the wording cannot settle | Calling a reasonable-and-customary cut wrong would be a guess; the product names the document instead |
| Deductions on the whole claim are not spread across bill lines | A co-pay is not "on" a line; an invented allocation once made the gate flag the engine's own answer |
| A deduction's category is worked out from its words, never taken from the request | Otherwise a caller could relabel a co-pay and have it waved through |
| The A4 evaluation has a dev set (60) and a test set (140), and the untuned first run is kept and reported | Eight faults were fixed after the first run; the fixed score alone would overstate first-contact behaviour |
| The one test-set miss (C152) is left unfixed | Fixing and re-scoring would be tuning on test |
| Image readings on 60 images, not 600 | OCR took about 37 s an image on this machine |
| The engine's default exempt heads are unchanged | Settlement logic; needs the owner's yes. The audit states the rupees at stake |
| IRDAI circular 151/06/2020 is quoted with its superseded status and never decides a verdict | No replacement text was found; its present force is unverified |
| Bank details are never asked for or filled on the claim form | Not needed to compute anything, and a guessed account number is worse than a blank |
| V1 coverage scores left alone | Applying exclusions moves 24 of 35; that needs the owner's yes (plan section 7) |

### RUNNING jobs

(none). Finished 16 Nov: A5 450-letter evaluation (03:37 to about 04:05 IST, API); A3 clause probabilities (03:49 to 04:01 IST, GPU). GPU free.

---

## Track B

### Status

| | |
|---|---|
| Current task (18 Nov) | Hand-checks message (`AGENT_B_MSG_HANDCHECKS.md`): R6 compared, C1 page built; waiting on the owner's review (C1) and the C3/C4 result files |
| Done (18 Nov) | Annotator A committed (`e8bb5e3`); R6 rule (`docs/R6_SCORING.md`, before the run) and comparison (`results/r6_compare.json`); C1 page `tools/r6/review.html` (161 items) and importer; spec product-line check (110 of 130 standalone hospitalisation); C5/C6/C8 recorded as limitations |
| Done (16 Nov) | 2.1 parser fixes and Excl02 lists (45/50); B4 census, crawl, coverage (health 10.3%, life 27.3%), LifeSpec (0.86); B5 NSS data and premiums (17,304 printed); B7 readers (Flash-Lite vision recommended); B8.4, B8.5; W1 for 61 insurers; kits and importers; B9 upload script; silent bugs 29, 30 |
| Hand checks (25 Nov) | **One page for all five kept checks (C1, C2, C3, C4, C7): https://claude.ai/artifact/B6GQvc1JQTX7LXVxfu8hCJ** (`tools/handchecks/`, data from `scripts/build_handcheck_hub.py` and `scripts/run_r6_compare.py`). Answers save in the artifact's store per person (`reviews/<id>/<check>/<item>`); a Contributor cannot read anyone else's. To import: ArtifactData `list` with `out_dir` per collection, then `scripts/handcheck_answers_to_csv.py <dump> <out>` and the existing importers |
| Owner's statement (25 Nov), for the record | **Every hand-check answer in the hub is the owner's own (Daksh), made without a model; the owner does all five checks alone.** The hub carries no model option. Consequence: C3 and C4 have one person's answers, so no between-person agreement (kappa) can be reported (LIMITATIONS Track B 26) |
| Hand checks imported (26 Nov) | From the hub (one set per check, owner's account; owner's statement: worked out by hand, loaded together with a script). C1: audit 1/20 not confirmed; parser v. reviewed silver hosp21 P 0.752, R 0.529. C3: engine 40/40. C4: gold labels written; B6 classifier macro-F1 0.37 on human test, no flag meets 0.80 precision on human dev. C2/C7 CSVs handed to Track A. Not done: B6 LLM zero-shot baseline (budget $1.46), rule-detector baseline |
| Hand-check reset (26 Nov) | The first answer sets on both hand-check pages were written into the stores in bulk (the owner: "worked on them elsewhere and loaded them in one go"); they are not used. At the owner's request all 556 answers on https://claude.ai/artifact/B6GQvc1JQTX7LXVxfu8hCJ were cleared (backup of both pages' stores: `runs/handchecks_backup_2026-11-26/`, gitignored). The owner redoes every answer on that page, which is the record. Minutes: the kits' estimates, not measured. No "Amey" answers are entered by Claude; C3/C4 have one reader unless a second person really does them |
| Waiting on the owner | the hand checks above (C1: 131 required, ~2 h 10 min); whether to restate V1-1 and coverage on the 110 standalone hospitalisation specs; C3 and C4 result files (nothing is run until both of a pair are in); professor's permission line, takedown contact, HF_TOKEN, Care/Star NL copies by hand |
| Worktree / branch | `../bima-trackB`, branch `trackB/nov-b1` (on `origin` as `trackB/nov-b2` after a rebase; `origin/trackB/nov-b1` is stale) |
| Report | `REPORT_FOR_REVIEW.md` → Track B → Report 5 |

### RUNNING (16 Nov, later)

* Nothing running (B7 and LifeSpec finished 16 Nov).
* Done: B4 crawl (HDFC ERGO collected; LIC 503 after 24; HDFC Life and ICICI Lombard blocked).

### November plan, 11 Nov 2026

**Ledger (both tracks, read this).** `src/bima/llm/budget.py` now carries the
November caps: `B3_ladder` $70, `B6_termrisk` $15, `B4B5_docs` $10,
`B5_r6_annotator` $5, `A1_advisor` $40, `A4A5_claims` $25, `demo_nov` $5,
`reserve_nov` $30 (approval needed). The October tasks (`R5`, `V2V3`, `demo`,
`reserve`, `claude_direct`, `claude_direct_A`) are **closed** and refuse any
new call. Prices live in the ledger: `python -m bima.llm.budget prices`.
**Every paid call goes through the ledger**; Track A's 22 Oct model ladder
(≈ $30) did not.

**Owner approvals.** 11 Nov: B3 scope option 2 (~$99 = `B3_ladder` $70 + the
`reserve_nov` $30), "go ahead with option 2, 99 dollars". It is passed as the
`approval` string on every `reserve_nov` charge.

**Decisions, with reasons (also in Report 3 §4):**
* B2's prompted arms are charged to `B3_ladder`: the plan gives B2 no cap, and N5 groups the LLM re-runs.
* B2 is a v3 split, because v2 had 2 test books and no dev selection; v2 stays for comparison.
* B2 keeps no sweep weights, because only 52 GB of disk is free.

### Disagreements between the November plan and the repository

1. **§1.3 row 8, "Engine never reads `exclusions`; 4 planned MRs missing":**
   true at `be1bb37`; Track A fixed both today (A0, `ad480fa`, `4ed4325`).
   13 MRs now pass on the 200 gate-study claims.
2. **§1.3 row 14 / N5, "A3 re-split":** a by-book re-split (v2) already
   existed (14 Oct). B2 builds a stricter v3 (near-duplicate dedup, 5 test
   books, dev selection, 5 seeds, lr sweep) and reports v2 beside it.
3. **Part 3 Q7, "60 × 4 × 7":** the ladder's claims are seed 20261022, not
   the A1 seed-11 corpus that `docs/MODEL_LADDER.md` names.
4. **"Fresh held-out claims" (Q6):** a fresh 300-claim run existed (22 Oct)
   but was never committed or reported; now committed.
5. **N4 "$200":** about $114 of the 22 Oct $190 credit was already used. The
   owner confirmed on 11 Nov that $200 is available.
6. **12 Nov update, item 1 (IRDAI files in `data/manual/irdai/`):** on 13 Nov
   no `data/manual/` folder exists in any checkout on this machine
   (`Minor Project_DakshAmey`, `bima-trackB`, `bima-sahayak`,
   `bima-trackA-a5`), nor in Downloads or OneDrive. The census denominator
   (B4) therefore still waits; nothing was fetched from irdai.gov.in.

### V1 step 1 done at `9ca2455` (handoff to Track A)

**205 distinct health documents → 133 PolicySpecs parsed, 133 executable, 107
informative.** 214 PDFs on disk (the plan's "211" was a case-sensitive count),
9 duplicates by sha256; 69 not health indemnity by content (17 fixed-benefit,
12 personal accident, 10 travel, 6 motor, 2 life, 22 unclear); 3 scanned
without text. Of the 133, **10 are not in-patient indemnity products** (travel,
PA, OPD-only, surrogacy; listed in the report): exclude them from coverage
scores, leaving **123**.

- Specs: `data/policy_specs/wordings/*.json` (committed; load with
  `PolicySpec.model_validate_json`). Ledger with every document's status,
  reason, insurer, UIN and fields found: `results/v1_step1_parse.json`.
- Sum insured is **assumed** (₹5 lakh, confidence 0), as for the existing 76.
- Field precision on a fresh fixed-seed sample of 50: **46/50 (0.92 [0.81,
  0.97])**, after two rounds of fixes (0.72, then 0.76, both kept). Rare
  engine fields are weaker (co-pay 5/7 in that sample); fill rates are low for
  room cap (26%), co-pay (25%), proportionate deduction (8%), exempt heads (1%).
- Report: `reports/V1_step1_parse.md`. Reproduce:
  `python scripts/parse_health_wordings.py` (20 s, no API).

### How Track B merges

Rebase on `main`, run the suite, ruff and the bug harness in the Track B
worktree, then advance `main` with `git push . trackB/<task>:main` (git refuses
anything but a fast-forward) and `git push origin main`. This never touches the
main checkout's working tree. (Until 14 Oct Track B ran `merge --ff-only` in
the main checkout; that is unsafe once Track A works on a slice branch there,
because the merge would target Track A's branch. One such attempt was refused
by git and changed nothing; Track A's branch was checked and is intact.)

### Offline demo models built: `ec1423f` (answers the NEEDS-A on models)

Built by `scripts/build_demo_models.py` to Track A's artefact contract. Files
are in **`C:\Users\dc163\Desktop\bima-trackB\models\`** (gitignored; copy the
folder into the main checkout or point the loader at it).
`models/MANIFEST.json` has path, sha256, bytes, base model, training data,
creation time and commit for every file; `models/build_records/*.json` has the
checks. **Total 421.7 MB** (contract: under ~1.2 GB).

| Artefact | Path | Check against the reported number |
|---|---|---|
| Entailment | `models/entailment/` (HF dir, 418 MB) | InLegalBERT + CNLI, seed 0 fixed in advance. Test macro-F1 **0.8192** vs reported seed-0 0.8232 (seed range 0.815–0.847): inside seed variation. **Reloaded on CPU: 32/32 predictions agree** |
| Outcome (B2) | `models/outcome/model.joblib` (0.5 MB) | `bima.models.outcome_artifact.OutcomePredictor`: features + LightGBM (metadata) + isotonic, one object. Call `.predict_facts(text, insurer=, centre=, year=, sum_insured=)`; show `p_allowed` (calibrated), never `p_allowed_uncalibrated`. Grouped 5-fold CV of this exact pipeline: accuracy 0.819 raw / 0.802 calibrated, ECE 0.100 → 0.092 |
| BM25 | `models/bm25/index.pkl` (2.9 MB) | dict: `bm25` (rank_bm25.BM25Okapi), `awards` (citation fields per row, same order), `query_chars` 600, tokeniser `str.lower().split()`. 1,356 health awards. Reproduces B1's BM25 nDCG@10 at 0.3489 (reported 0.3497) |

For `requirements-demo.txt`: torch (CPU), transformers, safetensors,
tokenizers (entailment); lightgbm, scikit-learn, joblib, numpy (outcome);
rank-bm25, numpy (BM25). Versions as in `docs/INVENTORY.md` §2.

What the demo must not claim:

1. **The entailment model's reported test score is inflated by leakage.** 212
   of the 353 A3 health test examples have premises that are also in train (a
   duplicate book). On the 141 clean examples this model scores **0.682
   macro-F1** (0.794 accuracy). Quote the clean figure if the demo quotes one.
2. **BM25 citations carry no names or text.** The corpus has complainant
   names, addresses, phone numbers and policy numbers, and no redaction exists,
   so the index stores only award id, case number, centre, insurer, year,
   outcome and grounds. A snippet view needs a redaction pass first (Track B
   can do it on request).
3. The entailment record carries commit `44aaa15`: it was trained from the
   working tree just before `ec1423f`, whose `build_entailment()` is unchanged.
   Not retrained to fix the stamp, because GPU nondeterminism would change the
   weights.

**Release assets:** publishing a GitHub Release is on the plan's §7 ask-first
list, so I have not done it; it is in my questions for the owner.

### Budget ledger merged at `71b9629`

`src/bima/llm/budget.py`. **Every paid call, from either track, goes through
it.** Usage:

```python
from bima.llm.budget import Ledger, estimate_usd
ledger = Ledger()                      # always the main checkout's results/spend.jsonl
est = estimate_usd(len(prompt), max_tokens, input_per_million=1.0, output_per_million=5.0)
with ledger.charge("V2V3", est, model=MODEL_ID, purpose="V2 letter, scenario 17", track="A") as c:
    resp = client.complete(prompt, max_tokens=max_tokens)
    c.settle(resp.cost_usd, prompt_tokens=resp.prompt_tokens, completion_tokens=resp.completion_tokens)
```

- Tasks and caps: `R5` $14, `V2V3` $5, `demo` $3, `reserve` $3 (needs
  `approval="who, when, where recorded"`); $25 total. Anything else is refused.
- Refusal raises `BudgetExceeded` **before** the call is sent. Stop and ask;
  don't work around it (BUILD_PLAN 4.6).
- Exiting the block without `settle` (exception, timeout, forgotten) charges
  the full estimate; call `c.cancel()` if the request was never sent (e.g. a
  cache hit). Cached responses should never touch the ledger.
- `python -m bima.llm.budget` prints spend and headroom per task.
- The live file `results/spend.jsonl` is gitignored (both worktrees write it
  in the main checkout). **Copy it alongside the session-end `git bundle`**
  until there is a remote, so the spend record exists in two places.

### Announcement for Track A: the award corpus is deduplicated (14 Oct, owner's decision)

`data/processed/awards.jsonl` and `awards_recent.jsonl` in the shared data root
now hold **15,305 distinct awards** (was 18,444 rows). The originals are kept
as `*.with_duplicates.jsonl`, the old DuckDB files as `*.with_duplicates.duckdb`,
and every dropped id is mapped in `award_duplicates.jsonl`. Anything that
reads awards (scorecard, BM25 rebuilds) now sees the deduplicated corpus. The
shipped `models/` BM25 index was built before this and is unchanged.
`scripts/dedupe_awards.py`; `results/award_dedup.json`.

### Done

- **B1** read-only drafting (13–14 Oct).
- **Harness** restores files byte-for-byte (`32a2680`).
- **B2** budget ledger (`71b9629`).
- **A3 leakage audit** (`524a3d3`), **gate soundness sweep** (`9eca2cf`),
  **bug 21** fixed and Phase 2 regenerated (`44aaa15`).
- **Offline demo models** (`ec1423f`).
- **B3 / T1 complete**: `docs/EXPLAINED.md`, `docs/INVENTORY.md`,
  `docs/PAPER_FACTS.md` (+ `docs/prompts/`), `reports/HEADLINE_NUMBERS.md`,
  `results/figures/`, `results/failure_examples.md`,
  `results/corpus_counts.json`; `docs/PERMISSIONS.md` row 10 corrected.
- **B4 / V1 step 1** (`9ca2455`): 133 health specs parsed and executable.
- **W1** insurer scorecard: awards part, then insurers' own NL-37/NL-39 and
  the Ombudsman's H3 statement, every used total re-checked in tests
  (`reports/W1_scorecard.md`). Care and Star NL figures held back (owner).
- **W4** porting advisor (`reports/W4_porting.md`).
- **R4** (0 of 56 uncertain CIS are health), **R8** (13 links, Phase 6 stays
  descriptive), **W5 research** (deposit framing 2.8×), **R7** synthetic bill
  reading (`reports/R7_synthetic_bill_reading.md`).
- **Runners keep what they paid for** (`d0f88c8`): A1 writes per-claim rows
  per cell; R3 checkpoints and resumes exactly.

### Findings (each is in the relevant document)

1. **A3 health test overlaps train**: 212 of 353 test examples (a duplicated
   book under different casing). On the clean 141, encoders do not beat
   Claude prompting. Life split clean. `results/a3_leakage_audit.json`.
2. **B2** has the same duplicate across folds 3 and 4 (0.847 → 0.827 without
   it); calibration finding unchanged.
3. **B4's gate effect substitutes the engine's answer** (the answer key).
4. **All LLM experiments share one nested seed-11 claim sequence**; no
   held-out tuning set.
5. **No evaluated model was ever saved**; demo models rebuilt and checked.
6. **Bug 21**: `paper_tables.json` had lost its Phase 2 tables; fixed.
7. The "560 claims over seven seeds" gate test did not exist; now measured
   (0/560, 0/4,000).
8. `reports/05`'s "₹16,970" and "₹20–870" are not reproducible from stored
   files; B4 scaled made 1,600 calls but counted 1,500.
9. Engine never reads `exclusions`; synthetic claims never exercise ICU.
10. The corpus carries names, addresses, phone and policy numbers; no
    redaction exists.
11. **01:43 interruption** (machine sleep or session end) killed R3 at 58/60
    and R5 mid-run with no traceback; R5's $7.83 of direct/CoT/structured
    calls survive only as console rates (per-claim rows were never written —
    bug 15's cause, now fixed).
12. **R5:** v0 "direct" re-run reproduces Phase 5 exactly (2.0%), so the
    51–60% of paraphrases v1–v4 is wording, not drift; their cost implies
    ~500 output tokens per answer against ~9 for v0. PAL v1–v3 82–85%.
13. **W1:** in the insurers' own returns, FY2024-25 health claims repudiated
    run 1.6%–7.4% of claims settled or repudiated; two public insurers print
    large separate "closed" rows; nothing is ranked.
14. **R3:** on Qwen2.5-3B the canonical-order excess is significant
    (t = +2.65, p = 0.0105), reversing the 0.5B null; survives dropping
    duplicated-award sequences (p = 0.025, post-hoc). `reports/R3_exchangeability_3B.md`.
15. **R5:** PAL 82.0–86.0% on all five wordings; "direct" paraphrases make
    Claude reason despite "digits only" (10/10 inspected); guided completion
    n = 200 gap −0.0051 [−0.0084, −0.0018]. R5 spent $12.96 of $14, no
    reserve. `reports/R5_prompt_sensitivity.md`.

### Disagreements between the plan and the repository

1. **MR1–MR13.** The plan (T1 §3) lists thirteen metamorphic relations. The
   code has **nine**: MR1, 2, 3, 6, 7, 8, 10, 11, 12. MR4, MR5, MR9 and MR13
   exist nowhere in code, tests or reports.
2. **"211 health wordings."** On disk, `data/manifests/health_policy_docs.csv`
   has 223 rows and `data/raw/health_wordings/` holds 214 PDFs. V1 step 1
   will report against what is on disk and reconcile.
3. **Plan §1, "537 tests"**: confirmed, 537 collected. (`reports/08` says 531;
   six were added after it.)
4. **`docs/PERMISSIONS.md` row 10** lists fine-tuned Qwen2.5-0.5B weights in
   `runs/`. None exist; Qwen2.5-0.5B is only used unmodified, from the
   Hugging Face cache. (The file is Track B's per §4.7; Track B will correct
   the row.)
5. **The plan's "BM25 index as a release asset"** does not exist yet; BM25 is
   built in memory on each run.

### Next

1. R2 analysis and report when its 24 runs finish.
2. B11 R6 only after the owner says the demo is done.
3. B12: final PAPER_FACTS, Track B report 2, summary artifact.

### RUNNING jobs

(none). B8 item 5 finished 12 Nov 23:17 UTC; result in `reports/B8_exchangeability_replication.md` (null, p = 0.102). GPU free.
