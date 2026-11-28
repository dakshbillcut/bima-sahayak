# Report for review

Each track writes only under its own heading; from 27 Nov the lead writes under "Lead". Items follow BUILD_PLAN §8.

---

## Lead (one agent from 27 Nov 2026)

### Report L1: 28 November 2026 (A5, A3 and A1 entries, and the combined report)

Written on `lead/records`, rebased on `lead/integ` at `126212d`. Every stream is merged, including `lead/a1-evals`
(A1 step 5) and `lead/a8` (part 1). Every number is a row of `reports/HEADLINE_NUMBERS.md` (cited by id) or names
its result file. Bills, letters, users, households and illustrations are synthetic unless a row says otherwise. The
one remaining placeholder was `[PENDING C3/C4 adjudication]`; **brought up to `395fb73` later on 28 Nov**: the C3/C4
adjudication, B6 on the adjudicated gold and the A1 v2 and v3 tests are filled in below (A1, combined report items
1-4, 7, 8 and the F1 table).

#### A5: the appeal writer (Track A, tag `v0.6-appeal`; then lead/handchecks and lead/appeal-ui)

* **What the user gets.** From a bill and a settlement letter, a letter to the insurer or to the Ombudsman with the
  disputed deductions, the policy's clauses and the rules, as text and as a PDF that prints ₹ and Devanagari
  (embedded Noto fonts). The claim number is read from the settlement letter and confirmed by the user. Precedents are
  offered (BM25 over the redacted awards), not inserted; the win chance and the entailment model's reading of each
  offered award are shown beside the letter as model estimates.
* **Measured.**
  * 450 model letters (50 scenarios × Haiku 5.5, Sonnet 5.5, Opus 5.5 × 3): delivered letters with a violation 0 / 450;
    12,163 / 12,163 figures traced to the fact sheet; $14.92 (N-A5-1).
  * The owner's reading (C7): 16 of 30 fine, 8 wrong argument, 6 wrong fact (N-C7-1). Two faults recurred (co-pay share
    "unexplained" 8 / 30; engine figure called the insurer's 6 / 30; N-C7-2). Both were fixed, and the 27 letters that
    still have an appeal were regenerated with 0 of either fault (N-C7-4, deterministic check, not re-read by a person).
  * Lock rejections in the first drafts: 1 real error, 14 the lock's own mistakes (N-C7-3).
  * The fact lock as a detector: F1 0.997 (N-A5-FL). Claim number from the letter: F1 1.000 on 347 synthetic letters
    (N-A5-CN).
* **Decisions.** The product default is the template (offline, correct by construction). The live model is Haiku 5.5
  (L8(a); it passed the pre-registered P1–P6 on 46 letters at $0.0016 a letter, N-A5L-1). BM25 is kept for precedents
  (`reports/A5_appeal.md` 6.4).
* **Limits.** The lock checks figures, not arguments. 338 of the 458 precedents read by the entailment model are in
  its own training split (N-A5-ENT). The win chance is a demo value (N-A5-WIN). Reports: `reports/A5_appeal.md`,
  `A5_letter_review.md`, `A5_live_letters.md`.

#### A3: Terms to watch (Track A, 16 Nov; thresholds from lead/b6, 27 Nov)

* **Market comparison** (deterministic, rule fixed before computing, `docs/TERM_FLAGS.md` §1): 18 of 123 in-patient
  policies carry a market flag, 27 flags in all; recomputed on `7afcaec`, unchanged (N-A3T-1). The population is
  still the 123, not the 110 of L6 (open).
* **Dicey wording** (B6 classifier, retrained): on the human test set, per-flag F1 is 0.13–0.57 (N-B6-9). No flag
  reaches the 0.80 precision target under grouped CV (N-B6-12), so **no clause is shown as a flag**. Clauses at
  probability >= 0.50 are shown as "possible" and provisional: ambiguous 3,236, discretionary 1,035, undefined term
  6,320, hidden limitation 960 clause occurrences (N-A3T-2). Until 27 Nov the screen used silver-dev thresholds; on
  human labels those give owner macro 0.341 (N-B6-13).
* **Dispute evidence:** per ground, from the Ombudsman awards, with redacted excerpts (N-B6-3; caveats on screen).
* **Owner's question:** none. The display rule follows the evidence.

#### A1: advisor, explainer and voice (Track A step 1; lead/a1-advisor steps 2–3; lead/voice; lead/a1-evals step 5)

* **Built.**
  * The explainer (step 1, `e3ce3a8`): the IRDAI standard definitions, a clause store and BM25 per policy, and the fact
    lock.
  * The advisor (steps 2–3, `d169e41`): a needs profile with the source of every value; filtering on the 110; a
    personal basket at CGHS 2020 Delhi/NCR prices × the user's price level; simulation by the engine; printed premiums
    where they exist; the fit report ordered by the user's criterion, with terms, scorecard, porting, trade-offs and the
    not-a-licensed-adviser notice.
  * The conversation: deterministic slot filling (English, Hindi, Hinglish), an optional model tool loop, and the fact
    lock with advice and language checks, regenerated once and then the template.
  * Number words normalised before routing, clause search and the lock.
  * The "Find a policy" screen with Speak and Listen.
* **Measured.**
  * Eligibility: 94 of 100 committed synthetic profiles have exactly one policy that meets every condition; the rest
    are "listed, unconfirmed" because most wordings do not state entry ages or sum-insured options (N-A1-P1).
  * Premiums are available for 0 of the 110 candidates.
  * Development pilot: 18 / 18 model replies passed the lock first time after two fixes (N-A1-P2).
  * Voice on 30 real clips: Sarvam `saaras:v4` with the number-word normaliser gets 28 / 30 right, WER 0.029 (N-V-1).
    Domain adaptation on synthetic speech of common insurance questions helps whisper-medium (WER 0.191 → 0.058,
    24 → 27 / 30, the gain all on Hindi; N-V-2, N-V-3) but does not beat Sarvam, which stays the product path (N-V-4).
    $4.77 of $20.
* **Step 5 evaluations** (synthetic; pre-registered in `reports/A1_eval_prereg.md`; `results/a1_eval.json`;
  `reports/A1_advisor.md` §3):
  * **Decision: neither Haiku 5.5 nor Sonnet 5.5 passes P1–P10, so the template path stays the default** (N-A1-1).
    The real failure is P5: when the profile becomes complete, the reply describes the fit report on 7 of 50 final
    turns (Haiku) and 27 of 50 (Sonnet). P7 and P8 fail mostly on declines that quote a policy figure.
  * Shortlist against an independent script, 100 profiles: basket out-of-pocket within ₹1 on 100 / 100 (N-A1-2).
    The eligibility filter as a "not eligible" detector has F1 0.975 (N-A1-3).
  * Dialogue slot accuracy: template 0.659, Haiku 0.970, Sonnet 0.964 (N-A1-4). Intent routing has F1 1.0, but 44 of
    350 explainer questions are routed to the advisor (N-A1-5).
  * Explainer answers (field and Hindi): 0.740 / 0.975 / 0.979 (N-A1-6). Abstention F1 is 0.703–0.739 as
    pre-registered, 0.917–0.925 post hoc (N-A1-7). Citation accuracy 0.281 (N-A1-10).
  * Violation rate before the lock: 4.4% (Haiku), 3.6% (Sonnet) (N-A1-11). The lock on natural first attempts: P 0.174,
    R 0.714, **F1 0.280** (332 false alarms on figures in quoted clauses; it does not read Hindi section words;
    N-A1-12). On planted faults it catches 960 / 960 (N-A1-13).
  * $16.87 over 5,049 calls (N-A1-14). The voice official re-score is 28 / 30 (N-A1-15).
* **v2 test** (after the prompt fix; fresh hand-written sets; `reports/A1_v2_prereg.md`; `results/a1_v2_eval.json`;
  `reports/A1_advisor.md` 6.5): Haiku 5.5 describes the report on 50 / 50 final turns but fails P3 (slots 0.914), P4
  (task success 38 / 50) and P7 (typed scenarios 112 / 150) (N-A1-16..20). The causes: a member's sex given only by a
  relation word or Hindi grammar; a scenario question answered by asking for one input.
* **Fixes, then the v3 test** (28 Nov; synthetic; `reports/A1_v3_prereg.md` with amendment A `48f892a`;
  `results/a1_v3_eval.json`; `reports/A1_advisor.md` 6.6-6.7). A member's sex is filled from the user's own words
  (relation word, Hindi agreement; never over a given sex). A typed "what would I pay" question with the bill, days and
  sum insured runs the engine; otherwise the reply names all four inputs and points to the form. Fresh generated sets,
  built by an agent that had not read the fix branches.
  * **Decision: Haiku 5.5 passes P1-P5, P7, P10 and fails P6, P8, P9; the template stays the default, the model
    opt-in** (N-A1-21).
  * Passes: slots 182 / 184 = 0.989, task success 48 / 50, report described 50 / 50 (N-A1-22); typed scenarios
    587 / 600 = 0.978 (N-A1-24); returned replies 1,699 / 1,699 pass the lock, fallback 1 / 1,699 (N-A1-26).
  * Fails: P6 field + Hindi 392 / 750 = **0.523** (template 0.432; N-A1-23); P8 abstention P 0.289, R 0.953,
    **F1 0.444** [0.360, 0.522] (TP 143, FP 351, FN 7; N-A1-25); P9 consistency 447 / 500 = **0.894**.
  * The P6 drop is shared by the template (step 5 0.740 → v3 0.432; Haiku 0.975 → 0.523), and P8's false alarms are the
    same items. **Post hoc audit** (`reports/A1_advisor.md` 6.8): the cause is the explainer's keyword router (it reaches the field for 109 of 250 v3 wordings; 108/109 and 327/327 right when it does), not the gold (6 of 142 template and 15 of 358 Haiku wrong rows); corrected gold moves no criterion past its bar.
    Any new model claim needs a fresh v4 set (built with the generator's gold-doubt guard).
  * **Typed bill = total** (owner, 28 Nov) and **amendment B** (prereg §5b, recorded after the v3 score `395fb73`): all 75 complete scenario items' engine figures change, 1 becomes an ask. Template post hoc: 46/75 state the engine figure with the room figure allowed (0/75 strict), 56/75 correct under amendment A as before (old baseline 47/75, 56/75). Haiku not re-scored; the v3 decision is unchanged. The 28 template misses are question reading ("what's my share", "out of my pocket", "के कवर में"), left for a new set.
  * The lock before the lock: 2.2% of first attempts; the lock as a detector F1 0.625 (N-A1-26). $1.303 (N-A1-27).
* **Owner's decision (28 Nov):** a typed "bill" is the total, room included; built (`lead/bill`) and recorded as
  amendment B after the v3 score (above). The decision rules were pre-registered.
* **Limits:** `docs/LIMITATIONS.md`, "The advisor" (eligibility mostly not stated, premiums missing, ties at CGHS
  prices, a stated basket model, candidates are documents).

---

### Report L2: 28 November 2026 (examiner review)

The full response is `reports/REPORT_REVIEW_RESPONSE.md` (response log, paper changes, new evidence, viva answers,
terminology, blocked items); each agent's file is in `reports/review/`. One line per agent, as each wrote it:

* E10 → `reports/review/model_ids_table.md`; A4 → the N-RA-4 correction (Opus 5.5 PAL without the 11 flagged claims is 286/289 = 0.990). (RA)
* A2 (RAW): engine run on 80 sampled real health awards under a committed design; 11 recomputable; engine = insurer 5/11, = Ombudsman 5/11; paper text for Sections 3, 7.2, 8 and 9 in reports/review/RAW.md.
* B1 to B4, E6, X1, H6, H10 answered in `reports/review/RB.md`; new runs `results/gate_error_types.json`, `results/gate_interval_position.json` (no API, $0). The 704/704 underpayment result holds only on the one-template corpus; Figure 7.5's ≥ +50% bar must become +50% 161/176 and +100% 171/176. (RB)
* RF (examiner review): F1-F9, H1-3, H5, H11-16, I1-I5, X2, X4, X5, X11, 1c text; evidence `a93f1c7`; $0.
* J (terminology and writing): 89 exact OLD → NEW edits in `reports/review/RJ.md` (86-row terminology table). The Declaration and Acknowledgement pages are not in the supplied PDF; the owner applies E84 to E86 from the examiner's quotes. (RJ)
* D1 to D5 (RD): no source for the stage order (a modelling choice); typed top-ups now deductible-first (examiner's case Rs 700,000); differential billing is a claim input (demo Rs 212,850 with "no"); Fig 7.2 variant Rs 148,275 / Rs 20,975; Annexure I has 146 items, consumables rider not handled; no key or headline moved (`results/review_rd.json`).
* C1 to C4, O1b, X14, H4, H7 to H9 (RC) and O1a, G2 (RP, Fable 5.2 CoT $10.38; structured arm refused for lack of API credit).
* RSLM and RENC (addendum §1c items 1 and 2): running; placeholders in the response. *(RENC filled 28 Nov, see L3.)*

### Report L3: 28 November 2026 (owner answers applied; final assembly)

The owner answered section 6 of the response (`OWNER_ANSWERS_28NOV.md`) and split the key sets by section: Section
7.2 model accuracy and the C3 manual check lead with v2_wait (the rules the models and authors were given), with v3
(wording order) beside and the 282-unmoved-claim figure; the engine, the gate, A2/A4/A6, Section 7.5 and the product
use v3. Indian digit grouping and "Rs" in all new paper text. One line per agent:

* AV3: wording order is the engine's default for every policy; keys_v3 for B3 and B7 (18/5/20/5 moved, = RD); every stored run re-scored at $0 (v3: Fable 5.2 direct 93.7%, 281/282 on the unmoved claims; C3 37/40; gate on drafts 84/105, 0/95); gate ICU-head defect fixed (bug 31) (`reports/review/OWNER_AV3.md`).
* AREG: June 2020 circular held; clauses 4, 6, 7 (p. 1) and 8 (p. 2) quoted in the engine warnings and the paper ([28]); ICU-stay carve-out; spared heads read from 20 wordings; no key moved; clause-7 default left to the owner (recommend no) (`reports/review/OWNER_AREG.md`). *Decided 28 Nov (owner):* clause 7 is not applied to records silent on ICU; the warning stays.
* AMISC: hand checks "manual, by the two authors working independently", independence limited to arithmetic and implementation; A2 classification single-annotator (a coding agent); Fable 5.2 structured "not run (no API credit)"; LLM latency not measured, pilot medians 6 to 11 s; title, Figure 1.1 (32,655 health, p. 40), AI statement, references checked; A3 market on the 110 (18 of 110) (`reports/review/OWNER_AMISC.md`).
* AFIG: `scripts/make_report_figures.py` draws all 12 figures (Indian grouping); redrawn in the final assembly on the owner's split (Figure 7.4 v2_wait bars with v3 markers; Figure 5.2 wording order; Figure 7.5 unchanged) (`reports/review/OWNER_AFIG.md`).
* AHF (owner 5.3, 5.4): datasheet, Hub card, datasheet copy and manifest carry the owner's collection wording; cioins.co.in robots.txt 404 (28 Nov); why names are kept; Ethics P86 and P99 at revision 484d3b4; $0.
* Owner note on hand checks (28 Nov, `OWNER_NOTE_HANDCHECKS.md`; `lead/recs`): the owner's statement L2 is the final record of C3 and C4 (both authors worked the items independently and by hand, then adjudicated their differences; Amey entered his answers by hand while logged in to the owner's account); the only limitation kept is rule design; the disease-words rule is settled; report pages 1 to 6 and the LaTeX source are not needed and are off every open list; N3 stays as released for now. No number changes.
* Review O1c (RENC, 28 Nov): InLegalBERT and legal-bert retrained with the B6 item 3 recipe and scored beside ModernBERT-large on the adjudicated human test set: 0.283 / 0.264 / 0.347 macro-F1; ModernBERT-large stays (`results/b6_legal_encoders.json`, `reports/review/RENC.md`).

### Combined report: the whole project, 28 November 2026

#### 1. Merges and branches (report-back 1)

* **Merged to the integration branch since 27 Nov:** `d42b0ce`, `9575ea6`, `f8eb195`, `5b7252b`, `b4dfee0`,
  `cc664ff`, `a9b0649`, `331960f`, `d169e41`, `0878ce6`, `ab016a4`, `52a362b`, `eb2d9a2`, `e1c10da`, `5f1a0f6`,
  `c1ae786`, `b708d0e`, `11518e6` (lead/a1-evals), `d1793cf` (lead/a8 part 1). `PROGRESS.md` (Lead, 28 Nov) lists
  what each brought. *Later on 28 Nov:* `cd25b11` (lead/a1fix, v2 test), `185357b` (lead/a1-scen), `151dfce`
  (lead/a1-v3sets), `c10b726` (lead/a1-sex), `d69d72b` (lead/a1rec), `f21d0bb` (lead/tagfix), `c3d1ae2` (lead/c3rec),
  `c3afbef` (lead/b6adj); then amendment A `48f892a`, the ledger read fix `6e2f3a9`, the scorer fix `e70c711` /
  `62c398f` and the A1 v3 result `395fb73` (`PROGRESS.md`, Lead, "28 Nov (later)").
* **Worktrees:** at the time of writing, `git worktree list` showed the lead's checkout plus `bima-lead-*`
  worktrees, the integration one and this one among them. The lead removes them after this merge, so it does **not**
  yet show only the lead's checkout.
* **Copied out of the worktrees:** the B6 retrain records (`bima-sahayak/runs/b6_b6_model_v2/`), the voice adapters
  (`bima-sahayak/models/voice_adapt/`) and `bima-trackB`'s weights and runs (`models/a3_v3`, `models/b6`,
  `runs/trackB_*`).
* **`main`** is at `2869933`. Pushing is the lead's job after the merge.
* **This branch:** `bafadac` on `lead/records` (rebased on `lead/integ` `126212d`, 28 Nov): 3,043 passed, 35 skipped, exit 0 (web/dist rebuilt first); ruff clean; 23/23 bug reverts (`scripts/verify_silent_bugs.py`).

#### 2. Hand checks: final numbers (report-back 2)

