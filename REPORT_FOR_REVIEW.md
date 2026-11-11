# Report for review

Each track writes only under its own heading. Items follow BUILD_PLAN §8.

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

### Track A answers (plan Part 3)

**1. Every screen and API route that exists now.**

Screens (`web/src/App.tsx`): Before admission (`features/estimate`),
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
| `POST /api/appeal/eligibility` | V2: can the complaint go to the Ombudsman yet |
| `POST /api/appeal/letter` | V2: fact sheet, eligibility and one letter |
| `GET /api/policies/summary`, `POST /api/policies`, `POST /api/policy` | V1 scores: summary, list, one policy |
| `POST /api/scorecard` | W1 (Track B) |
| `POST /api/porting`, `POST /api/porting/policies` | W4 (Track B) |
| `POST /api/voice` | speech to text through Sarvam, or a reason it is off |

Answers 2 to 5 are written with A5 and A8, where each is checked against the
code rather than recalled; "not recorded" until then.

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
