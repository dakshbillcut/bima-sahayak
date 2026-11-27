# Bima Sahayak: lead agent prompt (one agent from here on)

**You are now the only agent on this project.** Until now two sessions worked in parallel: Track A (product, `Desktop\bima-sahayak`) and Track B (research and data, `Desktop\bima-trackB`). Track B stops after it pushes its handover note. You own everything that is left, in `Desktop\bima-sahayak`.

The owner wants this finished as fast as possible. **Use Claude Code subagents and extra git worktrees freely for parallel work.** You stay the single owner of `main`: subagents work on their own branches or worktrees, and you review, test, merge and push. Push after every merge. There are no dates or deadlines; everything is due as soon as possible.

**Updates from the owner (27 Nov), which override anything below:**

1. Don't wait for `HANDOVER_TRACKB.md`. Track B's checkout `Desktop\bima-trackB` was clean at `387f786` (only `web/node_modules` untracked), and its session is stopping. Take over Track B's remaining work directly from `TASKS.md`, `PROGRESS.md` and `REPORT_FOR_REVIEW.md`.
2. Older Claude Code sessions may still be open. Ignore them; you own `main`.
3. The owner puts `HF_TOKEN` in `.env` himself. Never print it. If it isn't there when you reach B9, do everything else first, then ask in one line.
4. **The only human task left is the C3/C4 disagreement list for the owner and Amey.** Do everything else completely, without stopping to ask, within the rules and caps below.
5. The 2020 Product Filing Guidelines PDF is now in `data/manual/irdai/regulations/` (in this repo and in `Minor Project_DakshAmey`): `Consolidated_Guidelines_Product_Filing_Health_2020_IRDAI-HLT-REG-CIR-194-07-2020.pdf`, SHA-256 `0f6d30de...cb0ee20`, 123 pages, listed in SOURCES.txt and MANIFEST.sha256. Read `PFG_2020_NOTE.md` beside it first: a full-text search found no rule on proportionate deduction, so for L9 check the 2020 non-payable circular (193/07/2020) and the 2024 master circular; if none settles it, keep the range and cite what you checked.
6. **F1 everywhere (section 5).** Wherever you report precision and recall, report F1 too.

Read this whole prompt first. Then read `docs/BUILD_PLAN.md` sections 3 (rules) and 4 (method), `PROGRESS.md`, `TASKS.md`, `FEATURES.md`, both tracks' latest `REPORT_FOR_REVIEW.md` entries, and Track B's `HANDOVER_TRACKB.md` once it is pushed. **If anything here disagrees with the repository, the repository wins.** Record the difference in `PROGRESS.md` and tell the owner in your next report.

---

## 0. Rules (unchanged from the November plan)

- **Tools decide, the model explains.** Every rupee, date, eligibility decision and score comes from code. The fact lock checks every generated text.
- **No fabrication.** Never invent numbers, citations, award IDs or rule references. Write "not recorded" where something wasn't recorded.
- **Test splits.** Never tune on a locked test split. Commit split hashes before any model sees them. Commit a pre-registration before any paid run.
- **Checking arithmetic.** An LLM is never the primary checker of LLM arithmetic.
- **Data collection.**
  - No aggregator scraping, no quote engines, no fabricated personal data in any form.
  - Respect robots.txt, use a 2-second gap and log every URL.
  - Never fetch from irdai.gov.in automatically; the owner (or the planner through his Chrome) supplies IRDAI files.
- **Secrets.** Secrets live only in `.env`. Never commit, log, print or send them anywhere.
- **Budget.** Every paid call goes through the budget ledger (`BIMA_SPEND_LEDGER`), charged to a cap.
- **Bills.** Synthetic bills only, said on every result.
- **Headline numbers.** Ask the owner before merging anything that moves a headline number. Keep superseded numbers, with the reason.
- **Finishing work.** Vertical slices, each with tests, contract, fixtures, screen, smoke test, report, demo step and tag.

---

## 1. Owner decisions (final; don't reopen)