Made by hand by the two authors (owner's statement L2, the final record). C3 and C4: both authors worked the items
independently and by hand, then adjudicated their differences; C1, C2 and C7 by Daksh. The source is the record page (L3). Minutes were not recorded.

| Check | Result | Row |
|---|---|---|
| C1, policy reading (R6 silver reviewed by the owner) | Audit: 2 of 20 agreed values not confirmed. Silver: 265 values, 110 "not stated". F1 against the silver (hosp21): parser **0.607**, annotator A (Claude, a model) **0.888**, annotator B (Gemini, a model) **0.831** | N-R6-6b, N-R6-7b, N-R6-10 |
| C2, A2 "My policy" | **30 / 30** within ₹1; four differences of 4–5 paise | N-C2-1 |
| C3, engine against hand calculation | **Daksh 40 / 40, Amey 40 / 40**, and 40 / 40 with each other, on their submitted figures. **Adjudicated (28 Nov): 4 notes confirmed, 1 differs** (`B3-20261111-00093`: the waiting-period list read as covering cholelithiasis, repudiated, 0.00 v. the engine's 119,760.00). Engine v. the adjudicated answer on the frozen keyword key (v1): **39 / 40** [0.871, 0.996]; **36 / 36** [0.904, 1.0] without the 4 ambulance-rule claims. **Medical match (owner decision, 28 Nov; applied):** **40 / 40** [0.912, 1.0] with the waiting-period list re-keyed (v2_wait, 00093 now 0.00) and **40 / 40** with sub-limits too (v2_both; 00003 confirmed at 45,000.00, the figure both notes give); 36 / 36 without the ambulance-rule claims on both | N-C3-1b, N-C3-1c, N-C3-1d, N-C3-1e |
| C4, dicey terms (300 clauses) | **Kappa:** ambiguous 0.888, discretionary 0.774, undefined term 0.748, hidden limitation 0.488, not a clause 0.893. **Positive agreement (F1):** 0.895, 0.783, 0.772, 0.500, 0.902. 30 clauses disagree (the adjudication list). **Adjudicated (28 Nov):** 34 of the 36 disputed labels settled, 2 left out of the gold for that flag; test positives ambiguous 7, discretionary 7, undefined term 22, hidden limitation 7 (186 clauses) | N-C4-1, N-C4-2, N-C4-5, N-C4-6, N-C4-3b |
| C4, model per flag | See item 3 and the F1 table | N-B6-8, N-B6-9 |
| C7, letters | **16 fine, 8 wrong argument, 6 wrong fact** of 30. Part 2: 1 real error, 14 lock mistakes. Both faults fixed (N-C7-4) | N-C7-1..4 |

*Updated 28 Nov:* the adjudicated C4 gold now exists (`031223a`), and the B6 figures below use it. The kappa and
positive agreement above are before adjudication and unchanged.

#### 3. B6 per-flag table and the thresholds applied (report-back 3)

The model is the retrained classifier (silver v2, after the guideline fix), mean of 5 seeds, cut at 0.50. It is
scored on the human test set: **186 clauses, adjudicated gold** (28 Nov; `results/b6_gold_scores.json` →
`item1.primary/test`; `python scripts/run_b6_human_eval.py`).

| Flag | Positives | TP / FP / FN | P | R | F1 [95% clause bootstrap] |
|---|---|---|---|---|---|
| ambiguous | 7 | 4 / 25 / 3 | 0.14 | 0.57 | **0.22** [0.06, 0.40] |
| discretionary | 7 | 5 / 5 / 2 | 0.50 | 0.71 | **0.59** [0.22, 0.82] |
| undefined term | 22 | 20 / 64 / 2 | 0.24 | 0.91 | **0.38** [0.25, 0.49] |
| hidden limitation | 7 | 2 / 11 / 5 | 0.15 | 0.29 | **0.20** [0.00, 0.42] |
| conflicting (no positives) | 0 | 0 / 0 / 0 | – | – | – |

* **Averages** (the 4 flags with >= 5 positives; the owner's and the pre-registered sets now coincide): macro
  **0.347** [0.229, 0.435] (document-cluster [0.226, 0.453]), weighted 0.358, micro **0.346** [0.258, 0.426]
  (N-B6-8b, N-B6-9b). *Interim gold (27 Nov, superseded):* owner macro 0.359, micro 0.292 on 183 clauses (N-B6-8).
* **Baselines:** first training 0.348 (N-B6-10b). Sonnet 5.5 zero-shot **0.393** (micro 0.378), Claude pre-labels
  **0.384** (0.360), Gemini pre-labels 0.288 (0.272); rules D1 0.22, D2 0.25, D3 0 (no positives), D4 0.27
  (N-B6-11b). No arm is distinguishable from another.
* **Thresholds applied: none.** Under 5-fold CV grouped by document on the adjudicated labels, no flag is supported
  (N-B6-12b; interim: N-B6-12). `configs/term_flags.json` is `human_cv` with no supported flag, and A3 shows every
  flag as "possible", provisional (N-A3T-2).

#### 4. A1 status (report-back 4)

Done. Steps 1–3, the voice adaptation, step 5, the v2 test, the sex fill, the scenario route and the v3 test are
all merged. **No orchestrator passed, so the template path ships** (step 5 N-A1-1, v2 N-A1-16, v3 N-A1-21: Haiku
5.5 fails P6 0.523, P8 0.444, P9 0.894; the field-question drop is the keyword router, per the post hoc audit). The evaluation numbers are in the A1
entry above (N-A1-1 to N-A1-27) and in the F1 table (row 8). `A1_advisor` has $19.58 settled + $0.04 reserved of $40
(`reports/SPEND_RECONCILIATION.md`, re-run on `lead/integ` `b6b8d31`; it was $17.13 at the item 7 reading).

#### 5. Voice adaptation (report-back 5)

* whisper-medium + LoRA: script WER 0.191 → 0.058 (paired −0.133 [−0.207, −0.067]); right answers 24 → 27 / 30
  (McNemar p = 0.25). The gain is all on Hindi (N-V-2, N-V-3). A decoder-only LoRA does as well (N-V-5).
* Sarvam + the product normaliser: 28 / 30, WER 0.029. **It stays the product path** (N-V-1, N-V-4).
* Spend $4.77 of $20 (`reports/A1_voice_adapt.md`; card `docs/MODEL_CARD_voice_adapt.md`).

#### 6. B9 dataset URL (report-back 6)

<https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards>. It is public, revision `8f55e58`, with
15,305 rows. The licence is "No licence granted; research use only". Aadhaar-shaped strings are masked (37) and
PAN-shaped strings (8) (N-B9-2).

#### 7. Spend against every cap (report-back 7)

The figures come from `PYTHONPATH=src python -m bima.llm.budget`, read 27 Nov 21:34 UTC (28 Nov 03:04 IST), with
no reservation open. The ledger's last event was 27 Nov 20:28 UTC, after every stream's paid runs. **No cap is
exceeded.**

| Cap | Cap $ | Spent $ | Left $ | Calls |
|---|---:|---:|---:|---:|
| R5 | 13.95 | 13.9477 | 0.0000 | 4,605 |
| reserve | 1.53 | 1.5271 | 0.0000 | 1,569 |
| claude_direct | 84.34 | 84.3396 | 0.0000 | 83 |
| oct22_trackA_untracked (estimate from tokens) | 30.00 | 30.0000 | 0.0000 | 1 |
| B3_ladder | 70.60 | 67.8205 | 2.7795 | 4,784 |
| B6_termrisk | 4.40 | 3.1991 | 1.2009 | 11,490 |
| B7_readers | 6.00 | 2.9178 | 3.0822 | 1,290 |
| B8_counterfactual | 4.00 | 0.8056 | 3.1944 | 394 |
| B4B5_docs | 10.00 | 0.0000 | 10.0000 | 0 |
| B5_r6_annotator | 5.00 | 0.3753 | 4.6247 | 25 |
| A1_advisor | 40.00 | **17.1343** | 22.8657 | 5,137 |
| A4A5_claims | 25.00 | 16.1593 | 8.8407 | 547 |
| demo_nov | 5.00 | 0.0000 | 5.0000 | 0 |
| reserve_nov | 30.00 | 26.9909 | 3.0091 | 2 |
| B2_frontier_arms (L10) | 40.00 | 27.2738 | 12.7262 | 4 |
| A1_voice_adapt (L11) | 20.00 | 4.7745 | 15.2255 | 33 |
| V2V3, demo, claude_direct_A | 0.00 | 0.0000 | 0.0000 | 0 |
| **Ledger total** | **389.81** | **297.2654** | 92.5489 | |

**All-time spend.**
* The reconciled figure is **$298.39**, at 27 Nov 18:30 UTC (S4). It is $18.00 before the ledger (S1), plus $250.39
  billed in the ledger, plus the $30.00 estimate.
* Since then the ledger has grown by $16.88, almost all of it `A1_advisor` (the step-5 evaluations, $16.87).
* **Final, reconciled: $315.27** = $18.00 + $267.27 billed + $30.00 estimate (HEADLINE S5). This is from
  `scripts/spend_reconciliation.py`, re-run 28 Nov; `reports/SPEND_RECONCILIATION.md` and
  `docs/paper/figures_data/spend_by_task.csv` were regenerated.
* By provider: Anthropic direct $244.67, OpenRouter $17.80 + $18.00, Sarvam $4.79.
* *Updated 28 Nov, after the A1 v2 and v3 runs:* **all spend recorded, all time $317.74** = $18.00 before the ledger
  + $269.71 billed + $30.00 estimate + $0.04 open reservations (calls stopped mid-flight); `A1_advisor` $19.58 settled
  + $0.04 reserved; `B6_termrisk` $3.20 (`reports/SPEND_RECONCILIATION.md`, re-run on `lead/integ` `b6b8d31`). The
  cap table above is the 27 Nov 21:34 UTC reading.
* There is no Anthropic console figure to check it against (owner item 6).

#### 8. What needs the owner, with the time each takes (report-back 8)

1. *Done 28 Nov:* **C3/C4 adjudication with Amey** (34 of 36 C4 labels settled, N-C4-6; C3 4 confirm, 1 differ, N-C3-1c). The decisions it raised were taken on 28 Nov and are built: (i) a typed "bill" is the total, room included; (ii) waiting-period lists and sub-limits are matched medically with a cited ICD-10 table (N-B3-11..13, N-B7-7, N-C3-1d, E5b); (iii) the pushed history is rewritten after the final report. *Done 28 Nov:* C3 00003 confirmed at 45,000.00 under the medical sub-limit (owner; N-C3-1e); B7 letters v2 re-priced (N-B7-8). *Settled:* the sheet's disease keywords mean the disease, not the literal word; both authors applied it when they adjudicated 00093 and 00003 (`OWNER_NOTE_HANDCHECKS.md`).
2. Optional: read the 27 regenerated letters (N-C7-4; only deterministic checks so far), **about 80 min**.
3. Optional: hand downloads for the scorecard (Care, Star and the others listed in `reports/W1_scorecard.md`), **about 20 min**.
4. Optional: real benefit illustrations for A7 (none obtained; N-A7-2), **about 30 min**.
5. The IRDAI Insurance Products Regulations 2024 PDF, for A7's minimum-cover check (now "not checked"), **5 min**.
6. The Anthropic console total, for the spend check (no provider-side Anthropic figure exists; S4), **5 min**.
7. Optional: CGHS 2025 city-tier lists (the basket uses CGHS 2020 Delhi/NCR × a price level), **10 min**.
8. Delete the stray `C:\Users\dc163\AppData\Local\Programs\Git\tmp_pkg.py`, **1 min**.
9. Optional: recompute any A7 IRR in a spreadsheet from `tests/data/ulip_irr_excel.json`, so the IRRs count as checked by hand and not only by Excel (`reports/A7_ulip.md`), **about 10 min**.

The required time was about 55–70 min (item 1, done); the three decisions in item 1 take about 15 min. With every
optional item it is about 3 h (161 min optional + 15 min decisions).

#### Where the lead prompt and the repository differ (the repository wins)

* **Section 5, item 1.** The expected C1 F1 was "about 0.91 / 0.83 / 0.62". From the counts it is 0.888 / 0.831 /
  0.607 (N-R6-10); the expectation came from the superseded hub P/R.
* **Section 5, item 3.** 122 / 123 is the 11 Nov run. After the Excl02 re-run it is 116 / 117; F1 is 0.996 either
  way (E5-F1).
* **Section 5, item 2.** LifeSpec recall on the same sample gives P 0.918, R 0.713, F1 0.803 on the current parser.
  The 43 / 50 = 0.86 figure was measured on the specs before `117f2fd` (N-B4-L2).
* **L6.** It asks for every coverage figure on the 110. The A3 market comparison still uses the 123 in-patient specs
  (N-A3T-1).
* **L9.** The 2020 guideline is supplied, but `docs/REGULATORY_FINDINGS.md` §5 still says only the 2016 edition is on
  disk. `PFG_2020_NOTE.md` finds no rule, so the decision (range kept) is unchanged.
* **HEADLINE G6 and G8.** They read 9 of 9 relations and 20 / 20 bugs. The repository has 13 relations (10 with a
  mutant test) and 23 reverts (G6b, G8b).
* **B6 thresholds.** The prompt expected per-flag thresholds to hand to `configs/term_flags.json`. None is supported,
  so nothing drops "provisional" (N-B6-12).

#### F1 table: every F1 in one place

Method, from `reports/F1_TABLE.md`:
* F1 = 2TP / (2TP + FP + FN), computed from counts (`bima.eval.f1`, tested on a hand-made example).
* Intervals are 95% percentile bootstrap, 1,000 resamples, over the unit named in each row.
* Micro pools the counts. Macro is the mean over classes with >= 5 positives; the others are listed and not averaged.
* "Agent-judged" means a Claude agent judged the truth, not a person.

| # | Result | Who / what | Averaging | TP / FP / FN | P | R | **F1 [95% CI]** | Unit (n) | Truth | Row / file |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | C1 / R6 policy reading, hosp21 | parser | micro, 15 fields | 126 / 44 / 119 | 0.741 | 0.514 | **0.607** [0.542, 0.670]; macro 0.563 | policy (21) | owner-reviewed silver | N-R6-10 |
| 1 | same | annotator A (Claude, a model) | micro | 207 / 14 / 38 | 0.937 | 0.845 | **0.888** [0.860, 0.915]; macro 0.874 | policy (21) | same | N-R6-10 |
| 1 | same | annotator B (Gemini, a model) | micro | 189 / 21 / 56 | 0.900 | 0.771 | **0.831** [0.761, 0.886]; macro 0.825 | policy (21) | same | N-R6-10 |
| 1 | C1 / R6, all25; hosp19 | parser / A / B | micro | in file | | | 0.597 / 0.873 / 0.798; 0.632 / 0.887 / 0.848 | policy (25; 19) | same | `results/r6_review.json` |
| 2 | LifeSpec, all fields of 49 documents | LifeSpec parser (`117f2fd`) | micro, 14 fields | 315 / 28 / 127 | 0.918 | 0.713 | **0.803** [0.771, 0.834]; macro 0.781 | document (49) | agent-judged | N-B4-L2 |
| 3 | A4 wrongful deductions, text, test, after Excl02 | product audit | micro | 116 / 0 / 1 | 1.000 | 0.991 | **0.996** [0.986, 1.000]; macro 0.996 over 5 categories (non-payable 0.980) | letter (123) | injected faults, synthetic | E5-F1 |
| 4 | B7 line items, strict, current heads | OCR+rules | micro | 14,515 / 912 / 941 | 0.941 | 0.939 | **0.940** [0.935, 0.945] | bill (200) | generator, synthetic | N-B7-5 |
| 4 | same | OCR+Haiku 5.5 / OCR+Flash-Lite / Haiku 5.5 vision | micro | in file | | | 0.946 / 0.946 / 0.936 | bill (200) | same | N-B7-5 |
| 4 | same | **Flash-Lite vision (default)** | micro | 14,554 / 877 / 902 | 0.943 | 0.942 | **0.942** [0.935, 0.949] | bill (200) | same | N-B7-5 |
| 4 | same | Sonnet 5.5 vision (poor only); true-line ceiling | micro | 4,900 / 252 / 252 | 0.951 | 0.951 | 0.951; ceiling 0.956 | bill (200) | same | N-B7-5 |
| 4 | B7 wrongful deductions, end to end (letters v2), stored | OCR+rules / **Flash-Lite vision** | micro | 104 / 37 / 103; 128 / 21 / 77 | | | 0.598 [0.496, 0.694]; **0.723** [0.635, 0.801] | bill (200) | same | N-B7-6 (letters v2 need re-pricing) |
| 5 | C4 positive agreement, Amey against Daksh, all 300 | two people | per flag | ambiguous 17/0/4; discretionary 9/3/2; undefined 22/5/8; hidden limitation 4/1/7; not a clause 23/4/1 | | | 0.895; 0.783; 0.772; 0.500; 0.902 | clause (300) | each other | N-C4-5 |
| 5 | B6 model against Daksh (test, 187) | retrained classifier | per flag; owner macro / micro | ambiguous 6/25/3; discretionary 5/5/1; undefined 18/66/2; hidden limitation 3/11/5 | | | 0.30; 0.62; 0.35; 0.27; **0.386 / 0.352** | clause | Daksh | `reports/B6_dicey_terms.md` R2 |
| 5 | B6 model against Amey (test, 183) | same | same | ambiguous 4/26/2; discretionary 4/6/2; undefined 14/70/1; hidden limitation 1/12/3 | | | 0.22; 0.50; 0.28; 0.12; **0.335 / 0.291** | clause | Amey | same |
| 5 | B6 model against adjudicated gold (test) | same | per flag; macro / weighted / micro (4 flags) | ambiguous 4/25/3; discretionary 5/5/2; undefined 20/64/2; hidden limitation 2/11/5 | | | 0.22; 0.59; 0.38; 0.20; **0.347** [0.229, 0.435] / 0.358 / **0.346** [0.258, 0.426] | clause (186) | adjudicated (Daksh and Amey, 28 Nov) | N-B6-8b, N-B6-9b |
| 6 | B6 on human labels, adjudicated, all 300 | retrained classifier | macro / weighted / micro | ambiguous 12/37/7; discretionary 9/5/3; undefined 32/100/2; hidden limitation 4/15/5 | | | 0.35; 0.69; 0.39; 0.29; **0.429** [0.344, 0.512] / 0.415 / 0.396 | clause (276) | adjudicated | `reports/B6_dicey_terms.md` R2 |
| 6 | *superseded:* B6 on human labels (interim gold), test | retrained classifier | per flag; owner macro / weighted / micro | 4/24/2; 4/5/1; 12/64/1; 1/11/2 | | | 0.24 / 0.57 / 0.27 (hidden limitation 0.13 listed); 0.359 / 0.324 / 0.292 | clause (183) | interim gold | N-B6-8, N-B6-9 |
| 6 | *superseded:* same, all 300 | same | owner macro / weighted / micro | | | | 0.445 / 0.392 / 0.352 | clause (272) | interim gold | `reports/B6_dicey_terms.md` R2-interim |
| 6 | B6 on silver-dev | retrained / first training | owner macro / micro | | | | 0.840 / 0.859; 0.830 / 0.854 | clause (1,311) | **two models' agreement**, not people | N-B6-13 |
| 6 | B6 baselines, test (adjudicated) | Sonnet 5.5 zero-shot / Claude pre-labels / Gemini pre-labels | macro / micro | | | | **0.393** / 0.378; **0.384** / 0.360; 0.288 / 0.272 (interim: 0.397 / 0.326; 0.354 / 0.286; 0.318 / 0.233) | clause (186) | adjudicated | N-B6-11b (interim N-B6-11) |
| 6 | B6 rule detectors, own flag (adjudicated) | D1 / D2 / D3 / D4 | per flag | 13/82/9; 1/0/6; 0/22/0; 2/6/5 | 0.14; 1.00; 0.00; 0.25 | 0.59; 0.14; –; 0.29 | 0.22; 0.25; 0 (no positives); **0.27** (interim: 0.18; 0.33; 0; 0.00) | clause (186) | adjudicated | N-B6-11b |
| 7 | A3 Terms to watch, dicey wording (= the B6 classifier); thresholds from human-label CV, none supported, so all "possible" | retrained classifier at 0.50 | per flag, micro | as row 5 | | | as row 5. With the A3 silver-dev thresholds used until 27 Nov, on the adjudicated test set: macro 0.333 / micro 0.343 (first training), 0.347 / 0.346 (retrained); interim gold: 0.341 / 0.284 | clause (186) | adjudicated | N-B6-13b, N-A3T-2 |
| 7 | A3 entailment (v3 health test), best prompted / best encoder | 3-shot Opus 5.5 / ModernBERT-large | macro over 3 classes | | | | **0.793** [0.754, 0.830] (ENT 0.769, CON 0.688, NM 0.923) / 0.727 [0.690, 0.761] (0.606 / 0.637 / 0.937) | example (794; award-clustered) | award texts | N-A3-8, N-A3-1; `reports/B2_A3_v3_results.md` §2 |
| 8 | A5 fact lock as a detector | lock | micro over 9 fault types; macro | 895 / 0 / 6 | 1.000 | 0.993 | **0.997** [0.994, 0.999]; macro 0.997 | letter (107 + 214 clean) | injected faults | N-A5-FL |
| 8 | A5 claim number from the settlement letter | reader | micro, one class | 174 / 0 / 0 | 1.000 | 1.000 | **1.000** [1.000, 1.000] | letter (347) | generator + 3 hand-written, synthetic | N-A5-CN |
| 8 | A6 upload reader, own layouts | health / life | micro | 116 / 0 / 0; 231 / 0 / 0 | 1.00 | 1.00 | **1.00**; **1.00** | schedule (30; 30) | synthetic | N-A6-2 |
| 8 | A6 upload reader, unseen wording | health / life | micro | 8 / 0 / 29; 22 / 0 / 52 | 1.00 | 0.22; 0.30 | **0.36** [0.26, 0.43]; **0.46** [0.40, 0.50] | schedule (10; 10) | synthetic | N-A6-2 |
| 8 | A1 eligibility filter, "not eligible" as the positive, after the age-0 fix | filter v. independent script; v. adjudicated truth | micro | 1,273 / 0 / 44 | 1.0 | 0.967 | **0.983** [0.973, 0.989]; **1.0** v. adjudicated (before the fix: 0.975 and 0.991, N-A1-3) | profile-policy pair (11,000; bootstrap over 100 profiles) | independent script / adjudicated | N-A1-3b |
| 8 | A1 intent routing in dialogues | router (same on every arm) | micro | explain 11/11, profile 151/151 | 1.0 | 1.0 | **1.0** | turn (162) | scripted dialogues, synthetic | N-A1-5 |
| 8 | A1 abstention (positive = abstain) | template / Haiku 5.5 / Sonnet 5.5 | micro | Haiku 136 / 101 / 14; Sonnet 133 / 77 / 17 | | | 0.712 / **0.703** / **0.739**; post hoc (scenario questions out of the negatives) Haiku 0.925 [0.869, 0.967], Sonnet 0.917 [0.863, 0.960] | question (350 × samples) | written questions, synthetic | N-A1-7 |
| 8 | A1 fact lock on natural first attempts | lock v. an independent checker | micro; macro (amount, clause, language, period) | 70 / 332 / 28 | 0.174 | 0.714 | **0.280** [0.227, 0.328]; macro 0.373 | reply (2,410) | independent checker (no LLM) | N-A1-12 |
| 8 | A1 fact lock on planted faults | lock | per type (8) | 960 / 0 / 0 | 1.0 | 1.0 | **1.0** each (an upper bound on recall: clear faults only) | reply (120 × 8) | planted | N-A1-13 |
| 8 | A1 v2 abstention, restated (scenario out of the negatives) | Haiku 5.5 | micro | 140 / 25 / 10 | | | **0.889** [0.826, 0.943]; as in step 5 0.737 | question (350 × 3) | written questions, synthetic | N-A1-18 |
| 8 | A1 v2 fact lock on natural first attempts | fixed lock v. independent checker | micro; macro (amount, clause, language, period) | 50 / 10 / 14 | 0.833 | 0.781 | **0.806** [0.731, 0.879]; macro 0.796 | reply (1,194) | independent checker | N-A1-19 |
| 8 | **A1 v3 abstention, restated (P8)** | Haiku 5.5 / template | micro | 143 / 351 / 7; 45 / 95 / 5 | 0.289; 0.321 | 0.953; 0.90 | **0.444** [0.360, 0.522]; 0.474 [0.380, 0.556]. As in step 5 (scenario among the negatives): 0.304 [0.236, 0.371] (143 / 648 / 7); template 0.367. Fails the 0.80 bar; the false alarms are field/Hindi items the keyword router misses (audit, 6.8) | question (500 × 3; template × 1) | written questions, synthetic | N-A1-25 |
| 8 | A1 v3 intent routing in dialogues | router | micro | explain 19 / 0 / 0, profile 180 / 0 / 0 | 1.0 | 1.0 | **1.0** | turn (199) | generated dialogues, synthetic | `results/a1_v3_eval.json` |
| 8 | A1 v3 fact lock on natural first attempts | lock v. independent checker | micro; macro (amount, clause, period; language 2 positives listed) | 25 / 17 / 13 | 0.595 | 0.658 | **0.625** [0.500, 0.737]; macro 0.594; planted 960 / 960 | reply (1,698) | independent checker | N-A1-26 |

**Not averaged** (fewer than 5 positives): A4 kind `W_prop_exempt_heads` (2 positives, both found); B7 head
`procedure` (no true line); B6 `conflicting` (0); A1 v3 lock `language` (2). B6 `hidden_limitation` had 3 test
positives on the interim gold and was left out; on the adjudicated gold it has 7 and is in the macro.

**Caveats.**
* The C1 silver is one person's review of the model annotators' disagreements.
* LifeSpec is agent-judged.
* A4 has no false positive, so its interval is too narrow, and its test set has been scored more than once.
* B7's "current" heads are post hoc, and letters v2 need re-pricing.
* B6 uses the adjudicated gold since 28 Nov (interim rows kept, marked superseded).
* A1 v3's abstention false alarms are the field/Hindi items whose accuracy fell for the template too; a post hoc audit
  is pending (`reports/A1_advisor.md` 6.8).
* The C4 positive agreement is symmetric.

---

## Track A

### Report N1: 11 November 2026 (November queue; A0 done)

#### 1. Done since last report

| Item | Commit | Tests | Evidence |
|---|---|---|---|
| Feature table of the November plan verified against the repository; `FEATURES.md`, `PROGRESS.md`, `TASKS.md` corrected (they were a month stale) | A0 merge | — | `FEATURES.md`, second table |
| A0.1 The engine applies the policy's exclusions | `14225bb` | 44 known-answer tests, all 18 IRDAI codes | `reports/A0_engine_fixes.md` §1 |
| A0.2 MR4, MR5, MR9, MR13 | A0 branch | each kills a planted mutant; 200/200 and 300/300 on the engine | `reports/A0_engine_fixes.md` §2 |
| A0.3 ICU path under test | A0 branch | 7 tests, 6 hand-computed | `reports/A0_engine_fixes.md` §3 |
| Exclusions bug added to the revert harness | A0 branch | 22/22 reverts caught | `scripts/verify_silent_bugs.py` |

#### 2. Numbers

**No existing headline number changed.** Measured: fixtures regenerated with
no content change; coverage scores identical for 133 of 133 policies.

New: thirteen metamorphic relations (was nine), all passing on 200 claims
(seed 11) and 300 claims (seed 7). Suite: 957 passed, 14 skipped (901 before
A0; the skips are data files absent from this clone).

#### 3. Not done, cut or overrun

- Mixed ward-plus-ICU stays: the engine treats them as all ICU. Pinned by a
  test, not fixed; the rule needs a primary source (`PARKING_LOT.md`).
- Clarity scores cannot be regenerated in this clone (no `data/raw`); the
  committed `results/v1_scores.json` is unchanged.

#### 4. Decisions made on my own

See `PROGRESS.md`, "Decisions made on my own (November)": seven, each with
its reason.

#### 5. Questions for the owner

1. **Should the V1 coverage score apply each policy's exclusions?** Today it
   pays the basket's maternity claim on policies that exclude maternity.
   Applying them changes **24 of 35** scored policies, each down by **4.00 to
   8.33 points**, all through that one claim.
   - (a) **Apply, and re-publish the scores (recommended).** The score claims
     to show what a policy pays; it should not pay an excluded claim.
   - (b) Leave the scores, and say on screen that exclusions are not applied.
   - (c) Drop the maternity claim from the basket.
2. **Which checkout is Track A's?** This session runs in the clone
   `Desktop/bima-sahayak`; the data, models, keys and Track B's worktree live
   in `Desktop/Minor Project_DakshAmey`.
   - (a) **Keep working in the clone and push through GitHub (what I am
     doing).** Nothing in the original is touched.
   - (b) Move Track A back to the original checkout.
   Either works; (b) removes the separate-ledger problem.

#### 6. Spend

None. No LLM call was made.

#### 7. How to run what exists now

```
. .\activate.ps1
python -m pytest tests/ -q
python prototype/app.py        # then http://127.0.0.1:8000
```

#### 8. Feature status

`FEATURES.md`, both tables, current as of this report. Rows changed: 1 to 8,
16 and 20 reworded to what the code does; 7 from "not started" to "in
progress, core built"; 8 and 20 updated for A0.

#### 9. Git

See the end of the latest Track A report for the last commit and push state.

#### `NEEDS-` lines waiting

Six `NEEDS-B` lines in `TASKS.md` under "NEEDS-B (November)": budget caps,
ICU in the synthetic generator, two parser items, stale documents, the
shared ledger.

### Report N2: 11 November 2026 (A2 done)

#### 1. Done since last report

| Item | Tests | Evidence |
|---|---|---|
| `PersonalPolicy`, schedule reader, personalised estimate (`src/bima/personal/`) | 96 | `reports/A2_personal_estimate.md` §1, §3 |
| Bill and estimate text to line items, with reconciliation (`src/bima/bills/lines.py`) | 25 | same, §3 |
| Six `/api/mypolicy` routes, fixtures, contract entries | 14 + 6 contract | `web/API_CONTRACT.md` |
| "My policy" screen, checked in a browser end to end | build and typecheck pass | `web/src/features/mypolicy/` |
| Evaluation on 30 synthetic users, and a test that the evaluation can fail | 11 | `results/a2_personal_eval.json`, §4 |
| Demo step with asserted figures | 8 | `DEMO_SCRIPT.md` "A2 · My policy" |
| `docs/LIMITATIONS.md` started | — | |

Commits `bc10a71` to the A2 merge on `main`; tag `v0.4-my-policy`.

#### 2. Numbers

New, all on **synthetic** users, schedules and hospital estimates (real parsed wordings):

- Users with every room's payout exactly right: **30/30**, Wilson 95% [0.89, 1.00].
- Room options exact: 90/90 [0.96, 1.00]. Schedule fields read: 157/157 [0.98, 1.00].
- "Expected" is an independent calculator, not a hand check. See question 3.

No existing number changed.

#### 3. Not done, cut or overrun

- A person's hand check of the 30 users (needs you).
- The schedule reader on real schedules (none exist in the project).
- PDF upload in the laptop demo: pasted text works; PDFs need a package the demo does not install.
- The pack screen still uses the typed-in policy; the personal-policy pack is an endpoint only.
- The procedure picker is not on the new screen (hospital estimate or one typed cost instead).

#### 4. Decisions made on my own

Five more rows in `PROGRESS.md`, "Decisions made on my own (November)".

#### 5. Questions for the owner (continuing the numbering)

3. **Will you hand-check the 30 synthetic users?** The plan asks for hand-checked
   expected outputs. Each user's schedule, hospital estimate and line-by-line
   working is in `results/a2_personal_eval.json`.
   - (a) **Check a sample of 10 (recommended)**: about an hour, and enough to
     catch a systematic error both calculators share.
   - (b) Check all 30.
   - (c) Accept the independent calculator and say so in the paper.
4. **Two Track A sessions are running.** A second session resumed from this
   conversation. We split the queue (this one: A2, A4; the other: A5, A3 step
   1, in `Desktop/bima-trackA-a5`). If that was not intended, stop one.

#### 6. Spend

None. No LLM call was made.

#### 7. How to run what exists now

```
. .\activate.ps1
cd web; npm ci; npm run build; cd ..
python prototype/app.py        # http://127.0.0.1:8000/#mypolicy -> "Load the worked example"
```

#### 8. Feature status

`FEATURES.md` rows 2, 4 and 5 changed; November table rows 4 and 5.

#### 9. Git

`main` pushed to `origin` after the A2 merge; see `git log -1`.

#### `NEEDS-` lines waiting

Nine `NEEDS-B` lines in `TASKS.md` (three new: the bonus field, the
specified-disease list, readable product names).

### Report N3: 11 November 2026 (A4 done)

#### 1. Done since last report

| Item | Tests | Evidence |
|---|---|---|
| Bill reader: text, text PDF, OCR with deskew (`src/bima/bills/`) | 59 | `reports/A4_claim_understander.md` §1 |
| Settlement letter reader, claim audit, three verdicts (`src/bima/claims/`) | 34 | §1, §2 |
| Claim pack: IRDAI Claim Form Part A, checklist, cover letter | 13 | §3 |
| Four `/api/claim` routes; confirmation enforced by the API | 10 + 5 contract | `web/API_CONTRACT.md` |
| "My claim" screen, checked in a browser | build passes | `web/src/features/claim/` |
| Evaluation on 200 synthetic claims, and a test that it can fail | 8 | §5, `results/a4_claims_eval.json` |
| Demo step with asserted figures | 7 | `DEMO_SCRIPT.md` "A4 · My claim" |
| Engine: `ClaimInput.room_days` | 2 | `tests/test_engine_icu.py` |

Tag `v0.5-my-claim`.

#### 2. Numbers

All on **synthetic** bills and letters, real parsed wordings, text reading,
test set of 140 (`reports/A4_claim_understander.md` §5):

| | Untuned first run | After eight fixes found on the dev set |
|---|---|---|
| Policy-should-pay exactly right | 26 / 140 = 0.19 [0.13, 0.26] | 140 / 140 [0.97, 1.00] |
| Bills reconciled | 0 / 140 | 140 / 140 |
| Wrongful deductions found | 97 / 124 = 0.78 | 122 / 123 = 0.992 [0.955, 0.999] |
| Flagged deductions truly wrongful | 97 / 98 | 122 / 122 [0.970, 1.00] |

The right-hand column is a second scoring of the test set, on a vocabulary
the fixes were fitted to. Quote both or neither. Image-reading numbers (60
images) are in §5.4 of the report.

No existing number changed. `room_days` is additive.

#### 3. Not done, cut or overrun

- Image readings on 60 images, not 600 (about 37 s of OCR an image).
- B7's reader not used (not ready); RapidOCR meanwhile.
- The appeal screen does not yet take A4's disputed items (A5's side).
- No DOCX or PDF export of the claim form (comes with A5's export library).
- No real bill or letter has been read.

#### 4. Decisions made on my own

Nine more rows in `PROGRESS.md`, "Decisions made on my own (November)".

#### 5. Questions for the owner (continuing the numbering)

5. **Should the engine's default exempt heads include investigations?**
   Where a wording has a proportionate clause and names no exempt heads, the
   engine scales investigation charges. IRDAI/HLT/REG/CIR/151/06/2020 clause 4
   kept "cost of diagnostics" out. That circular is listed as superseded in
   2024 and no replacement text was found.
   - (a) **Add investigations to the default (recommended).** It matches the
     regulator's last stated norm and errs towards the policyholder only
     where the wording is silent. I will first measure what moves.
   - (b) Leave the default; keep the note the audit now prints.
   - (c) Make it a per-insurer setting later, when more wordings state it.
6. **The deduction trail cites IRDAI/HLT/REG/CIR/193/07/2020 for non-payable
   items**, and the 2024 Master Circular lists that circular as superseded.
   The list of items is unchanged in the code; the citation may be stale.
   - (a) **Let me find where the non-payable lists now sit and update the
     citation (recommended)**, a half-day of primary-source reading.
   - (b) Keep the citation and add "as issued in 2020".
7. **Should someone confirm the claim form is still the form in force?** The
   2020 TPA Master Circular is the latest document found that carries it;
   later amendments were not checked.

#### 6. Spend

None. No LLM call was made. A4's writer is a template.

#### 7. How to run what exists now

```
. .\activate.ps1
cd web; npm ci; npm run build; cd ..
python prototype/app.py        # http://127.0.0.1:8000/#myclaim -> "Load the worked example"
```

#### 8. Feature status

`FEATURES.md` rows 3 and 8; November table row 6.

#### 9. Git

`main` pushed to `origin` after the A4 merge; see `git log -1`.

#### `NEEDS-` lines waiting

Eleven `NEEDS-B` lines (two new: B7's reader, the generator's oxygen mask),
and one to the other Track A session (A5 to consume `disputed_items`).

### Track A answers (plan Part 3)

**1. Every screen and API route that exists now.**

Screens (`web/src/App.tsx`): My policy (`features/mypolicy`, since A2), My claim (`features/claim`, since A4), Before admission (`features/estimate`),
Pre-authorisation pack (`features/preauth`), Policy scores
(`features/policies`), Insurer scorecard (`features/scorecard`), Switching and
porting (`features/porting`), After the bill (`features/adjudicate`). There
is no appeal screen.

Routes (`src/bima/api/router.py`):

| Route | What it does |
|---|---|
| `GET /api/health` | capabilities, model status, why anything is off |
| `GET /api/scenarios` | the four prototype claims |
| `GET /api/languages` | voice languages offered, and whether voice is available |
| `POST /api/adjudicate` | engine plus gate on one claim |
| `POST /api/entailment` | does an award's text support a hypothesis (offline model) |
| `POST /api/outcome` | calibrated base rate of the Ombudsman allowing a similar complaint |
| `POST /api/precedents` | BM25 over 1,356 health awards; ids and metadata only |
| `POST /api/procedures` | substring search over the CGHS and PMJAY schedules |
| `POST /api/estimate` | V0: five room choices for a typed-in policy |
| `POST /api/preauth` | W2: the pre-authorisation pack |
| `POST /api/mypolicy/library` | A2: find a parsed policy by UIN or name |
| `POST /api/mypolicy/schedule` | A2: read a schedule into personal fields, with page and line |
| `POST /api/mypolicy/wording` | A2: parse the user's own wording PDF in memory |
| `POST /api/mypolicy/hospital-estimate` | A2: a written estimate as lines to confirm |
| `POST /api/mypolicy/estimate` | A2: the estimate on the user's own policy |
| `POST /api/mypolicy/preauth` | A2: the W2 pack on the user's own policy |
| `POST /api/claim/bill` | A4: read the final bill into lines to confirm |
| `POST /api/claim/settlement` | A4: read the insurer's letter into deductions to confirm |
| `POST /api/claim/audit` | A4: what the policy should pay, and each insurer deduction's verdict |
| `POST /api/claim/pack` | A4: IRDAI claim form Part A, checklist, cover letter |
| `POST /api/appeal/eligibility` | V2: can the complaint go to the Ombudsman yet |
| `POST /api/appeal/letter` | V2: fact sheet, eligibility and one letter |
| `GET /api/policies/summary`, `POST /api/policies`, `POST /api/policy` | V1 scores: summary, list, one policy |
| `POST /api/scorecard` | W1 (Track B) |
| `POST /api/porting`, `POST /api/porting/policies` | W4 (Track B) |
| `POST /api/voice` | speech to text through Sarvam, or a reason it is off |

**2. How V2 retrieves precedents today.** It does not retrieve them.
`/api/appeal/letter` takes `precedents` from the request
(`src/bima/api/appeal.py`), and `bima.appeal.factsheet` keeps only those with
a real `case_no`, counting the ones it drops. A separate route,
`/api/precedents`, ranks 1,356 health awards with the BM25 index in
`models/bm25/` and returns ids and metadata only. No dense (B1) retriever is
wired into the product.

**3. Which model and settings V2 uses to draft letters, and tokens per
letter.** At the endpoint, none. `use_model` defaults to false; when true,
`_model_client()` looks for a `complete` method on the trained-model provider
(`api/models.PROVIDER`), which has none, so every letter served today is the
template. `bima.appeal.letters.draft` itself accepts a client, a model name
and `max_tokens=2000`, with two attempts before the template fallback. Token
use per letter: not recorded.

**4. Any LLM call in the product not behind the fact lock.** No. The only
LLM call path is `letters.draft`, whose output is checked by
`bima.appeal.factlock` on each attempt. A2 (`bima.personal`) and A4
(`bima.bills`, `bima.claims`) call no model; A4's cover letter is a template.
`/api/entailment` and `/api/outcome` are trained classifiers, and
`/api/voice` is speech-to-text.

**5. The demo setup on the owner's laptop.** Not measured in November.
`docs/LAPTOP_SETUP.md` has October figures from the lab PC, not the owner's
laptop: about 2 s to first response, about 300 MB for the engine and gate,
under 100 ms per adjudication; with the trained models, roughly 600 MB more
RAM while the entailment screen is open. Everything built in A0, A2 and A4
works offline with no keys. Keys are needed only for model-written letter
prose (not wired, see 3) and voice. `dist/bima-laptop.zip` is still the
October build and does not contain the A2 and A4 screens; A8 rebuilds it.
Peak memory with every November screen: not recorded.

---

## Track B

### Report 1: 14 October 2026 (after B1, B2, B3 and the offline models)

The four T1 documents are complete and on `main`:
**`docs/EXPLAINED.md`** (all ten sections), **`docs/INVENTORY.md`** (with
`docs/INVENTORY_FILES.md`, per-file hashes), **`docs/PAPER_FACTS.md`** (all
nineteen items and the five questions, with `docs/prompts/` as the prompt
appendix) and **`reports/HEADLINE_NUMBERS.md`**. Read EXPLAINED first; it
opens with the three findings below.

**Three findings change what the paper can claim.**

1. **The A3 health test set overlaps its training set.** One Ombudsman book is
   in the corpus twice under different filename casing; the copy is a test
   document and the original a train document. 212 of 353 test examples (60 of
   99 awards) have premises that are in train. Re-scored on the 141 clean
   examples, fine-tuned encoders still beat Gemini prompting, but **none beats
   zero-shot Claude Haiku** with an interval clear of zero (ModernBERT 0.755
   [0.672, 0.824] vs Claude 0.705 [0.601, 0.801]). "Fine-tuning beats prompting
   decisively" is withdrawn in that form. The life split is clean. B2 is
   mildly affected (0.847 → 0.827 without the duplicate); its calibration
   finding stands.
2. **The B4 gate's +38/+42 points come from flag-and-replace with the
   engine's answer, which is also the answer key.** The result shows a checker
   that flags wrong drafts and never right ones; it is not a repair available
   without the engine. The paper should say so in the sentence that quotes it.
3. **There was never a held-out tuning set for the LLM experiments.** Every
   one uses a prefix of the same seed-11 claim sequence (12 ⊂ 26 ⊂ 100 ⊂ 150 ⊂
   200), and prompts and token limits were adjusted on claims that are inside
   every later test set.

#### 1. Done since last report

| Item | Commit on `main` | Tests | Evidence |
|---|---|---|---|
| B1 read-only drafting | `f265dee` | — | the four documents |
| Harness restores files byte-for-byte (was dirtying ~15 files per run on Windows) | `32a2680` | 20/20 then 21/21 bug reverts caught | `scripts/verify_silent_bugs.py` |
| **B2 budget ledger** `src/bima/llm/budget.py` | `71b9629` | 24 new tests (40-thread race: exactly 12 of 40 granted) | `tests/test_budget.py`; usage in `PROGRESS.md` |
| A3 leakage audit | `524a3d3` | — | `scripts/audit_a3_leakage.py`, `results/a3_leakage_audit.json` |
| Gate soundness sweep (the "560 claims" the reports cited had no test) | `9eca2cf` | — | `results/gate_soundness.json`: 0/560, 0/4,000 |
| **Bug 21** fixed (merge wiped the Phase 2 tables) and Phase 2 regenerated, no API | `44aaa15` | `tests/test_paper_tables.py`; 21/21 reverts | `results/phase2_tables.json`, `results/paper_tables.json` |
| **Offline demo models** (Track A's request) | `ec1423f` | `tests/test_outcome_artifact.py` | `models/MANIFEST.json`, `models/build_records/` |
| PAPER_FACTS, prompts appendix, corpus counts | `354ceed` | — | `docs/PAPER_FACTS.md`, `results/corpus_counts.json` |
| Figure data and failure examples | this merge | — | `results/figures/`, `results/failure_examples.md` |
| EXPLAINED complete, HEADLINE_NUMBERS current | this merge | — | |
| PERMISSIONS row 10 corrected, INVENTORY lists the models | this merge | — | |

Suite on the merged tree: **606 passed, 8 skipped** (the skips are
data-dependent tests in a worktree without `data/processed`), ruff clean,
**21 of 21** bug reverts caught.

#### 2. Numbers (new or changed)

| Number | Old → new | n / interval | Why | File |
|---|---|---|---|---|
| A3 health, fine-tuned macro-F1 | 0.773–0.839 → **0.668–0.755** (clean) | 141 ex, 39 awards; e.g. ModernBERT [0.672, 0.824] | test/train overlap | `results/a3_leakage_audit.json` |
| A3 health, zero-shot Claude | 0.670 → **0.705** (clean) | [0.601, 0.801] | same | same |
| Encoders vs Claude prompting | "decisively better" → **0 of 10 differences exclude zero** | paired, award-clustered | same | same |
| InLegalBERT + CNLI − InLegalBERT | not significant (adj. p 0.18) → **+0.059 [+0.009, +0.109]** on clean | 141 | same | same |
| B2 LightGBM + TF-IDF | 0.847 → 0.827 without the duplicated book (point) | 2,032 | duplicate in folds 3 and 4 | `runs/b2/predictions.json` |
| Gate false alarms | "0 of 560" (no test) → **0 of 560 and 0 of 4,000** measured | Wilson upper 0.68%, 0.096% | now has a file | `results/gate_soundness.json` |
| Gate width | median 0.0000 → + IQR **0.140**, bimodal by room breach | 176 | recomputed per claim | PAPER_FACTS item 12 |
| Life "ContractNLI helps, adj. p 0.0062" | unchanged number, **caveat**: three seeds pooled as n = 1,245 | 415 | the same items counted thrice | PAPER_FACTS Q3 |
| Total awards, life distinct | 11,557 → **11,556** | — | one id in both files | `results/corpus_counts.json` |
| API spend to date | reports 00+04+05 = $17.27 → **$18.00** (ledger) | — | reconciled | PAPER_FACTS item 9 |
| GPU hours | not recorded → **4.78** | — | summed from run files | PAPER_FACTS item 9 |
| B4 "₹20–870", "₹16,970" | → **not reproducible** from stored files | — | runner kept 3 violations per claim | `results/failure_examples.md` |
| B4 calls | 1,500 → **1,600 made** (100 uncounted) | — | counter bug (bug 12 pattern) | PAPER_FACTS item 7 |

#### 3. Not done / cut / overrun

- B4–B12 (V1 step 1 onward) are next; nothing cut. T1 took longer than the
  plan's one day because the facts did not match the reports in more places
  than expected; every mismatch is written down rather than smoothed over.
- The A3 leak is **measured, not fixed**: fixing it means re-splitting a test
  set (plan §7). See question 1.

#### 4. Decisions made on my own

- Built the offline models (Track A agreed in `TASKS.md`); entailment seed 0
  chosen before training, not by score.
- Shipped LightGBM (metadata) for B2, not + TF-IDF: TF-IDF's gain is not
  established and metadata features can be computed from a demo user's input.
- Trained the demo entailment model on the original split, so it is the
  evaluated recipe; recorded both full (0.8192) and clean (0.6818) scores.
- Kept complainant names, policy numbers and award text **out** of the BM25
  index (no redaction exists).
- The live spend ledger is gitignored (both worktrees write it in the main
  checkout); it should be copied with each backup bundle.
- Changed my merge method to `git push . branch:main` after finding Track A's
  checkout on a slice branch (no harm done: git refused the one unsafe
  attempt, and their branch is intact).

#### 5. Questions for the owner

1. **A3 health leak: re-split or report the clean subset?**
   - (a) **Recommended:** deduplicate the corpus by text, re-split A3 health by
     document so no book is on both sides, retrain the five encoder arms × 3
     seeds (~1.5 GPU hours, free) and re-run the four prompted arms on the new
     test set (~$1.30, which needs a budget line: there is no cap for it; I
     suggest the reserve). The paper then has clean numbers with full power.
   - (b) Report only the clean-subset re-scoring (no cost; 141 examples, wide
     intervals).
   - (c) Both: (b) now, (a) for the camera-ready.
2. **Deduplicate `awards.jsonl`** (2,629 duplicate rows plus 167 health awards
   under two ids)? Recommended yes, keeping the old counts as superseded. It
   changes corpus counts and B2's n.
3. **Publish the demo model weights (422 MB) as a GitHub Release** on the
   private repo so `scripts/fetch_models.py` can download them? Recommended
   yes. The plan lists "publish a release" as ask-first.
4. **Build the redaction pass now?** No release or snippet view is possible
   without it. Recommended yes, as a half-day Track B task before W1/W5 use
   award text.
5. **Delete `data/raw/_browser_profile/`** (the crawler's browser profile,
   with saved logins and cookies; gitignored)? Recommended yes. Deleting data
   is ask-first.

#### 6. Spend

| Task | Cap | Spent | Remaining |
|---|---|---|---|
| R5 | $14 | $0.00 | $14 |
| V2V3 | $5 | $0.00 | $5 |
| demo | $3 | $0.00 | $3 |
| reserve | $3 | $0.00 | $3 (ask first) |

Pre-top-up spend, reconciled: $18.00 (PAPER_FACTS item 9).

#### 7. How to run what exists now

```
set PYTHONPATH=src & python -m bima.llm.budget          # spend and headroom
python scripts/audit_a3_leakage.py --data-root <checkout with data/processed>
python scripts/build_demo_models.py manifest             # verify model hashes
```

#### 8. Feature status (Track B rows; full table in `FEATURES.md`)

| # | Feature | Planned as | Status |
|---|---|---|---|
| 2 | Read the policy | V1 step 1 | not started (next) |
| 3 | Read the bill | R7, synthetic only | not started |
| 13 | Rebroking | W4 | not started |
| 15 | Insurer scorecard | W1 | not started |
| 19 | Our own benchmarks | R1 | in progress (HEADLINE_NUMBERS current) |
| 6 | Fight denials: entailment, win chance, precedents | models for V2 | **models built** (`ec1423f`); surfaced by Track A |

#### 9. Git

Last Track B commit on `main`: see `git log` after this merge (pushed to
`origin`, private repo `dakshbillcut/bima-sahayak`). Branches pushed:
`trackB/t1-finish`, `trackB/demo-models`, `trackB/b3-docs`.

### Report 2: 14 October 2026 (B4 to B10, and the owner's seven decisions; B11 waits on the demo)

**Your seven decisions of 14 Oct, carried out.**

| # | Decision | Done | Result |
|---|---|---|---|
| 1 | Re-split A3 health by book, retrain, re-run prompted | yes: split locked before training (`cc5ff4f`) | Encoders 0.81–0.84 beat zero-shot Claude 0.70 (+0.11 to +0.14, all clear of zero). **3-shot Claude 0.83 matches them.** By book the ranking reverses, and the clean-141 check shows no encoder ahead of Claude, so "fine-tuning beats prompting" is not supported in general (`reports/A3_resplit_results.md`). Only 2 test books: recorded in the design in advance |
| 2 | Deduplicate the award corpus | yes (`953ee9f`) | 15,305 distinct awards (was 18,444 rows); old counts superseded. **My mistake on the way**: a bug overwrote the kept originals; both were recovered byte for byte from the DuckDB copies (bug 26) |
| 3 | Models as a private GitHub Release | yes: `models-v1` | `fetch_models.py` (token from env, gh or Git Credential Manager) downloaded all 6 files on this PC with sha256 checks against a manifest in git; a tampered file is rejected. LAPTOP_SETUP login text sent to Track A (NEEDS-A) |
| 4 | Redaction pass, P/R on 50 hand-checked awards | yes (`373929a`) | On a fresh 50 it was never tuned on: span recall **0.835** [0.798, 0.866], char precision 0.790. **Labels by five blind Claude agents, not a human.** About one mention in six leaks: human review needed for any release |
| 5 | Delete the crawler's browser profile | yes | `git log --all` shows it was **never committed**; 213 MB deleted |
| 6 | Fresh-claims re-run of A1/B4, estimate first | **estimate sent, waiting for your budget choice** | Runner frozen and committed (`87a0f31`), never run: $3.51 ($4.04 with margin). $2.18 is available without touching Track A's caps |
| 7 | B4 as detection, +38/+42 as an upper bound | yes (`a0144db`) | Gate flags 38/53 wrong Claude drafts and 42/48 wrong Gemini drafts, 0/99 right ones |

**Five things to know first.**

1. **R3 reverses a null.** On Qwen2.5-3B the published order of Ombudsman
   awards is favoured beyond an equally coherent control (pre-registered
   t-test: t = +2.65, p = 0.0105, 56 sequences). On 0.5B it was null
   (p = 0.21). The result survives dropping the 5 sequences that contain a
   duplicated award (p = 0.025, post-hoc). The paper's "no evidence of
   contamination" needs the replacement wording in
   `reports/R3_exchangeability_3B.md`. Claude shows no sign of memorisation:
   its guided-completion gap at n = 200 is −0.0051 [−0.0084, −0.0018].
2. **R5: on Claude, the method that moves with wording is "direct", and the
   reason is format, not skill.** Four of five paraphrases of "digits only"
   make Claude work the claim through anyway: 10 of 10 inspected answers
   begin "Let me work through this claim step by step". So "direct" scores
   51–60%, like CoT, against 2.0% for v0, and a re-run of v0 confirms the
   2.0%. PAL is stable at 82.0–86.0% across all five wordings.
3. **The 01:43 interruption cost data, and I made two mistakes that cost
   more.**
   * The machine slept or the session ended, killing R3 and R5 mid-run. The
     runners wrote nothing until the end, so $7.83 of R5 calls survive only as
     console rates (bug 22).
   * My PAL budget was set too low, so 81 calls were never sent; the runner
     printed this as "unparsed" (bug 23).
   * A data-path change I made crashed the guided-completion run at its final
     write, losing its per-award rows (fixed in `91b6b70`).
   * All three are fixed and tested. The interrupted runs either re-ran in
     full or are reported from their logs, with that provenance stated.
4. **W1 now uses insurers' own returns**, every total re-checked. FY2024-25
   health claims repudiated range from 1.6% to 7.4% of claims settled or
   repudiated across six insurers. These are not comparable across books, and
   nothing is ranked. Care Health's and Star Health's figures are **held
   back** for you (question 1).
5. **W4 is complete.** For a policy you hold and one you are considering it
   shows:
   * the window from each policy's own clause, and what carries over;
   * the remaining waits;
   * a dated checklist;
   * both policies' V1 scores, and what you would pay on each of the 12
     basket claims, side by side and never ranked.

#### 1. Done since last report

| Item | Commit on `main` | Tests | Evidence |
|---|---|---|---|
| **V1 step 1**: 133 health specs, all executable, field precision 0.92 | `221f593`, `9ca2455` | `test_wording_spec.py` (27) | `reports/V1_step1_parse.md` |
| W1 walking skeleton, then **insurer disclosures** | `c9efb07`, `c50702c`, `92a24f6` | `test_scorecard_*` (41 incl. reconciliation re-checks) | `reports/W1_scorecard.md` |
| R4: 0 of 56 uncertain CIS are health | `ea465f4` | — | `reports/R4_uncertain_cis.md` |
| R8: 13 links, precision 5/13; Phase 6 stays descriptive | `5f2bf85` | — | `reports/R8_product_linking.md` |
| W5 research: red flags in 7,450 life awards | `6272d30` | — | `reports/W5_misselling_research.md` |
| **W4** porting advisor, then V1 scores, basket and checklist | `06496da`, `62eab94`, `a17b5a1`, `5d2ac95` | `test_porting*.py`, `test_api_porting.py` (25) | `reports/W4_porting.md` |
| **R7** synthetic bill reading | `bc04c7f`, `25551ac` | — | `reports/R7_synthetic_bill_reading.md` |
| Runners keep what they paid for; unsent calls flagged; guided write fixed | `a05c24e`, `b0bb723`, `91b6b70` | `test_run_paths.py` | EXPLAINED bugs 22–23 |
| **R3** exchangeability at 3B | `db4f28e` | — | `reports/R3_exchangeability_3B.md` |
| **R5** prompt sensitivity and guided completion | `7d0ca27` | — | `reports/R5_prompt_sensitivity.md` |
| **R2** life ladder with recent awards | `2c4a387` | — | `reports/R2_life_recent.md` |
| HEADLINE_NUMBERS, PAPER_FACTS, EXPLAINED (bugs 22–25), FEATURES rows | `8ce8195`, `0295fde`, `69c647b`, `191c01c` | — | |

Suite on the merged tree: **824 passed, 8 skipped**; the silent-bug harness verifies **21 of 21** reverts (bugs 22–27 are documented, not yet in it).

#### 2. Numbers (new or changed)

| Number | Old → new | n / interval | File |
|---|---|---|---|
| Exchangeability excess, open model | 0.5B t = +1.26, p = 0.21 → **3B t = +2.65, p = 0.0105** | 56 seq.; p = 0.025 without duplicates (post-hoc) | `results/exchangeability__Qwen-Qwen2-5-3B.json` |
| Claude guided-completion gap | −0.0030 (n = 115) → **−0.0051** (n = 200) | [−0.0084, −0.0018] | `results/logs/r5_guided.log` |
| Claude paraphrase range | not measured → direct **58 pts**, CoT 11, PAL **4**, structured 1 | 150 per cell | `reports/R5_prompt_sensitivity.md` |
| PAL @ Claude, v4 wording | — → **86.0%** | [79.5, 90.7] | `runs/a1_scaled/n150_r1_v1_anthropic_from-v4_pal.json` |
| Health specs | 76 executable → **133** (123 in-patient) | field precision 0.92 [0.81, 0.97] | `results/v1_step1_parse.json` |
| W1 repudiated share, health, FY25 | not available → **1.6%–7.4%** (6 insurers) | counts, every block's totals pass | `results/w1_scorecard.json` |
| R7 bills fully read (synthetic) | not run → 56 / 36 / 17 of 60; post-hoc deskew 56 / 55 / 49 | 60 bills | `results/r7_synthetic_bills.json` |
| R2: ContractNLI effect, life (old test) | Phase 7 +0.021 to +0.043, none resolved → bert-base **+0.050**, InLegalBERT **+0.030**, legal-bert **−0.025**, ModernBERT +0.024 (unresolved) | 415 ex., award-clustered | `results/r2_life.json` |
| A3 health on the re-split | Phase 2 0.77–0.84 (leaky) → encoders **0.81–0.84**, zero-shot Claude 0.70, **3-shot Claude 0.83** | 351 ex., 107 awards, 2 books | `results/a3_v2.json` |
| Redaction, held out | none → span recall **0.835** [0.798, 0.866] | 50 awards, 466 occurrences | `results/redaction_eval_test_373929a.json` |
| Awards, distinct | 15,814 ids → **15,305** after deduplication | — | `results/award_dedup.json` |

#### 3. Not done / cut / overrun

- **B11 (R6, the second annotator) waits for the demo**, per the plan.
- The Ombudsman's 2024-25 annual report is scanned images with no text, so it
  was not OCR'd; only 2023-24 is used.
- NL-45 grievances were read but not put on cards (not split by line of
  business).
- Some per-claim and per-award records were lost to the interruption and the
  write crash. Every affected figure says it comes from a console log.

#### 4. Decisions made on my own

- Held back Care Health's and Star Health's NL figures: source permission
  unclear (question 1).
- Kept the $0.33 reserved for calls killed at 01:43 as counted, since they
  may have been billed.
- Re-ran PAL v4 inside the R5 cap instead of asking for the reserve, once
  guided completion turned out cheaper than projected.
- Added the R7 deskew reader and the R3 duplicate check after seeing results,
  and labelled both post-hoc. The pre-registered results stay primary.
- Ran a keep-awake helper while jobs ran; it changes no power settings.
- Copied the downloaded disclosures (175 MB, 31 files) into the main
  checkout's gitignored `data/raw/disclosures`, beside the other raw sources.
- **A protocol slip:** one merge command ran against Track A's checkout while
  it was on their slice branch. Git refused it and their branch is intact
  (checked against the reflog). Merges are now gated on the branch name.

#### 5. Questions for the owner

1. **Care Health and Star Health NL figures: use them?** Both files are
   allowed by robots.txt, and both are disclosures IRDAI requires insurers to
   publish. But Care's main site refuses automated access, and Star's files
   were on an unbranded CloudFront host. Recommended: yes for Care, since the
   file host is Care's own `cms.careinsurance.com`; for Star, download the
   files by hand from `starhealth.in` and compare hashes first.
2. **R3 replication?** One more open model of another family, for example
   Llama-3.2-3B, takes about 1 GPU hour at no cost. Recommended yes, before
   the paper leans on R3.
3. **IRDAI primary sources.** `irdai.gov.in` disallows automated access, so
   W4 relies on each policy's own portability clause. Could you download the
   health master circular by hand, so W4 can cite it beside the clauses?
4. **Has the demo happened?** B11 (R6) starts only after it.
5. **Item 6 budget.** The full fresh-claims run needs $4.04 with margin and
   $2.18 is available. Options:
   * **(a)** take about $1.90 from Track A's demo cap or raise the total cap
     (recommended);
   * **(d)** 100 claims and no structured JSON on Claude: about $2.20, roughly
     2 cents short.

   Which?

#### 6. Spend

| Task | Cap | Spent | Remaining |
|---|---|---|---|
| R5 | $14 | **$12.96** (+ $0.33 reserved, unsettled) | $0.71 |
| V2V3 | $5 | $0.00 | $5 |
| demo | $3 | $0.00 | $3 |
| reserve | $3 | **$1.53** (A3 prompted arms, owner-approved) | $1.47 |

GPU since report 1:
- R3: about 0.65 h, plus a killed first run of 0.7 h.
- R2: 3.6 h.
- A3 v2 retraining: about 1.2 h.
- R7: CPU only.

#### 7. How to run what exists now

```
python scripts/build_scorecard.py && python scripts/make_scorecard_fixture.py
python scripts/make_porting_fixtures.py
python scripts/extract_disclosures.py                      # W1 returns, ~2 min
PYTHONPATH="vendor/r7;src" python scripts/r7_synthetic_bill_reading.py
python scripts/run_exchangeability.py --model Qwen/Qwen2.5-3B --sequences 60 --shuffles 100 --run-length 12 --resume
```

#### 8. Feature status (Track B rows; full table in `FEATURES.md`)

| # | Feature | Planned as | Status |
|---|---|---|---|
| 2 | Read the policy | V1 step 1 | **done** (handed to Track A; V1 steps 2–4 merged by A) |
| 3 | Read the bill | R7, synthetic only | in progress: measured on synthetic bills; no upload path |
| 13 | Rebroking | W4 | **built (workaround)**, awaiting route registration (NEEDS-A) |
| 15 | Insurer scorecard | W1 | **built (workaround)**, awaiting route registration (NEEDS-A) |
| 19 | Our own benchmarks | R1 | current: HEADLINE_NUMBERS updated after R3, R5, W1, V1 |

#### 9. Git

All Track B work is on `main` and pushed to `origin`
(`dakshbillcut/bima-sahayak`, private). Release `models-v1` holds the demo models.

### Report 3: 11 November 2026 (November plan: B1 done, B2 training running)

#### 1. Done since last report

| Item | Commit (branch `trackB/nov-b1`, merged to `main`) | Tests | Evidence |
|---|---|---|---|
| **B1 ledger:** November caps ($200), October tasks closed at what they committed, prices recorded in the ledger with source and date | `2f09614` | `test_budget.py` (28), `test_ledgered_client.py` | `python -m bima.llm.budget`, `python -m bima.llm.budget prices` |
| **Recovered:** fresh 300-claim holdout (22 Oct, never committed or reported); three A3 v2 batches never collected ($25.80 held, $5.84 actual) | `818044b` | — | `results/holdout_v2.json`, `results/a3_v2_claude_models.json` |
| **B1 answers**: all 16 questions (below), with the read-only scripts that reproduce them | this report | — | `scripts/b1_facts/`, `reports/B1_policy_specs_133.md` |
| **B2 split, design, training code**, all before any training | `4d1c678`, `c1321c4` | `test_neardup.py` (6), `test_train_select.py` (5), `test_locked_splits_v3.py` (4) | `reports/B2_design.md`, `results/a3_v3_split.json` |

Suite on the merged tree: **982 passed, 8 skipped**; ruff clean; the silent-bug harness passes.

#### 2. Numbers (new or changed)

| Number | Old → new | n / interval | File |
|---|---|---|---|
| Fresh holdout, exact match (seed 20261231) | not reported → Sonnet 5.5 0.98–1.00, Opus 5.5 0.98–1.00, Haiku 5.5 0.91–0.97, Haiku 4.5 direct 0.017 / PAL 0.870, Gemini Flash-Lite direct 0.007 / PAL 0.440 | 300 claims, old generator | `results/holdout_v2.json` |
| A3 v2, Claude 5.5 prompted (macro-F1, zero-shot / 3-shot) | — → Haiku 0.734 / 0.770, Sonnet 0.782 / 0.804, Opus 0.780 / 0.809 | 351 ex., intervals in B2 report | `results/a3_v2_claude_models.json` |
| Total GPU hours (training loops) | 4.78 → **9.30** | measured from run files | `scripts/b1_facts/secs.py` |
| Outcome-known rate, main corpus | 67.8% (pre-dedup) → **69.7%** | 4,716 / 6,767 | `scripts/b1_facts/counts.py` |
| Health duplicates removed by the 14 Oct dedup | "none" / "167" → **384** | — | `data/processed/award_duplicates.jsonl` |
| V1 detector precision D3, D4 | 50/50 each → **not a precision estimate** (circular check) | — | `scripts/check_detector_precision.py` |
| A3 health v3 split | — → test 794 ex. / 229 awards / 5 books; dev 513 / 152 / 5; train 1,850 / 556 / 9; 16 near-duplicate awards removed | MDE ≈ 0.08 macro-F1 | `results/a3_v3_split.json` |

#### 3. Not done / cut / overrun

- **B2 is running**, not done: the GPU sweep and final training were started at about 18:15 IST (about 5–6 h; first run took about 2 min). The test phase and the prompted arms come after the chosen learning rates are committed.
- **B3 to B10 not started.** B4 and B9 each need something from you (questions 1 and 2).
- **Spend not reconciled with either console.** This machine has no console access (question 4).

#### 4. Decisions made on my own

- **Old ledger tasks closed, not deleted.** Their history stays in every summary, and a call charged to one is refused with a message naming the new tasks.
- **B2's prompted arms (about $5) go to `B3_ladder`.** The plan gives B2 no API cap, and N5 groups "re-run the main LLM comparisons" with B3.
- **B2 v3 rather than reusing v2.** v2 had 2 test books, an unused dev set and no near-duplicate check. v2 stays and is reported beside v3.
- **Two-phase B2 training.** Sweep weights are not kept: 52 GB of disk is free, and 45 sweep models would not fit. Seeds 0–2 are retrained in the final phase.
- **The 22 Oct A3 v2 batches were collected without submitting the planned Fable 5.1 batch.** That would have been about $28 of new spend under a closed cap.
- **Another Claude session was also acting as Track B in the same worktree.** You decided it stands down. A corrected learning-rate tie test found in `tests/test_train_select.py` after a restart (author unknown: it or me) was checked and kept.
- **Track A pushed A0 while I worked.** I rebased on it and re-measured the metamorphic relations: 13 now, all passing.

#### 5. Questions for the owner

1. **B4 needs IRDAI's lists, downloaded by hand.** `irdai.gov.in` disallows automated access in robots.txt. I have not opened the site, so please treat these as navigation paths, not verified URLs. Into `data/manual/irdai/`, as PDF or Excel exactly as published:
   - (a) the **list of registered insurers** (life, general, standalone health; under "Insurers" or "Regulated Entities");
   - (b) the **list of approved health insurance products with UINs**, including withdrawn ones (under "Products" → "Health" / "Non-Life", often by financial year);
   - (c) the **list of approved life insurance products with UINs**, including withdrawn ones (under "Products" → "Life");
   - (d) if offered, the **health master circular** (asked in October for W4).

   Please name each file with the page title and the date you downloaded it. Until then I build the census from insurers' own product pages.
2. **B9: where should the award corpus be published?** Options: (a) a public Hugging Face dataset under your account; (b) a release on a public GitHub repository. I recommend **(a)**: datasets of this size are normal there, it has a dataset card for the datasheet, and its takedown flow is standard. I will prepare everything meanwhile and publish nothing until you answer. N3's professor permission also needs recording in `docs/PERMISSIONS.md`: who gave it, when, and in what form.
3. **B2: add Sonnet 5.5 and Opus 5.5 prompted arms on the v3 test?** Opus 5.5 3-shot (0.809) is now the strongest prompted baseline on v2, so leaving it out would weaken the comparison. Cost for 3 runs × 2 arms via Batches is about $12 (Sonnet) and $25 (Opus). Options:
   - (a) both, 3 runs (about $37);
   - (b) **Opus 5.5 3-shot only, 3 runs (about $12)** (recommended);
   - (c) neither.
4. **Console reconciliation.** Please read off total spend since 13 Oct on the Anthropic console and on OpenRouter, so section 8 of the answers can be reconciled.
5. **Gemini and Sarvam keys.** `.env` has neither. All Gemini use so far went through OpenRouter. B5's second annotator ("Gemini credits first") needs either a `GEMINI_API_KEY` or permission to use OpenRouter credit.
6. **Carried from October:** Care Health and Star Health NL figures for the scorecard (B4 step 5 extends it to every insurer). Recommendation unchanged: yes for Care; for Star, download by hand and compare hashes.

#### 6. Spend

| Task (November caps) | Cap | Spent | Remaining |
|---|---|---|---|
| all eight November tasks | $200 | $0.00 | $200 |
| October tasks (closed) | — | $99.49 settled + $0.33 open | — |
| outside the ledger (Track A model ladder, 22 Oct, computed) | — | ≈ $30.05 | — |

Today's only API activity was **collecting** the A3 v2 batches already submitted on 22 Oct ($5.84, charged to the closed `claude_direct`). GPU: B2 running.

#### 7. How to run what exists now

```
python -m bima.llm.budget            # spend and headroom; add "prices" for the price records
BIMA_DATA_ROOT=<data checkout> python scripts/run_a3_v3.py sweep|final|test
BIMA_DATA_ROOT=<data checkout> python scripts/b1_facts/counts.py   # and the other B1 fact checks
```

#### 8. Feature status (Track B rows)

Unchanged since Report 2. No Track B feature row moved today; B2's model feeds feature 14 when it lands.

#### 9. Git

`trackB/nov-b1` rebased on `origin/main` at `7a7fad0` (Track A's A0), suite run, merged to `main` and pushed. GPU job output stays in the worktree's gitignored `runs/` until B2's report.

### Report 4: 13 November 2026 (B2 to B10 since Report 3; working paper)

**KIT READY lines** (the owner's C-numbered checklist is not in the repository, so each line names the check; please map them):

- KIT READY: engine hand calculation, 40 claims, two people (B3 step 6) at `tools/handcalc/index.html`
- KIT READY: dicey-term gold labels, 300 clauses, two people (B6 step 4) at `tools/term_review/index.html`
- KIT READY: A3 label check, 200 test examples (B8 kit 1) at `tools/b8_a3_labels/index.html`
- KIT READY: rule-detector precision, 4 × 50 hits (B8 kit 2) at `tools/b8_detectors/index.html`
- KIT READY: retrieval relevance, 50 queries / 1,099 pairs (B8 kit 3) at `tools/b8_relevance/index.html`
- KIT READY: R6 policy-spec silver set, annotator A pack for your Cowork session at `tools/r6/ANNOTATOR_A_INSTRUCTIONS.md`
- KIT READY: award corpus release package and datasheet (B9; nothing published) at `docs/AWARD_CORPUS_DATASHEET.md`, built by `scripts/package_award_corpus.py`

**Five things to know first.**

1. **"Fine-tuning beats prompting" does not survive v3.** On the five-book,
   near-duplicate-filtered A3 health test (794 examples), 3-shot Claude
   Haiku 5.5 scores 0.745 and every encoder 0.685–0.727. All five
   fine-tuned − best-prompted differences are negative; none survive BH
   (p_BH 0.075). This is the outcome B2's design named as weakening the claim.
2. **No model reaches 100% on B3's hard stratum or stress set.** Best: Opus
   5.5 PAL pass^3 0.99 on hard; most residual errors of the strongest models
   are on 11 claims the post-hoc answer-key audit flagged. Sonnet 5.5 at
   effort low/medium stops thinking and drops to 73–78%.
3. **The IRDAI files are not on this machine.** `data/manual/irdai/` does not
   exist in any checkout, Downloads or OneDrive (searched 13 Nov). B4's census
   waits for them; nothing was fetched from irdai.gov.in.
4. **B6 classifiers are trained** (10 runs; ModernBERT-large 0.821 on
   silver-dev, InLegalBERT 0.751). Their test against people needs the
   300-clause gold labels (`tools/term_review`).
5. **A working paper** covering all Track B work is at
   `docs/paper/track_b_paper.html` (built by `docs/paper/build_paper.py`)
   and published as a private artifact.

#### 1. Done since last report

| Item | Commit (`trackB/nov-b1`) | Evidence |
|---|---|---|
| B2 v3: split, dev-selected training (5 seeds × 5 arms, lr sweep), test once; prompted Haiku 5.5 and Gemini, 3 runs | `4d1c678`, `c1321c4`, `31b825a`, `84f55fe`, `8c169c0` | `results/a3_v3.json`, `results/a3_v3_models.json` |
| B3: varied-policy generator, frozen sets, ladder, M2/M3, answer-key audit, oxygen-mask audit, hand-calc kit | `79e9022` … `305ff9d` | `reports/B3_results.md`, `results/b3_analysis.json` |
| B4 (held side): 3,434 documents inventoried; census schema; standard-product check | `cfdfea7` | `reports/B4_coverage.md`, `results/b4_held.json` |
| B5/R6: 25 policies chosen blind, guide, annotator B (Gemini 2.5 Flash) | `7f86eaa`, `c84724d` | `tools/r6/` |
| B6 steps 1–6: clauses, label scheme, pre-labels, gold page, silver data, 10 classifiers, dispute evidence | `117450c` … `f931da1`, `8c169c0` | `results/b6_*.json` |
| B7 step 1: 200-case claim-understander benchmark | `12cc5fc` | `results/b7_benchmark.json` |
| B8 kits 1–3, item 6 (time split), item 5 pre-registered and run | `2e9e2be`, `3b15a9f`, `6f4f06e`, `2e44d07` | `tools/b8_*`, `results/b8_b2_time_split.json` |
| B9 package, datasheet, rebuild script (unpublished) | `8e0a5d0` | `results/b9_package.json` |
| B10: headline rows, limitations, reproducibility, prompts; working paper | `6605d31`, this merge | `reports/HEADLINE_NUMBERS.md`, `docs/paper/` |

#### 2. Numbers (new or changed)

| Number | Old → new | n / interval | File |
|---|---|---|---|
| A3 health encoders | v2 0.81–0.84 → **v3 0.685–0.727** | 794 ex., 229 awards, 5 books | `results/a3_v3.json` |
| A3 health best prompted | v2 3-shot Haiku 4.5 0.828 → **v3 3-shot Haiku 5.5 0.745** [0.707, 0.781] | 3 runs | same |
| Fine-tuned − best prompted | v2 +0.11 to +0.14 v. zero-shot → **v3 −0.018 to −0.060, none significant after BH** | paired, clustered | same |
| ContractNLI effect, health | "+, 4 of 4" → **−0.011** [−0.029, +0.007] | | same |
| B3 best test cell | — → Fable 5.2 PAL **0.990** [0.971, 0.997]; Opus 5.5 PAL 0.983 | 300 claims | `results/b3_analysis.json` |
| B6 classifier, silver-dev | — → ModernBERT **0.821**, InLegalBERT 0.751 | 1,311 texts, 5 seeds | `results/b6_models_silver_dev.json` |
| GPU hours | 9.30 → **≈ 19.1** (+ replication) | measured | `reports/HEADLINE_NUMBERS.md` N-GPU |

#### 3. Not done / cut / overrun

- **B4 census and collection:** waits for the IRDAI lists; insurer-site crawl for post-FY2022-23 products not started. `LifeSpec` not started.
- **B5 premium tables and advisor data:** not started.
- **B7 steps 2–3 (reader comparison, end to end):** not started; needs a budget line (the plan gives B7 none; `A4A5_claims` is Track A's).
- **B8 item 4 (counterfactual contamination):** not started.
- **B2 Haiku 4.5 prompted arm:** refused by the cap ($4.05 estimate, $3.46 left).

#### 4. Decisions made on my own

- **Replication model: SmolLM3-3B-Base** (Hugging Face; ungated, same size as Qwen2.5-3B, documented training data). Llama-3.2-3B and Gemma-2-2B need a licence acceptance on an HF account; the token has not arrived. bf16 weights (SmolLM3's published dtype). The runner now takes `--awards` and `--dtype`; defaults are unchanged, so R3 reproduces as before.
- **Replication reads `awards.with_duplicates.jsonl`**, whose hash equals the file R3 read, so the 60 sequences are identical; the duplicate-exclusion analysis is pre-registered this time.
- **B2 analysis re-run** to include the prompted rows that completed after `a3_v3.json` was first written; the encoder numbers are unchanged.
- **Did not move budget** between caps to finish the Haiku 4.5 arm.

#### 5. Questions for the owner

1. **IRDAI files:** where are they? Please copy `data/manual/irdai/` (with `SOURCES.txt`) into `C:\Users\dc163\Desktop\Minor Project_DakshAmey\data\manual\irdai\`.
2. **Haiku 4.5 arm on A3 v3:** approve moving $0.60 into `B3_ladder` from `B6_termrisk` ($12.06 left, of which the remaining B6 zero-shot baseline needs about $5)? Recommended yes.
3. **B7 budget:** the reader comparison needs about $6 (two LLM structurers and two image readers on 200 cases). Which cap?
4. Carried: B9 destination (recommended a Hugging Face dataset), the professor's permission record, console reconciliation.

#### 6. Spend

| Task | Cap | Spent | Left |
|---|---|---|---|
| B3_ladder | $70 | $66.54 | $3.46 |
| reserve_nov (approved for B3) | $30 | $26.99 | $3.01 |
| B6_termrisk | $15 | $2.94 | $12.06 |
| B5_r6_annotator | $5 | $0.38 | $4.62 |
| B4B5_docs | $10 | $0.00 | $10.00 |
| Track A caps (A1, A4A5, demo_nov) | $70 | $0.00 | $70.00 |

November Track B total **$96.85**. Not reconciled with the consoles. GPU: B6 classifiers 3.0 h; replication about 1 h.

#### 7. How to run what exists now

```
PYTHONPATH=src python scripts/analyse_a3_v3.py
PYTHONPATH=src python scripts/analyse_b3.py
PYTHONPATH=src python scripts/summarise_b6_models.py
python docs/paper/build_paper.py
```

#### 8. Feature status (Track B rows)

| # | Feature | Status |
|---|---|---|
| 3 | Flag bad or dicey terms | model trained (silver); human test and threshold wait for `tools/term_review`; dispute evidence table ready for A3 |
| 6 | Claim understander | B7 benchmark built; reader comparison not run |
| 14 | Own benchmarks and models | A3 v3 done; B3 done; kits ready |
| 15 | Market coverage | held side done; census waits for the IRDAI lists |

`NEEDS-A:` none new.

#### 9. Git

All on `trackB/nov-b1`, rebased on `origin/main`, merged to `main` and pushed after the suite passed.

> **Correction (16 Nov):** that last sentence was wrong. The 19 commits behind
> Report 4 were on `trackB/nov-b1` and `origin/trackB/nov-b1` but **not** on
> `main`; `main` stopped at `f931da1`. They reached `main` on 16 Nov
> (`a41951c`) after the suite passed.

### Report 5: 16 November 2026 (owner's 16 Nov instructions; interim, work continues)

Progress page (artifact): https://claude.ai/artifact/NGE32yvobP7XAZQUzdz6kH

**KIT READY lines** unchanged from Report 4 (six kits). New tool, not a
people kit: `scripts/publish_award_corpus_hf.py` (dry run works).

#### Answers to the owner's nine questions

1. **Field precision, same 50 fields (seed 20261016), before and after the
   parser fixes: 46/50 both, 0.92 [0.81, 0.97].** All 50 sampled values are
   unchanged (`scripts/recheck_v1_field_sample.py`,
   `results/v1_field_sample_v3_recheck.json`). The fixes changed other fields:
   exclusion quotes (clean 388 → 1,552 of 1,638 by proxy; 34/40 on a held-out
   sample read by me, not a person), `permanent` (247 waiting-period codes now
   false), product names (133), and the bonus rate split (45). The Excl02
   lists (54 of 74 read) are behind a switch until Track A moves the A2 demo
   example; when it flips, 8 of the 50 sampled items change and get re-judged.
   Report: `reports/B_parser_fixes_nov.md`.
2. **Haiku 4.5 on A3 v3 (one run, $1.28):** 3-shot **0.708** [0.665, 0.748],
   zero-shot 0.668 [0.625, 0.711]. **No fine-tuned v. prompted difference is
   significant after BH**; the best prompted arm is still Haiku 5.5 3-shot
   (0.745), and the comparison family is unchanged. One run, not three: three
   would have cost about $4 at the measured rate against $4.06 free, so the
   reservation rule allowed one; at temperature 0 it is close to
   deterministic. Haiku 4.5 fell from 0.828 (v2) to 0.708 (v3), as the
   encoders did, so part of the v2 → v3 drop is harder test books, not only
   removed leakage (`reports/HEADLINE_NUMBERS.md` N-A3-7).
3. **Census:** health **1,820 UIN rows, 1,784 UINs, 1,342 products, 30
   insurers** (FY2013-14 to FY2022-23); life **7,196 rows, 3,617 products
   (1,224 active), 27 insurers**. Held documents: 1,481 distinct UINs read,
   **1,356 in the census** (91.6%). **Retail individual health: 57 of 691
   products held, 8.2% [6.4, 10.5]** (38 by UIN alone; 51 of 436, 11.7%, when
   classed from the UIN only). **Active individual life: 265 of 971, 27.3%
   [24.6, 30.2].** The health figure is a floor because the list stops at
   FY2022-23. `reports/B4_coverage.md`.
4. **Post-FY2022-23 products already held:** 86 health UINs not in the list
   (62 filed FY2023-24 or later), from Care (29), Star (23), Niva Bupa (12),
   Tata AIG (7), National (6), Aditya Birla (5), Bajaj (2), Oriental (2);
   named products include Activ One, Aspire, RISE, ReAssure 2.0, Group Care
   360°. **The new insurer-site crawl has not started yet**, so no new blocks
   to report; it is next after B5.
5. **B7:** the free arm (OCR with deskew, then rules) is running on all 600
   images (about 10 s an image). The ceiling arm (true lines) is done and has
   a finding of its own: **with perfect reading, the audit flags 46 of 71
   wrongful deductions on B7's letters and 46 correct ones wrongly**
   (precision 0.50, recall 0.65), against A4's own 122/123 on A4's letters.
   Being investigated before anything is recommended; it is either a
   mismatch between the B7 letter generator and the audit's categories, or a
   real weakness of the audit. LLM arms (cap `B7_readers`, $6) after that.
6. **B8 item 4:** not pre-registered yet (next after B5).
7. **Reconciliation:** `reports/SPEND_RECONCILIATION.md`. By provider: Anthropic
   direct **$179.31** (22 Oct $78.50, 11 Nov $100.81), OpenRouter **$17.34**,
   Track A's 22 Oct ladder **$30.00 estimated, outside ledger** (now a closed
   ledger row). R5's $0.33 closed at its estimate. Balances now: `B3_ladder`
   $0.01 free ($4.05 reserved for the Haiku 4.5 batch), `B6_termrisk` $1.46,
   `B7_readers` $6.00, `B8_counterfactual` $4.00, `B4B5_docs` $10.00,
   `B5_r6_annotator` $4.62, `reserve_nov` $3.01, Track A's caps $70.00 unused.
8. **Why Care and Star were held:** nothing in the figures looked wrong; the
   *source* was the doubt. Care's public-disclosure NL forms were fetched from
   `cms.careinsurance.com` because `www.careinsurance.com` answered every
   automated request, robots.txt included, with HTTP 403. Star's came from an
   unbranded CloudFront host found by search, because `www.starhealth.in`
   timed out. Both hosts allow it under robots.txt and the forms are
   disclosures IRDAI requires insurers to publish, but we could not show the
   files were the insurers' own copies. **To release them:** the owner opens
   each insurer's public-disclosures page in a browser, downloads the same
   quarter's NL-37/NL-39 by hand into `data/manual/disclosures/`, and Track B
   checks the SHA-256 against what we hold. Equal hashes settle it (about 10
   minutes); different files mean we re-extract from the owner's copies.
9. **Needs the owner** (time each):
   1. Line `PROFESSOR PERMISSION: RECORDED` plus the permission email's
      date in `docs/PERMISSIONS.md` (5 min).
   2. Takedown contact address in `docs/AWARD_CORPUS_DATASHEET.md` (2 min).
   3. `HF_TOKEN` in `.env`, and the dataset name (2 min).
   4. Care and Star NL forms by hand, as in 8 (10 min).
   5. People for the six kits (2 to 11 h each person; short C8 version coming).
   6. R6 annotator A in Cowork (`tools/r6/`, about 1 h).

#### Done since Report 4

| Item | Commit | Evidence |
|---|---|---|
| B8 item 5 replication result (null, p = 0.102) | `a41951c` | `reports/B8_exchangeability_replication.md` |
| 20 unmerged Track B commits put on `main` | `a41951c` | suite 1,280 passed |
| Parser: names, exclusion quotes, `permanent` | `c256ee2` | `reports/B_parser_fixes_nov.md` §1–3 |
| Ledger moves, outside-spend row, R5 close, `.env` ledger path, reconciliation | `7a9e5a7` | `reports/SPEND_RECONCILIATION.md` |
| IRDAI files verified and hashed | `727d0b8` | `data/manual/irdai/MANIFEST.sha256` |
| UINs read from 3,392 held PDFs | `7a9e5a7` | `results/b4_held_uins.json` |
| Census, coverage | `31fb557` | `reports/B4_coverage.md` |
| B7 design, runner (before any reading) | `d380a4e` | `reports/B7_design.md` |
| Bonus split, Excl02 lists (switched off), same-50 recheck, fixtures, 13 relations, bugs 28–29 | `1e122f9` | report §4–6 |
| B9 upload script; both redaction rules | `433b61e` | `scripts/publish_award_corpus_hf.py` |

#### Decisions made on my own

- **Excl02 lists are off on `main`** until Track A moves its demo example; the
  alternative was breaking four of their demo tests or editing their demo.
- **One Haiku 4.5 run, not three** (cap).
- **Health coverage counts exact name matches as held**, reported beside
  UIN-only, because most held health documents are newer filings of listed
  products. Looser ("contained") matches are listed, not counted.
- **The `TRAVEL_TERMS` fix waits** for Track A (it removes 3 specs).
- **I did not force-push** the rebased branch; it is on `origin` as
  `trackB/nov-b2`, and `trackB/nov-b1` on `origin` is stale.

`NEEDS-A`: in `TASKS.md` (Excl02 switch and the demo example; fixtures
changed; ledger setting).

#### Report 5, continued (16 Nov, later)

**KIT READY: retrieval relevance, short (C8 short; 20 queries from all 19
books, 442 pairs, about 4.3 h a person) at `tools/b8_relevance_short/index.html`.**
The full kit stays as the optional long version. The short kit supports
nDCG@10 per retriever and the hybrid − BM25 difference on human grades; it
cannot give narrow intervals, per-book results or a meaningful Recall@50.

**Answers updated.**

* **Q5, B7.** The 0.50 audit precision in the interim report was the
  benchmark's answer key, not the audit: the v1 letters were priced with the
  generator's own non-payable flags, which disagree with IRDAI's list (for
  example "Oxygen mask adult"), in 92 of 200 cases. Letters v2 re-price every
  letter through the audit's own conversion (`reports/B7_design.md`,
  amendment). On v2 the audit with perfect reading scores precision **1.00**
  [0.92, 1.00] and recall 0.65; every miss is a "consumables excluded"
  deduction it marks unclear because the insurer named no items. A control arm
  (true lines, heads from the shared classifier) puts the payout exact on
  194/200, so heading costs about 3 points. **Readers so far:** Haiku 5.5
  reading the image: payout exact 462/600 (clean 162, scanned 163, poor
  137 of 200), wrongful-deduction precision 0.81, recall 0.62, $0.0004 a
  bill, 2.5 s a bill in batch. The rule reader after OCR, Gemini Flash-Lite on
  images, and both OCR-then-LLM arms are still running; the recommendation
  to Track A waits for them.
* **Q6, B8 item 4.** Pre-registration `5ba4240`; result `e11fae1`: published −
  rewritten accuracy +0.007 (Haiku 5.5), +0.015 (Haiku 4.5), +0.015 (Gemini
  Flash-Lite), all intervals include zero, none significant after BH; power
  was lower than planned (2–10% discordant pairs). $0.81 of $4.
  `reports/B8_counterfactual.md`.
* **Q4, crawl.** HDFC Life and ICICI Lombard answer even `robots.txt` with a
  firewall page (HTTP 403), so nothing was fetched from them (recorded as
  blocked, `results/b4_crawl.json`). LIC (robots: everything allowed) and HDFC
  ERGO (robots allows crawlers) are being collected politely now; first LIC
  policy documents are arriving, named with their UINs.

**Also done.**

| Item | Commit | Evidence |
|---|---|---|
| B5 advisor data: NSS 75th round Tables A10 and A16 (admissions per 1,000 by age; cost per admission by ailment, public/private, 2017-18 rupees), cross-checked against the report's own statements; `bima.advisor_data` loader for A1 | `202712b` | `results/nss75_extract.json`, `NEEDS-A` |
| Premium-table survey: none of 3,392 held PDFs prints one | `202712b` | `scripts/survey_premium_tables.py` |
| Kit plumbing: every importer writes kappa, agreed labels, Wilson intervals and the paper row it replaces; fake exports refused for `results/`; tests on fake exports for all five kits | `4b320c9` | `tests/test_kit_importers.py` |
| Regulations check: 18/18 standard exclusion codes and kinds; 145 of 146 Annexure-A items; "Ambulance" missing (`NEEDS-A`) | `139555c` | `reports/B4_regulations_check.md` |
| `LifeSpec` schema and parser, with tests; run over all held life documents in progress | `e02e3b0` | `results/life_specs_summary.json` when done |
| Polite crawler (robots first, honest agent, 2 s, every URL logged, stops on blocks) | `e02e3b0`, `60d9e8f` | `data/census/crawl_log.csv` |
| PAPER_FACTS §20, HEADLINE_NUMBERS N-B8-4, LIMITATIONS | `54829d9`, `e11fae1` | — |

**Mistake to report.** At about 05:00 I pushed `b816925` to `main` while one
test was failing, because my command joined the push to the test run with `;`
instead of `&&`. The failing test is the rendered-page smoke test, and it fails
because this machine's headless Chrome no longer exits after printing a page
(reproduced on Track A's own head, `b754157`, and on `about:blank`). No code
of ours caused it, and every other test passed (1,479), but the push broke my
own rule. Since then every push is joined with `&&`. `NEEDS-A` asks Track A
to make that test kill Chrome after the page prints.

**Spend now:** `B7_readers` $0.35 of $6 (running), `B8_counterfactual` $0.81
of $4 (done), `B3_ladder` $2.78 left, `B6_termrisk` $1.46 left.

#### Report 5, later on 16 November

* **Excl02 lists attached** (`1bce868`). Track A moved the A2 example to a
  2024 first inception (`8453681`), so the switch is on. The re-check of the
  same 50 fields found one wrong list: Star's "diseases of the Eye (other than
  retinal detachment)" had produced "retina". **As measured: 45/50, 0.90
  [0.79, 0.96]** (46/50 before the lists). The parser now skips a condition
  named only as an exception; after that fix the item is right (46/50), but
  that figure is post-hoc because this sample found the defect. Fixtures
  re-recorded; `NEEDS-A` asks Track A to re-run the 30 A2 users and the A4
  set, since about 690 of 26,600 basket pairs now repudiate on 54 specs.
* **Coverage with the crawl** (`048caad`). Two defects in the held-UIN read:
  LIC's UINs start with registration 512, which the life pattern (1xx) never
  matched, and brochures often print the UIN only on the last page. Fixed, and
  the crawl folder added. **Retail individual health: 71 of 691 products,
  10.3% [8.2, 12.8]** (was 57, 8.2%). Active individual life unchanged at
  27.3%: the 24 LIC documents fetched before LIC answered 503 are all
  withdrawn plans. HDFC ERGO collected (96 PDFs); HDFC Life and ICICI Lombard
  blocked at `robots.txt`. Every URL is in `data/census/crawl_log.csv`.

* **Two silent bugs fixed.** (29) `TRAVEL_TERMS` held backspace bytes, so
  "travel" never matched; fixed after Track A's `NEEDS-B` (`a91c075`): three
  travel specs leave the library (133 → 130), and a test now fails on any
  control byte in our source. One of the three (Care Student Explore) is in
  R6's pre-drawn 25; it stays and will be scored "not parsed: travel". (30)
  The scorecard counted the *characters* of grounds stored as JSON strings in
  `awards_recent.jsonl`, so the app showed "Most-cited grounds: [ (1381), ]
  (1381)" for LIC; volumes and favour rates were unaffected (`9d040c7`).
* **W1 for every census insurer** (`f7d8797`): 61 cards; 47 with awards, 9
  with published returns. Renamed insurers are merged only where the IRDAI
  registration number proves it (Bajaj Life 116, Bharti Life 130, Generali
  Central Life 133, ICICI Life 105, IndusInd Nippon Life 121); Acko Life and
  Go Digit Life were being sent to the general insurers of the same brand.
* **`PolicySpec.ambulance_benefit`** (`4fc1a37`): rupee cap and basis read
  from 32 of 130 wordings, for List I item 67; the engine does not use it.
* **Premiums (B5.2)** (`f42b57e`): HDFC ERGO's own prospectuses print premium
  tables as text: **17,304 premiums in 208 tables, 11 products**, every one
  with file, page and URL; none priced against the grain. Three of the 11
  are in IRDAI's list (the rest were filed after FY2022-23).
  `reports/B5_premiums.md`.

* **B7 done** (`reports/B7_readers.md`, $2.90 of $6). Payable exact of 600:
  OCR + rules 204, OCR + Haiku 5.5 350, OCR + Flash-Lite 345, Haiku 5.5 on
  the image 462, **Gemini Flash-Lite on the image 471**; Sonnet 5.5 on poor
  images 161/200. Every LLM arm beats the free reader on the pre-registered
  primary test after BH. Recommended to Track A: Flash-Lite on the image,
  with OCR + rules as the offline fallback. Found on the way: on scans the
  OCR joins words ("CBCwithESR"), and the head classifier then files the
  line as "other"; that one fix in Track A's module would help the free
  reader most.
* **LifeSpec measured** (`reports/B4_lifespec.md`): 2,127 life documents,
  field precision **43/50 = 0.86 [0.74, 0.93]** as measured. Four defects
  fixed after (most "revival periods" were Section 45's three-year rule).

**Mistakes to report.** (1) My widening of the LifeSpec classification
pattern (`58a6b36`) let one alternative match the empty string inside a
repeat, so it backtracked exponentially: the re-run sat for about two hours
on its first documents. Found because its log stayed empty; fixed with atomic
words and a timing test (`e7a42ed`), then re-run in minutes. (2) Two copies
of the B7 OCR arm ran at once for a while and appended identical readings to
one file; the summariser now keeps one reading per bill and image and records
how many it dropped (318). No reading differed.

**Question for the owner (W1).** Extending the published-returns columns to
every insurer needs each insurer's NL-37/NL-39 public disclosures, from its
own site. Your 16 Nov rule limits collection to wordings, CIS and brochures,
so I have not fetched them. May the polite crawler also fetch the
public-disclosure PDFs (same posture: robots.txt, 2 s, logged, stop on
blocks)? Until then 52 cards say "not collected".

### Track B answers for the record (B1, November plan) — 11 November 2026

Answers to Part 3 of `AGENT_B_PROMPT_NOV.md`. Checked against the result and
run files, not copied from earlier prose; where a document and its result file
disagree, the result file is quoted and the document is listed under
"corrections". **T** = the Track B worktree, **D** = the data checkout
(`Minor Project_DakshAmey`); commands assume `PYTHONPATH=src` and
`BIMA_DATA_ROOT=D`. "Not recorded" means not recorded; nothing is reconstructed.

**Six things to know first.**

1. **A fresh 300-claim holdout already exists and was never reported.**
   `results/holdout_v2.json` (seed 20261231, n = 300, 22 Oct, commit `ca96009`,
   clean, $77.04 in the ledger) sat uncommitted in the old worktree; now
   committed (`12d2a06`). Exact-match rates: Sonnet 5.5 and Opus 5.5 are
   98–100% on every method, Haiku 5.5 91–97%, Haiku 4.5 direct 1.7% / PAL 87%.
   These claims come from the **unchanged** generator (one policy, no ICU, no
   deductible, no sub-limits), so B3's hard stratum is where the open question is.
2. **$25.80 of paid work recovered.** Three A3 v2 batches (Haiku, Sonnet, Opus
   5.5) submitted 22 Oct were never collected. Collected today, 9 days before
   Anthropic's 29-day retention would have dropped them; actual cost $5.84,
   settled. Macro-F1 zero-shot / 3-shot on the v2 test (n = 351): Haiku 5.5
   0.734 / 0.770, Sonnet 5.5 0.782 / 0.804, Opus 5.5 0.780 / 0.809
   (`results/a3_v2_claude_models.json`; intervals in B2's report).
3. **V1 detector precision is not an independent check for D3 and D4.** For
   D3 the hits are generated inside the check script and judged with the same
   regex, so 50/50 holds by construction; D4's judge re-tests `detect_d4`'s own
   condition. `reports/V1_scores.md:44` calls them "genuinely independent";
   that is wrong. B8 item 2 (two humans, 50 hits per detector) is the fix.
4. **About $30 of Anthropic spend never went through the ledger**: Track A's
   model ladder (M1, pilot, smoke; 22 Oct). Computed from its recorded tokens at
   list prices; no console figure. With it, direct-Anthropic use to date is
   about **$114 of the $190** credit given on 22 Oct (question 1 below).
5. **Total GPU hours is 9.30 h of measured training loops**, not the 4.78 h in
   `PAPER_FACTS.md` / `HEADLINE_NUMBERS.md`, which omit A3 v2 (1.03 h) and R2
   (3.46 h).
6. **No evaluated A3 model was saved** in any experiment (only the
   ContractNLI-stage checkpoints). B2 saves every evaluated model with its hash.

---

#### Q1. R2: life ladder with the 8,249 recent awards (measured)

Dataset (`results/r2_life_dataset.json`; `scripts/build_life_entailment_r2.py`
at `f47da82`, working tree dirty, 13 Oct): 8,249 recent life awards → **8,179**
after dedup (69 same text as an earlier award, 1 id already in the main
corpus). 998 recent awards from 115 documents yield examples; no document
overlaps the old split; `integrity_problems: []`.

| Split | Examples | Awards | Documents | ENT / NM / CON |
|---|---|---|---|---|
| train | 4,387 | 1,395 | 123 | 1,110 / 2,790 / 487 |
| dev (not used) | 226 | 73 | 15 | 54 / 146 / 26 |
| test_old | 415 | 134 | 6 | 96 / 268 / 51 |
| test_recent | 431 | 136 | 17 | 108 / 272 / 51 |

Seed-mean macro-F1 (seeds 0–2), award-clustered bootstrap, 10,000 resamples,
bootstrap seed 20261014 (`results/r2_life.json` → `tests.<set>.arms`):

| Arm | test_old [95% CI] | test_recent [95% CI] |
|---|---|---|
| ModernBERT-large + CNLI | 0.662 [0.604, 0.717] | 0.674 [0.625, 0.723] |
| legal-bert | 0.647 [0.594, 0.698] | 0.605 [0.569, 0.640] |
| InLegalBERT + CNLI | 0.647 [0.593, 0.698] | 0.660 [0.614, 0.705] |
| ModernBERT-large | 0.638 [0.581, 0.691] | 0.648 [0.600, 0.694] |
| legal-bert + CNLI | 0.622 [0.566, 0.675] | 0.668 [0.625, 0.708] |
| InLegalBERT | 0.617 [0.566, 0.664] | 0.608 [0.566, 0.649] |
| bert-base + CNLI | 0.601 [0.549, 0.650] | 0.636 [0.589, 0.679] |
| bert-base | 0.551 [0.517, 0.585] | 0.582 [0.545, 0.618] |

Paired ContractNLI effect (+CNLI − plain): bert-base +0.050 [+0.015, +0.083] /
+0.054 [+0.014, +0.093]; InLegalBERT +0.030 [+0.005, +0.055] / +0.051 [+0.022,
+0.083]; legal-bert **−0.025** [−0.048, −0.003] / +0.063 [+0.026, +0.099];
ModernBERT +0.024 [−0.003, +0.051] / +0.027 [−0.005, +0.060] (old / recent).
**Adjusted p-values: not recorded**: the analysis reports intervals only, with no
multiplicity correction across the 8 effects. Change vs Phase 7 on test_old:
−0.014 to +0.036. `reports/R2_life_recent.md` agrees with the JSON.
Reproduce: `python scripts/analyse_r2_life.py` (reads `T/runs/a3_life_r2/*.json`, 24 files).

#### Q2. Synthetic generator, and which engine stages fire (measured)

`src/bima/synth/bills.py`, one `random.Random(seed)` in sequence, so a smaller
corpus is an exact prefix of a larger one with the same seed (`generate_corpus`, L260–270).

* **Sampling:**
  * sum insured from {3, 5, 5, 7.5, 10, 10, 15} lakh;
  * 1 of 10 hospitals;
  * 1 of 15 procedures, each with a hard-coded rupee band. The price is uniform in the band, rounded to ₹500, then split surgeon 45% / anaesthetist 15% / OT 25%;
  * stay length from {1,2,3,3,4,4,5,5,6,7,9,12} days;
  * a room above the 1%-of-SI entitlement with p = 0.45, from 5 room categories (₹2k, 4k, 6.5k, 10k, 18k a day);
  * nursing at 25% of room × days;
  * 2–6 investigations from 12 types; 3–8 pharmacy lines (11 names); 1–4 consumables (6 names);
  * an implant (₹40k–1.8 lakh) only for stent or replacement procedures;
  * 2–6 non-payables from the 145-item IRDAI list;
  * pre-existing disease p = 0.18, accident p = 0.08, age 19–82, inception 40–2,200 days before admission.
* **Prices:** hard-coded constants with **no cited source**.
* **Templates:** one printed layout.
* **Policy:** one policy for every bill (`scripts/demo_synthetic_bills.py::spec_for`, L32):
  * 10% co-pay;
  * room cap 1% of SI (ICU 2%);
  * proportionate deduction, with pharmacy, consumables and implants exempt;
  * 30-day initial wait, 36-month pre-existing-disease wait;
  * **no deductible, no sub-limits**.
* **ICU: never generated** (`icu_days` always 0). Of 12 charge heads, icu, procedure and ambulance never occur.
* The engine **does not read `exclusions`** (`src/bima/engine/claims.py`; `check_admissibility` reads only `waiting_periods`), though its docstring (L13–14) says it does.
* Stage 2 sums lines the generator already flagged `is_non_payable`. The engine's IRDAI-list matcher is not exercised by `adjudicate`, contrary to the generator docstring (L220).

Stages that change the payable amount, from `Adjudication.steps`
(zero-rupee steps are dropped; "1 stage" = repudiated):

| Corpus | Repudiated | non-payable | co-pay | room cap | proportionate | SI cap | deductible / sub-limit | Stages per claim (claims) |
|---|---|---|---|---|---|---|---|---|
| 300 demo bills, seed 7 | 27 | 273 | 273 | 142 | 142 | 3 | 0 / 0 | 1: 27 · 2: 128 · 3: 3 · 4: 142 |
| seed 11, n = 12 (A1) | 0 | 12 | 12 | 4 | 4 | 0 | 0 | 2: 8 · 4: 4 |
| seed 11, n = 26 (B4) | 2 | 24 | 24 | 12 | 12 | 0 | 0 | 1: 2 · 2: 12 · 4: 12 |
| seed 11, n = 100 (B4 scaled) | 13 | 87 | 87 | 34 | 34 | 2 | 0 | 1: 13 · 2: 51 · 3: 2 · 4: 34 |
| seed 11, n = 150 (A1 scaled, R5) | 19 | 131 | 131 | 52 | 52 | 4 | 0 | 1: 19 · 2: 76 · 3: 3 · 4: 51 · 5: 1 |
| seed 11, n = 200 (gate, MRs) | 24 | 176 | 176 | 72 | 72 | 5 | 0 | 1: 24 · 2: 100 · 3: 4 · 4: 71 · 5: 1 |
| ladder, seed 20261022, n = 60 | 3 | 57 | 57 | 23 | 23 | 0 | 0 | 1: 3 · 2: 34 · 4: 23 |

Room cap and proportionate deduction always fire together; every admitted
claim triggers non-payables and co-pay. So "four stages" here is one pattern,
not interacting rules. That is what B3's generator fixes change.
`PAPER_FACTS.md`'s "81 room breaches" (seed 11) is right at bill level, but 9
are repudiated, so the engine's room stage fires on 72.
Reproduce: `python scripts/b1_facts/stages.py`.

#### Q3. Award parser

`src/bima/parsing/award_parser.py`, rules only. No model and no human labels.

* **Splitting a book:**
  * Text comes from PyMuPDF `get_text("text")`, with no OCR.
  * An award starts at a case or complaint-number line (5 formats) that is followed within 700 characters by a "Vs" line or "Award dated", or at a "PROCEEDINGS BEFORE" banner (the 2017-Rules monthly releases).
  * Starts less than 400 characters apart are merged; blocks under 400 characters are dropped.
  * The id is `sha1(file|case_no|offset)[:16]`.
  * **Line of business comes from the PDF filename**, not the content.
* **Outcome:**
  1. A printed `AWARD/ORDER : <verdict>` field, if there is one ("Recommendation" is mapped to *settled*, an interpretation flagged in code).
  2. Otherwise prose rules over the **last 2,500 characters**: the latest match wins, and ties go to the more specific rule.
  3. An "allowed" becomes *partially allowed* if an explicit partial phrase appears within 400 characters before it.
  4. Otherwise *unknown*.
* **Denial grounds:** 13 regexes over the **whole** award, submissions included. So a ground is "mentioned", not necessarily "relied on".

**Outcome-known rate, deduplicated corpus** (`python scripts/b1_facts/counts.py`):

| | Health | Life | Other |
|---|---|---|---|
| main (`awards.jsonl`) | **2,366 / 3,141 = 75.3%** | 2,148 / 3,261 = 65.9% | 202 / 365 = 55.3% |
| recent | 70 / 113 = 61.9% | 4,026 / 8,180 = 49.2% | 114 / 245 = 46.5% |
| combined | 2,436 / 3,254 = 74.9% | 6,174 / 11,441 = 54.0% | 316 / 610 = 51.8% |

The main file overall is 69.7%. **K4's 67.8% is the pre-dedup figure** (6,667 / 9,832) and is superseded.

**Book-split failures:** 208 "awards" are over 50,000 characters (`scripts/b1_facts/big.py`):
* main file: health 23, life 65, other 2;
* recent file: health 3, life 109, other 6.

The largest is 1,164,011 characters. One block of 640,503 characters, labelled *allowed*, is the whole `Health_individual April 2021.pdf`: the source of all 113 recent health awards. A3 and B1 already drop anything over 60,000 characters (`MAX_AWARD_CHARS`), but these blocks are still in every corpus count.

Award `4271dd1b0aa991b3` comes from a 2019 release yet sits in the 2003-2017 file. It is the one id present in both files.

**Not verified:** whether the stored labels equal what today's rules produce (the re-check did not finish on the 1 MB blocks). No record ties the stored labels to a code version beyond "rewritten 17 Sep".

#### Q4. B1 retrieval

`src/bima/models/retrieval.py`.

* **Relevance rule:** graded, on the regex ground sets of the two premises: **2** if identical, **1** if Jaccard >= 0.5, **0** otherwise or if either set is empty.
  * **Outcome is not used.** The module docstring says it is; that is wrong, and was already flagged.
  * Only 29.7% of relevant pairs share an outcome.
* **Unit:** the whole award (one premise per award), with no chunking.
  * BGE-M3 encodes the first 2,000 characters of each document; BM25 uses the full premise.
  * Queries are the first 600 characters of a held-out award's premise.
  * The hybrid fuses the two with RRF, k = 60.
* **Corpus:** health awards of 60,000 characters or less, with a premise of at least 350 characters and at least one ground. That gave 1,516 documents from 20 PDFs, read from the **pre-dedup** file. The first fifth of the sorted book names are held out; the first 200 of their awards are the queries.
  * **Corpus: 1,236 awards**, only 1,127 distinct texts (the Book 14 copies).
* **Query books: not recorded by the run** (`runs/b1/results.json` keeps metrics only).
  * A deterministic reconstruction (`scripts/b1_facts/b1_recon.py`) gives MediClaim **Books 10 (75 queries), 11 (46), 12 (37), 13 (42)**, matching `PAPER_FACTS.md`.
  * It does **not** reproduce the run exactly: BM25 0.3489 v. 0.3497 stored, random 0.2998 v. 0.2875. The code at run time differed slightly and is not recoverable (history squashed on 13 Oct).
  * On today's deduplicated file the same procedure gives 3 books and 154 queries, so B1 cannot be regenerated as it was.
* **Results:** nDCG@10 random 0.2875, BM25 0.3497, **BGE-M3 0.4585**, hybrid 0.4353. Intervals treat queries as independent.
* **Validation: none.** No human relevance judgement exists; the proxy has been checked only against a random baseline and a density check. B8 item 3 is the fix.

#### Q5. Training settings, every fine-tuned model (measured from code and run files)

Shared by every A3 encoder run (`src/bima/models/train_entailment.py`, `train_one`, L147–190):
* AdamW, lr 2e-5, weight decay 0.01; OneCycleLR with 10% warm-up;
* batch 8 × gradient accumulation 2 (effective 16);
* **3 epochs** (ContractNLI stage 2); max length 512, premise truncated first;
* fp16 autocast, gradient clip 1.0, class-weighted cross-entropy;
* **no early stopping and no dev selection**: the final-epoch weights are scored on test.

| Model set | Bases | Train n | Seeds | Runs | Train-loop time |
|---|---|---|---|---|---|
| A3 health, Phase 2 (`D/runs/a3`) | bert-base, legal-bert, InLegalBERT, ModernBERT-large; InLegalBERT+CNLI | 2,812 (CNLI 7,191) | 0,1,2 + 4 unseeded | 22 | 4,530.7 s |
| A3 v2 re-split (`T/runs/a3_v2`) | same | 2,670 | 0,1,2 | 18 | 3,721.1 s |
| A3 life, Phase 7 (`D/runs/a3_life`) | 4 encoders × plain/+CNLI | 1,870 | 0,1,2 | 36 | 8,297.0 s |
| A3 life before bug 18, discarded | Phase 2 set | 3,450 | 0,1,2 | 18 | 4,379.2 s |
| R2 (`T/runs/a3_life_r2`) | 4 × plain/+CNLI | 4,387 | 0,1,2 | 24 | 12,442.1 s |
| Demo entailment (`models/build_records/entailment.json`) | InLegalBERT+CNLI | 2,812 | 0 | 1 | 126.4 s |
| B2 outcome | LightGBM (CPU) 400 trees / lr 0.05 / 31 leaves; TF-IDF variant 600 / 63; isotonic | 2,170 (fit 1,874, calibration 296) | 0 | — | not recorded |

Per run: base encoders about 2 min (health) / 1.4 min (life); ModernBERT-large
about 8 / 5.4 min; plain ModernBERT in R2 took 21.4, 29.2 and 53.2 min
(unexplained). **GPU: NVIDIA RTX A4000, 16 GiB**, logged in
`D/runs/a3_life_ladder*.console.log`; the health, v2 and R2 run files do not
record the device (assumed the same). **Peak GPU memory: not recorded.**
**Total GPU hours, measured training loops: 9.30 h** (7.85 h excluding discarded
and unseeded runs), plus R3 inference about 0.65 h (from `PAPER_FACTS.md`, not
re-measured). Reproduce: `python scripts/b1_facts/secs.py` and `gpuh.py`.

#### Q6. Status

| Item | Status | Evidence |
|---|---|---|
| A3 re-split | **Done (v2, 14 Oct)**: by book, 351 test examples / 107 awards / **2 books**, dev unused. Encoders 0.814–0.837, zero-shot Haiku 4.5 0.702, 3-shot 0.828; reverses by book. Claude 5.5 arms added today (above). **B2 now builds v3**: MinHash dedup, ~5 test books, dev for selection, 5 seeds, LR sweep | `reports/A3_resplit_results.md`, `results/a3_v2.json`, `8dcec49` |
| Award deduplication | **Done** (14 Oct): main 9,832 rows / 7,203 ids → 6,767; recent 8,612 → 8,538; 15,305 distinct awards in all | `results/award_dedup.json`, `953ee9f` |
| Fresh held-out claims | **Run, now committed, not yet reported** (holdout v2, above). Old generator, so no ICU / deductible / sub-limit / interacting rules | `results/holdout_v2.json`, `T/runs/holdout_v2/rows.jsonl` (9,000 rows) |
| Personal-data redaction | Built and evaluated (span recall 0.835 [0.798, 0.866], char precision 0.790 on 50 held-out awards labelled by Claude agents, not a human); **wired into nothing**. Now not required (N3) | `src/bima/privacy/redact.py`, `reports/redaction_eval.md` |
| Engine `exclusions` | **Done by Track A today** (A0.1, `ad480fa`): read at the admissibility stage. Every number above predates it | `src/bima/engine/claims.py` |
| ICU in synthetic claims | **Never generated** (B3 step 1). The engine's ICU path is now under test (Track A, A0.3 `990f147`) | `src/bima/synth/bills.py` |

#### Q7. Model ladder (Track A's M1, measured from its result file)

`results/model_ladder_m1.json`, `scripts/run_model_ladder.py --claims 60 --effort low --workers 6`, 22 Oct 10:37Z, commit `a5f9d8c` (dirty).
* **Claims: seed 20261022, n = 60, not seed 11.** `docs/MODEL_LADDER.md` (L19–21) says it is "the same corpus run_a1_scaled uses", which is wrong. No per-claim rows.
* **1,708 = 28 cells × 61**: each cell makes one warm-up call ("Reply with the digit 7 only.") through the counted client before its 60 claims.
* **Models:** claude-haiku-4-5-20251001, claude-haiku-5-5, claude-sonnet-4-6, claude-sonnet-5-5, claude-opus-4-5-20251101, claude-opus-5-5, claude-fable-5-1.
* **Effort:** "low" was requested everywhere. haiku-4-5 and opus-4-5 refused effort and ran **pinned at temperature 0**. sonnet-4-6 and the 5.x models ran adaptive thinking at effort low, **temperature not pinned**. `MODEL_LADDER.md` §9.3 says sonnet-4-6 was pinned; the JSON says False in all 4 cells.

| Model | Input | Output (incl. hidden) | Hidden thinking | Visible | Cost at list price* |
|---|---|---|---|---|---|
| haiku-4-5 | 231,700 | 168,980 | 0 | 168,980 | $1.08 |
| haiku-5-5 | 309,724 | 354,478 | 196,237 | 158,241 | $0.21 |
| sonnet-4-6 | 231,940 | 220,122 | 115,339 | 104,783 | $4.00 |
| sonnet-5-5 | 309,724 | 152,887 | 0 | 152,887 | $2.15 |
| opus-4-5 | 231,700 | 223,878 | 0 | 223,878 | $6.76 |
| opus-5-5 | 309,724 | 200,502 | 57,685 | 142,817 | $5.25 |
| fable-5-1 | 309,724 | 117,275 | 5,374 | 111,901 | $8.96 |
| **Total** | 1,934,236 | 1,438,122 | 374,635 | | **$28.40** |

*Not in the ledger; computed here from tokens × Anthropic list price
(non-batch). sonnet-4-6 at $3/$15 and opus-4-5 at $5/$25 are assumed list
prices, not in the ledger's price records. Pilot (84 calls) adds $1.55 and smoke (16 calls)
$0.10, so the ladder total is **≈ $30.05**.

#### Q8. Spend since 13 October, by provider and model

From `D/results/spend.jsonl` (first event 13 Oct 19:42 UTC), plus the
unledgered ladder. **Not reconciled with either console**: this machine has no
console access (question 2).

| Provider | Model | Purpose | Calls | Spent |
|---|---|---|---|---|
| OpenRouter | anthropic/claude-haiku-4.5 | R5 (paraphrase, PAL, control, inspections, guided) | 3,097 | $12.96 (+ $0.33 reserved, unsettled, 8 calls killed at 01:43) |
| OpenRouter | anthropic/claude-haiku-4.5 | A3 v2 prompted (reserve, owner-approved) | 867 | $1.47 |
| OpenRouter | google/gemini-2.5-flash-lite | R5 holdout v2 Gemini arm | 1,500 | $0.66 |
| OpenRouter | google/gemini-2.5-flash-lite | A3 v2 prompted | 702 | $0.06 |
| **OpenRouter total** | | | | **$15.15 + $0.33 open** |
| Anthropic direct | haiku-4-5 / haiku-5-5 / sonnet-5-5 / opus-5-5 / fable-5-1 | holdout v2 batches (22 Oct) | 7,500 | $3.31 / $0.71 / $9.72 / $20.39 / $42.91 = **$77.04** |
| Anthropic direct | five models | pilot: cost per model (22 Oct) | 75 | $1.46 |
| Anthropic direct | haiku-5-5 / sonnet-5-5 / opus-5-5 | A3 v2 prompted batches (submitted 22 Oct, collected 11 Nov) | 2,106 | $0.12 / $1.87 / $3.85 = **$5.84** |
| Anthropic direct, **outside the ledger** | 7 models | Track A model ladder M1 + pilot + smoke (22 Oct) | 1,808 | **≈ $30.05** (computed) |
| **Anthropic total** | | | | **$84.34 ledgered + ≈ $30.05 unledgered ≈ $114.39** |
| Sarvam | — | — | — | no Sarvam key in `D/.env`; not recorded |
| Gemini (direct) | — | — | — | no Gemini key in `.env`; all Gemini use so far is via OpenRouter |

#### Q9. Metamorphic relations (measured, on `main` at `7a7fad0`)

Until today the code had **9** relations: MR1, 2, 3, 6, 7, 8, 10, 11 and 12. MR4, 5, 9 and 13 existed nowhere. **Track A added all four today** (A0.2, `4ed4325`), each with a planted mutant it kills. All 13 are registered in `RELATIONS` in `src/bima/eval/metamorphic.py`.

Pass counts on the 200 gate-study claims (seed 11, rng seed 11):
* MR1, 2, 3, 4, 5, 6, 7, 9, 12, 13: **200/200**.
* MR10: 176/176 (24 not applicable).
* MR11: 81/81 (119 n/a; 9 of the 81 are repudiated claims comparing 0 with 0).
* MR8: 41/41 (159 n/a).

The nine older counts match `results/gate_study.json` → `metamorphic`. The four new ones are not yet in any results file.

Reproduce: `python scripts/b1_facts/mm.py 11` and `python -m pytest -q tests/test_metamorphic.py`.

#### Q10. Corpus counts

Computed now (`python scripts/b1_facts/counts.py`); file hashes match `award_dedup.stamp.json`.

| File | Rows | Distinct exact text | Distinct text (whitespace + case) | Distinct ids | Source PDFs |
|---|---|---|---|---|---|
| `awards.jsonl` (2003-17) | **6,767** | 6,767 | 6,767 | 6,767 | 120 |
| `awards.with_duplicates.jsonl` | 9,832 | 6,932 | 6,767 | 7,203 | 121 |
| `awards_recent.jsonl` (2018-23) | **8,538** | 8,538 | 8,538 | 8,538 | 195 |
| `awards_recent.with_duplicates.jsonl` | 8,612 | 8,577 | 8,538 | 8,612 | 195 |

Combined deduplicated: **15,305 rows, 15,304 distinct ids** (one id is in both files).

**By line** (main / recent):
* health 3,141 / 113;
* life 3,261 / 8,180;
* other 365 (fire 57, misc 308) / 245 (misc 200, motor 40, unknown 5).

**By outcome:**

| Outcome | Main | Recent |
|---|---|---|
| dismissed | 2,375 | 2,614 |
| unknown | 2,051 | 4,328 |
| allowed | 1,748 | 1,254 |
| partly allowed | 455 | 254 |
| settled | 137 | 88 |
| withdrawn | 1 | 0 |

Health in main: dismissed 1,180, allowed 1,003, unknown 775, partly allowed 110, settled 72, withdrawn 1.

**By year:**
* main: 2003 82, 2004 114, 2005 302, 2006 676, 2007 873, 2008 494, 2009 614, 2010 481, 2011 263, 2012 450, 2013 641, 2014 336, 2015 323, 2016 106, 2017 4, **undated 1,007**, "0234" 1;
* recent: 2015 1, 2017 1, 2018 51, 2019 1,656, 2020 494, 2021 772, 2022 488, 2023 43, **undated 5,031**, "7022" 1.

**Health awards with a known outcome: 2,436** (2,366 main + 70 recent) of 3,254. Before dedup it was 2,670 of 3,525.

**Corrections:**
* `results/corpus_counts.json` is the pre-dedup census and is superseded; `PAPER_FACTS.md` item 1 still quotes it (15,814; health 3,538).
* **Health did have duplicates:** 384 health rows were the same text under another id. `reports/08` and `reports/07` say none, and `PAPER_FACTS.md` says 167, which is wrong.
* `reports/W1_scorecard.md`'s "15,308 distinct texts" matches no count.
* Two impossible years ("0234", "7022") are date-parse errors.

#### Q11. The 133 parsed health specs

Full table: **`reports/B1_policy_specs_133.md`** (`scripts/b1_facts/q11.py`).

* **By insurer:** Star Health 41, Care Health 40, Niva Bupa 32, Aditya Birla Health 15, Oriental 4, Manipal Cigna 1.
* **Documents:** 70 policy wordings and 63 customer information sheets.
* **Products:** 125 specs carry a UIN, **97 distinct**, so the 133 specs are fewer distinct products.
* **Execution:** all 133 are executable; 107 read at least one engine term.
* **Product type:** in-patient indemnity or not is **not recorded per spec**. The 10 non-in-patient specs are listed in `reports/V1_step1_parse.md`, and the table flags about 17 likely PA, travel, OPD and add-on specs by name and UIN code.
* **Coverage:** only 6 insurers, which shows how far from complete coverage the corpus is (B4).

#### Q12. Contamination: the guided-completion gap −0.0051 [−0.0084, −0.0018]

**`anthropic/claude-haiku-4.5` through OpenRouter.**
* The served model ID was not persisted.
* Run 14 Oct 08:07–08:39 UTC.
* n = 200 awards, sampled from 4,912 eligible, with seed 20260924; 400 calls.
* temperature 0, max_tokens 700 (13 calls hit the cap), 1,200-character prefix.
* ROUGE-L against the true continuation; paired bootstrap.
* Guided 0.2202, control 0.2252. Cost $0.978.

Source: `results/logs/r5_guided.log` line 4. The run crashed while writing its
results, so **per-award rows were lost**, and it is not in `results/contamination.json`.
Command: `python scripts/run_r5.py guided`.

#### Q13. W5: "2.8×" and "2.5×"

The baseline is **"other life"**: recent (2018–2023) life awards whose
complaint-type field does not name mis-selling, misrepresentation or mis-sale.
That is 3,202 of the 7,450 in scope; 4,248 are mis-selling.

| Flag | Mis-selling | Other life | Ratio |
|---|---|---|---|
| sold as a deposit / one-time payment | 1,827 / 4,248 (43.0%) | 494 / 3,202 (15.4%) | 2.79 (exact 2.788) |
| guaranteed returns | 243 / 4,248 (5.7%) | 74 / 3,202 (2.3%) | 2.48 (exact 2.475) |

* A "mention" is a regex match anywhere in the award text.
* `filter_precision: 50/50` in the JSON was **added by hand after the run**, reviewed by the Claude agent, not a human, so it has no script provenance.

Source: `results/w5_misselling_flags.json` → `red_flags`; `python scripts/w5_misselling_flags.py`.

#### Q14. V1 detector precision: who labelled the 50 hits per detector

**No person.** Labels came from deterministic rules (`judge_d1` … `judge_d4`
in `scripts/check_detector_precision.py`), written and run by the Claude agent
on 14 Oct (commit `99588df`, dirty). The JSON says `labelled_by: "rule, applied in code… Not human adjudication"`.
Results: D1 49/50, D2 50/50, D3 50/50, D4 50/50.
* **D3 is circular**: hits are generated in the check script by `num not in known` and judged by the same test.
* **D4 is near-circular**: the judge re-tests `detect_d4`'s own condition.

These are not precision estimates. B8 item 2 replaces them with two human labellers.

#### Q15. B4 and R5: call counts, seeds and claim ids

* **B4, n = 26** (`D/runs/b4/results.json`, 17 Sep):
  * seed 11, claims 1–26 (SGR-202407-5557 … YAS-202410-6483), checked against the seed-11 prefix;
  * Claude Haiku 4.5 and Gemini 2.5 Flash-Lite as generators;
  * 6 rungs × 2 generators; 312 checks; self-consistency k = 3 at temperature 0.7;
  * **total call count not recorded**; per-rung costs sum to $0.6824, excluding drafts ($0.8231 in `PAPER_FACTS.md` comes from a console total in `reports/00`).
* **B4 scaled, n = 100** (`D/runs/b4_scaled/results.json`, 24 Sep):
  * seed 11, claims 1–100 (… LIL-202408-5516); 14 arms × 100;
  * **1,600 calls made, 1,500 counted**: the Claude judge's 100 calls on Gemini drafts never reached the counter. $3.38 recorded.
* **R5** (all Claude Haiku 4.5 via OpenRouter, seed-11 claims 1–150, ledger task R5):

| Part | Calls reserved / settled | Cost |
|---|---|---|
| paraphrase v1–v4 (planned 2,400, interrupted) | 1,866 / 1,858 (8 open, $0.33) | $7.91 |
| PAL v1–v3 (+69 of v4) | 519 | $3.04 |
| PAL v4 | 150 | $0.81 |
| control (v0 direct re-run) | 150 | $0.14 |
| inspections (direct, structured; claims 1–10) | 20 | $0.08 |
| guided completion (200 awards, seed 20260924) | 400 | $0.98 |

`PAPER_FACTS.md` says "$12.96 over 3,105 calls". In fact $12.96 was settled over **3,097** calls; 3,105 is the number reserved.

#### Q16. Things the paper needs that no question covers

1. **Personal data is present throughout.** Complainant names in 12,791 of 15,305 records, honorific plus name in about 12,300, policy numbers in 5,472 (`scripts/b1_facts/pii.py`). Publishing with names is now the owner's decision (N3); `docs/PERMISSIONS.md` still says "not cleared".
2. **No human labels exist anywhere.** Outcomes, grounds, A3 entailment labels, B1 relevance, V1 detector precision and W5's filter precision all come from rules or from the Claude agent. B6 and B8 are the first human labels.
3. **Stale numbers to withdraw or restate:**
   * K4's 67.8% outcome-known;
   * 4.78 GPU hours;
   * "health has no duplicates";
   * "167 health duplicates";
   * PAPER_FACTS item 1's corpus counts;
   * `MODEL_LADDER.md`'s "same corpus as A1" and its "sonnet-4-6 pinned";
   * "$12.96 over 3,105 calls" (it is 3,097);
   * `EXPLAINED.md` listing R2 as not started.
4. **Book-split failures:** 208 multi-award blocks over 50,000 characters remain in the corpus counts (above).
5. **Lost per-item data:** R5 guided completion, the R5 paraphrases, and B1's query ids survive only as console summaries or reconstructions.
6. **Engine coverage:** synthetic claims exercise four rules in one fixed pattern. Every LLM "accuracy" so far is on that pattern, which is why B3's stratified, interacting-rule sets matter.
7. **R2 has 8 effect intervals and no multiplicity correction.** Its primary metric is a count of intervals that exclude zero.
8. **Dirty provenance:** several result files were written from dirty working trees (R2 dataset, W5, V1 precision, model ladder M1), so their exact code is not recoverable.

### Report 6: 18 November 2026 (hand checks: R6, C1 page, dropped checks)

From `AGENT_B_MSG_HANDCHECKS.md`. No API spend this session ($0).

#### Answers to the four questions

1. **C1 page:** `tools/r6/review.html` (single file, offline; open it in a
   browser, enter a name, set the PDF folder if the links don't open, answer,
   **Export CSV**, put the file in `tools/r6/`). 161 items: 141 cells the
   annotators don't settle (one-sided, disagree, or a value whose quote failed
   the page check, in either view) and 20 agreed cells drawn at seed 20261118
   for the audit. The 30 items on the four non-hospitalisation policies come
   last and are optional, so **131 are required (about 2 h 10 min at a minute
   each)**. Each item shows both values, both quotes and pages, the page text
   with the quote highlighted, and a PDF link; no parser output. Then:
   `python scripts/import_r6_review.py tools/r6/r6_review_<name>.csv`.
2. **R6 agreement before the owner's review** (policy-cluster bootstrap,
   `results/r6_compare.json`). Headline set **hosp21** (without p02, p03, p04,
   p08), 315 cells:

   | | View U (empty quotes = unknown) | View N (unquoted 0 / "none" = none) |
   |---|---|---|
   | Cell agreement | **0.648 [0.568, 0.714]** | **0.708 [0.638, 0.768]** |
   | Value agreement (cells where either gave a value) | 0.573 [0.480, 0.652] | 0.646 [0.563, 0.718] |
   | All 25 (cell) | 0.624 [0.555, 0.683] | 0.685 [0.624, 0.741] |
   | hosp19, also without p06 travel and p17 OPD (cell) | 0.646 [0.561, 0.719] | 0.712 [0.635, 0.779] |

   Parser against the pre-review silver set, hosp21: precision 0.788
   [0.726, 0.845] (U) / 0.822 [0.769, 0.874] (N); recall 0.524 [0.430,
   0.614] / 0.577 [0.491, 0.665]. Against each family alone (N): Claude
   P 0.744, R 0.552; Gemini P 0.782, R 0.562. Per field, with Wilson
   intervals, in the file. These are provisional: disagreements are left out
   until the review, and the final per-field precision and recall come from
   the importer.
3. **Specs that are not hospitalisation products: 20 of the 130** (the 133
   less the 3 travel specs removed on 16 Nov). **8 are not hospitalisation
   cover at all** (4 personal accident, 3 out-patient only, 1 drone policy),
   8 are add-ons to a base policy, 3 are narrow in-patient covers (two
   surrogacy, PM-JAY) and 1 is a home-and-health package whose in-patient
   cover is an optional section. **110 are standalone hospitalisation
   products.** Against the 133 at V1 step 1: 11 not hospitalisation with the
   3 travel specs. That is more than a handful, so **I have not changed V1-1
   ("133 parsed, 123 in-patient indemnity") or any coverage figure**; your
   decision below. Agent-judged (UIN product codes, then each candidate's
   title and cover clause read), `results/spec_product_lines.json`,
   `python scripts/check_spec_product_lines.py`.
4. **The three limitation entries** (`docs/LIMITATIONS.md`, Track B 21 to 23;
   short forms in `docs/PAPER_FACTS.md` §18 items 12 to 14):

   > **21. A3 label noise is unmeasured (C5 dropped).** The A3 entailment labels
   > are made by a script from the award's outcome (ENTAILED from "dismissed",
   > CONTRADICTED from "allowed", NOT_MENTIONED from grounds not pleaded;
   > `src/bima/eval/entailment.py`), and no person has checked a sample. Every
   > A3 accuracy and F1 is agreement with those labels, so label errors cap and
   > blur every comparison between models on A3. The kit that would measure the
   > error rate (200 test examples, two people) is `tools/b8_a3_labels`.
   >
   > **22. Detector precision for D3 and D4 stays withdrawn; D1 and D2 are
   > builder-checked only (C6 dropped).** D1 49/50 and D2 50/50 were judged by a
   > rule written by the people who built the detectors (D2's check is close to
   > tautological); D3 and D4's 50/50 were withdrawn as circular. No detector's
   > precision has been judged by a person (`reports/HEADLINE_NUMBERS.md` V1-6;
   > kit `tools/b8_detectors`).
   >
   > **23. B1 relevance is a proxy only (C8 dropped).** Retrieval is scored by
   > Jaccard overlap of regex-read denial grounds (≥ 0.5), under which 41.2% of
   > the corpus counts as relevant to a query; no person has judged whether a
   > retrieved award would help the case. B1's nDCG@10 and Recall@50 measure
   > agreement with that proxy, not usefulness (kits `tools/b8_relevance`,
   > `tools/b8_relevance_short`).

#### What was done

1. **Annotator A committed** unchanged from Track A's checkout (`e8bb5e3`,
   sha256 `1a9548…951e`) with its notes, before anything compared it.
2. **Scoring rule written and committed before the first run**
   (`docs/R6_SCORING.md`, `1431969`). The owner's point 2: a percentage of
   the deductible is its own basis (`pct_ded`) and never matches a percentage
   of the sum insured; a room category ("single private room", "shared")
   reduces to one of five categories and never matches a rupee or percentage
   cap (which one is operative is for the review); "Covered up to Sum
   Insured" is no limit; "Rs 3,000 or Shared Room" matches only the same
   pair. Anchoring v2 accepts a quote found in either PyMuPDF's text (what B
   saw) or `pdftotext`'s (what A used), and lets category labels through on
   the quote alone (v1 rejected the guide's own "voluntary", "zone",
   "age above N" whenever the clause words them differently).
3. **Two amendments after the first run**, recorded in the rule with reasons.
   (1) B wrote the quote "unknown" 47 times; such quotes now count as empty,
   so view N treats B's unquoted "none" like A's. (2) **A defect in my rule:**
   when both annotators gave a value and both quotes failed the page check,
   the cell scored "both unknown" and went into the silver set as "not
   stated" without review (p13 room rent, both Rs 2,000; p18 cataract
   Rs 40,000 per eye). Such cells are now "unanchored", undecided, and on the
   review page. The first run's numbers rested on the defect and are not kept.
4. **Why quotes fail:** A's 10 are all table text that this machine's
   `pdftotext` orders differently; B has 29 real quotes off the stated page
   (15 exactly one page later) and 5 whose number isn't in the quote.
5. **Importer** `scripts/import_r6_review.py`: final silver (owner's answer
   overrides), audit error rate on the 20 agreed cells (Wilson), parser and
   each annotator against the final silver per field and set. Tested end to
   end on a fake export; a fake can't be written to `results/`.
6. **Parser weak spots the comparison shows** (hosp21, N): room limit
   precision 1/9 (five times the parser filled a room category where neither
   annotator found a room limit stated); ICU recall 0/7; exempt heads 0/5;
   proportionate deduction recall 5/16. Strong: day care 11/11, AYUSH 12/12,
   specific-disease waiting 9/9 precision.
7. **C5, C6, C8** recorded in `docs/LIMITATIONS.md` and `docs/PAPER_FACTS.md`;
   the D3/D4 withdrawal row in `HEADLINE_NUMBERS.md` now says the re-check
   was dropped. Kits left in place, untouched.
8. **C3 and C4:** no result file has arrived in Track A's checkout
   (`tools/handcalc/` and `tools/term_review/` hold only the kits). Nothing
   was run that would reveal the engine's or the other person's answers.

#### Decisions needed from the owner

1. **Restate the library count?** 110 of 130 specs are standalone
   hospitalisation products. Options: (a) restate V1-1 and every coverage
   figure on the 110, keeping 130 as "parsed"; (b) keep 130 and add a
   footnote; (c) also remove the 8 non-hospitalisation specs from the
   library the demo searches. I recommend (a) plus (c) for the 8, keeping
   add-ons labelled as riders. Track A has a `NEEDS-A` for the advisor.
2. **C1 time:** 131 required items, about 2 h 10 min; the 30 optional items
   on the four non-hospitalisation policies add about 30 min.

#### Feature rows changed

None in `FEATURES.md` (R6 is research, not a feature). `NEEDS-A` added in
`TASKS.md` (18 Nov).