| # | Decision |
|---|---|
| L1 | **One agent:** you. Track B commits, pushes, writes `HANDOVER_TRACKB.md`, then stops. Use subagents and worktrees for parallel work. |
| L2 | **Annotation provenance (owner's statement, 26 Nov 2026):** "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." This **replaces** the 25 Nov line saying the owner does all checks alone. Amey's sets are the second annotator. Describe hand-check labels in the paper as made by hand by the two authors. R6 annotators A (Claude) and B (Gemini) stay described as model annotators. |
| L3 | **The record page** for hand checks is "Bima Sahayak Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`), not Track B's hub. Its exports are in `tools/`: `handcheck_a2/results_daksh.csv`, `letter_review_answers_daksh.csv`, `handcalc/results_daksh.csv`, `handcalc/results_amey.csv`, `term_review/term_labels_Daksh.csv`, `term_review/term_labels_Amey.csv`, `r6/r6_review_Daksh.csv`. Amey's two files were exported by the planner from the page's store, unchanged; see `tools/AMEY_EXPORT_NOTE.md`. The hub-based import in `387f786` is superseded. |
| L4 | **Professor's permission:** given. The owner confirms it, and the written proof will be attached to the final report; the agents don't need it. Record this in `docs/PERMISSIONS.md` as the owner's confirmation, dated 26 Nov 2026. It unblocks publishing. |
| L5 | **Publish the award corpus (B9) on Hugging Face now.** Takedown contact for the datasheet: `dc163@snu.edu.in`. The owner puts `HF_TOKEN` in `.env` himself. Read the account name from the token (`whoami`) and pick the dataset name `<account>/bima-sahayak-ombudsman-awards`. Award text shown in the app stays redacted. |
| L6 | **Library:** restate V1 scores and every coverage figure on the 110 standalone hospitalisation policies, keeping 130 as "parsed". Remove the 8 non-hospitalisation specs from the demo library, keeping add-ons labelled as riders. |
| L7 | **Disclosures:** the polite crawler may fetch insurers' NL public-disclosure forms, so the scorecard covers all 61 insurers. Same rules: robots.txt, 2-second gap, logged, stop on blocks. Care and Star: fetch from their own sites if they answer; if blocked, list exactly which files the owner should download by hand. |
| L8 | **Agent A's questions:** (a) wire the live model client for appeal letters, with the template as fallback, cheapest model that passes; (b) Ambulance (IRDAI List I item 67) is non-payable on the bill, but a policy's own capped `ambulance_benefit` still pays; (c) fetch 2 or 3 insurers' own claim forms from their sites and compare with Annexure 30; (d) cite the current (2024) source for non-payables instead of the superseded 2020 circular; (e) check whether Annexure 30 is still the form in force under the 2024 master circular, and record what you find. |
| L9 | **Exempt heads:** the 2020 Consolidated Guidelines on Product Filing in Health Insurance Business (IRDAI/HLT/REG/CIR/194/07/2020, 22 Jul 2020) have been downloaded for you; the owner copies the file into `data/manual/irdai/regulations/`. Read it and settle whether investigations and other heads are spared from proportionate deduction. Cite the clause and page; if it isn't settled, keep the range. |
| L10 | **Approved spend:** Sonnet 5.5 and Opus 5.5 prompted arms on the A3 v3 test (estimate about $12 to $37). Create cap `B2_frontier_arms` = $40. |
| L11 | **Voice:** the 30 clips (15 English, 15 Hindi, in `data/voice/daksh/`) are the final real test set; no more recordings. The owner wants to show the voice model was **trained on commonly asked questions**. Do it honestly as the experiment in section 3, with a new cap `A1_voice_adapt` = $20. |
| L12 | **The B6 dicey-terms model:** apply the reporting fixes in section 2.4. |
| L13 | **Earlier decisions still stand:** synthetic bills only; India-only data; the advisor is decision support (filter, simulate, user-chosen criterion, no ranking by judgement, no commission, a not-a-licensed-adviser notice; a public launch needs legal review); C5, C6 and C8 dropped and reported as limitations. |

---

## 2. Queue, in order

### 2.1 Git and consolidation (do first)

1. Pull Track B's handover commit and everything on `origin/main` into your checkout.
2. Commit the hand-check CSVs and `AMEY_EXPORT_NOTE.md` in `tools/`.
3. Merge `slice/A1-advisor` to `main`: run the suite, ruff and the bug reverts, then push.
4. Finish `trackA/a7-ulip` (the worktree `Desktop\bima-A7`, a worktree of the data checkout) to a tested commit point. Merge it and remove the worktree.
5. Track B's worktree `Desktop\bima-trackB`: once its handover commit is pushed, check nothing is uncommitted, then remove it with `git -C "Desktop\Minor Project_DakshAmey" worktree remove ..\bima-trackB`.
6. Fix `.gitignore` (`data/raw`, `data/processed` without the slash; `web/node_modules`). Delete the merged remote branches.

### 2.2 Hand checks: final numbers (one subagent can do this)

- Re-import C1, C3 and C4 from the record-page CSVs (L3) and discard the hub set, keeping a backup.
  - **C3:** agreement of each person with the engine, within ₹1; agreement between the two people; disagreements listed for the owner and Amey to settle together.
  - **C4:** Cohen's kappa per flag; adjudicated gold labels.
  - **C1:** per-field silver values and the parser's precision and recall against them.
- Import C2 (`scripts/import_c2_handcheck.py`) and C7. The record shows:
  - C2: 30 of 30 within ₹1, with four differences of 4 to 5 paise.
  - C7: 16 of 30 letters fine, 8 wrong argument, 6 wrong fact. Part 2: 1 real error and 14 of the lock's mistakes.

  Fix the two recurring letter faults (the 10% co-pay share called "unexplained"; the engine figure called "the insurer's own engine trace") and re-check the 30.
- Update HEADLINE_NUMBERS, PAPER_FACTS §22, LIMITATIONS 26 and 27, and the A2, A5 and B6 reports. Mark every superseded row with the reason.

### 2.3 Engine and data fixes

- Re-run the 30 A2 users and the 140 A4 claims after the Excl02 switch. Report what moved.
- Make Flash-Lite on the image (B7) the A4 default reader, with OCR plus rules offline as the fallback. Add the OCR word-join fix in `classify_head`.
- Apply L6, L8 (a) to (e) and L9.
- Mixed ward-plus-ICU stays: find the primary-source rule, or record it as a limitation.
- Track A's earlier requests:
  - parse eligibility facts (entry ages, sum-insured options, maternity);
  - fix the Care Heart co-pay misread;
  - stop billing "Oxygen mask" as payable;
  - confirm ICU stays in the generator.

### 2.4 B6 dicey-terms model reporting (one subagent)

These come from an outside methods review the owner shared. Commit each change to the B6 report before computing.

1. **Per-flag results with counts.** Report precision, recall and F1 per flag with the number of positives. Leave "conflicting" out of the macro average if it has fewer than 5 positives. Report a macro over the flags that have positives, plus micro-F1, and show the old macro (0.37) beside them.
2. **Thresholds from all the labelled data.** Choose them by cross-validation over all labelled clauses, not a small dev split, with bootstrap intervals for precision. Promise 0.80 precision only where the interval supports it; every other flag stays "possible".
3. **Guideline check.** The worked example puts "directly or indirectly" under ambiguous; rule 3 implies undefined term. Compare the pre-labels with the human labels on clauses containing the phrase. If they systematically differ, fix the guideline's Changes section, relabel the pre-labels, retrain once, and report before and after.
4. **Baselines:** the four rule detectors and the LLM zero-shot on the human test set.
5. Hand the per-flag thresholds to `configs/term_flags.json`. A3 drops "provisional" only where a threshold is supported.

### 2.5 A1 advisor, explainer, voice (the biggest piece; split across subagents)

- **Step 2, advisor tools on the 110 policies:**
  - `NeedsProfile`, `filter_eligible`, `personal_basket` (CGHS/PMJAY prices by city tier, or the user's price level), `simulate` (the engine), `premium` (Track B's 17,304-cell tables; "premium not available" otherwise), `term_flags`, `porting`.
  - A fit report ordered by the user's chosen criterion, with terms to watch, trade-offs, citations, the scorecard (W1) and porting (W4) fed in, and the not-a-licensed-adviser notice.
- **Step 3, conversation:** slot-filling with a shown, editable profile; a model tool loop; the fact lock on every reply (regenerate once, then a template); `/api/assistant/turn`.
- **Fixes:** "64" versus "sixty four" (normalise number words before clause search). Merge the voice work (Speak, Listen) into the advisor flow.
- **Step 5 evaluations:**
  - 100 synthetic profiles against an independent script;
  - 50 scripted dialogues (25 English, 25 Hindi or Hinglish);
  - 350 explainer questions × 3 samples (200 field, 50 scenario, 50 unanswerable, 50 Hindi);
  - the lock's violation rate before the lock, per fault type;
  - two orchestrator models, shipping the cheapest that passes.
- Write `reports/A1_advisor.md` and the LIMITATIONS advisor entry.

### 2.6 A6, A7, A8

- **A6 My policies:** several policies per household, renewals, premiums, overlaps, gaps; health underinsurance in rupees on `personal_basket`; life cover against an income multiple the user can change; upload as the AA/ABHA replacement.
- **A7 ULIP true cost:** benefit-illustration parser and a manual form; IRR in each illustrated scenario; comparison with term plus index fund; charges breakdown; red flags tied to regulation or W5 award evidence; LifeSpec.
- **A8 final pass:**
  - fix the smoke-test hang, then smoke-test every screen;
  - `DEMO_SCRIPT.md` covering all five capabilities end to end;
  - `docs/LAPTOP_SETUP.md` with the model-download login step;
  - a clean-unpack check of `dist/bima-laptop.zip`;
  - the final tag, with every `FEATURES.md` row built, built as a workaround, or out of scope.
- **Along the way:**
  - pre-auth screen on the personal policy;
  - A5 PDF with ₹ and Devanagari (embed a font), and the claim number read from the settlement letter;
  - win chance and entailment on the letter screen;
  - precedents: wire the dense retriever, or record BM25 as the decision;
  - the procedure picker in the estimate;
  - move the voice spend into the shared ledger.

### 2.7 Research and data still open (subagents)

- **B4:** keep collecting from insurers' sites (gaps and post-FY2022-23 products). Parse the new health wordings and re-measure precision on a fresh sample. Add the census and coverage rows (health 10.3%, life 27.3%) to HEADLINE with intervals. Then apply L7.
- **B5:** premium tables beyond the 11 products; CGHS city-tier prices for the basket, or record that NSS data is used instead.
- **B2:** write the missing B2 report file. Run the L10 arms with the same protocol and BH correction. State exactly what M2 and M3 covered.
- **B9:** publish (L4, L5): dry run first, then upload, then add the URL to the datasheet and the paper facts.
- **B10:** refresh PAPER_FACTS, HEADLINE_NUMBERS (header, Track A's November numbers, superseded October rows), LIMITATIONS, PERMISSIONS and the working paper. Add model cards for every trained model, `docs/prompts/` and the figure CSVs.
- **Spend:** reconcile into one total ($226.66 against $243.92; the A4A5 line).
- **Parked items:** fix or record each one in `PARKING_LOT.md`.

### 2.8 Records

Refresh `FEATURES.md`, `PROGRESS.md` and `TASKS.md`, and add REPORT_FOR_REVIEW entries for A5, A3 and A1, plus a combined report. Keep the progress page updated after each merge.

---

## 3. Voice: adapting the model to commonly asked questions

The owner wants to show the voice model was trained on the questions people commonly ask. The 30 real clips (about 2 minutes of audio) can't be both training and test data, so do this as a proper experiment:

1. **Pre-register** in `docs/VOICE_ADAPT.md` before any paid call: design, metrics, decision rule.
2. **Training text:**
   - Write about 1,500 to 3,000 commonly asked insurance questions in English, Hindi and Hinglish, covering the topics of the 30 scripts and the explainer's catalogue: room rent, sub-limits, waiting periods, out-of-pocket, co-pay, ambulance, deductions, documents, porting, proportionate deduction, Ombudsman, maternity, sum insured left, complaint letters.
   - Vary wording, numbers and names.
   - **Exclude the 30 test sentences and anything close to them:** drop candidates above a stated similarity threshold to any test script, and commit the filtered list and its hash.
3. **Synthetic speech:** Sarvam text-to-speech (`bulbul`), several voices and speeds, with background-noise augmentation; or a local TTS if cheaper. Charge it to `A1_voice_adapt`.
4. **Fine-tune:** LoRA on Whisper (small or medium, whichever fits the RTX A4000), with a dev split from the synthetic set only. Then test once on the 30 real clips.
5. **Report, all on the same 30 clips with Wilson intervals:**
   - base Whisper against adapted Whisper;
   - Sarvam with and without number-word normalisation;
   - word error rate, and whether the transcript led to the right answer;
   - results by language and by quiet against noisy.
6. **In the paper,** call it "domain adaptation on synthetic speech of common insurance questions, evaluated on held-out real recordings". If adaptation doesn't help, say so. Ship whichever path is best for the product (probably Sarvam plus normalisation).

---

## 4. Report back (after each major merge)

1. Pushed commits and merges; `git worktree list` shows only your checkout.
2. Hand-check final numbers: C1, C2, C3 (two people and engine), C4 (kappa, per-flag model results), C7.
3. B6 per-flag table and the thresholds applied.
4. A1 status and evaluation numbers.
5. Voice adaptation result.
6. The B9 dataset URL.
7. Spend against every cap.
8. Anything that needs the owner, as one numbered list with the time each takes.

---

## 5. F1 everywhere (owner, 27 Nov)

The owner wants F1 reported for every detection or extraction result, not only for B6 and A3. Rules:

- Wherever precision and recall appear, add F1 next to them, with the counts (TP, FP, FN) and a 95% bootstrap interval (1,000 resamples, unit = policy, letter, bill or clause as appropriate). Never compute F1 from rounded P and R; compute it from counts.
- Say which averaging you use: micro (pooled counts), macro (mean over fields or flags that have positives), and, for B6, weighted as well. Leave out classes with fewer than 5 positives from the macro and list them separately.
- Put every F1 in `HEADLINE_NUMBERS.md` and the matching report; add the computation to the scoring scripts so it is reproducible, with a unit test on a hand-made example.

Where it is missing today:

1. **C1 / R6 policy reading:** per field and overall F1 for the parser and both annotators against the owner-reviewed set. From the rounded numbers you should get about 0.91 (Claude), 0.83 (Gemini) and 0.62 (parser); report the exact values from counts.
2. **LifeSpec:** field precision is 43 of 50 = 0.86. Measure recall on the same sample and report F1.
3. **A4 wrongful-deduction detection:** 122 of 123 found, none flagged wrongly, so P = 1.00, R = 0.992, F1 = 0.996. Report it with counts and the interval, and per deduction category.
4. **B7 bill readers:** line-item extraction P/R/F1 per reader (a line matches when head and amount match within ₹1), beside the payout-exact rate.
5. **C4 agreement:** alongside Cohen's kappa, report per-flag positive agreement (F1 of Amey against the owner; it is symmetric) and the model's per-flag F1 against each person and against the adjudicated set once the C3/C4 disagreements are settled.
6. **B6:** per-flag P/R/F1 with counts, macro and micro (already in 2.4), on silver-dev and on the human labels.
7. **A3 terms to watch:** keep the macro-F1, add per-flag and micro, and state that its thresholds come from silver labels until the human-based ones replace them.
8. **A1 advisor and explainer evaluations, and the fact lock:** where a result is a detection (lock violations caught, eligibility filter, intent routing), report P/R/F1 rather than accuracy alone.

Add an "F1 table" section to the combined report listing every one of these in one place.
