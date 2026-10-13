# Bima Sahayak: Agent B (Track B, Research and Data)

## Part 1: Your kickoff

You are the **second** of two agent sessions working on Bima Sahayak at the same time, on the same lab PC. The other session is **Track A (product)**. The full plan, which you must read completely before doing anything else, is **Part 2 of this document**, below (Track A also saves it in the repository as `docs/BUILD_PLAN.md`). Everything in it applies to you: the decisions (section 2), the rules (section 3), how to work (section 4), the definition of done, the budget caps, when to ask (section 7), what to report (section 8), the facts the paper needs (section 9) and the completion contract (section 10).

This message only tells you what is different for you.

**There are no dates. Every task is due as soon as possible.** Start now, work through your queue in order, and never sit idle waiting for Track A.

---

### 1. Your first hour: start without touching the repository

Track A is doing T0 right now: creating the git repository and making the first commits. Until it announces `T0 done at <hash>` in `PROGRESS.md`, **do not edit, create, move or delete anything inside the repository folder**, and do not run `git` commands that write (no `init`, `add`, `commit`, `checkout`, `stash`). Reading is fine.

Meanwhile, do task **B1**:

1. Read the plan, your predecessor's 9 October handoff, `reports/00` to `reports/08`, `results/paper_tables.json`, `TASKS.md` and the source tree.
2. Draft, in a folder **outside** the repository (`../bima-trackB-drafts/`):
   - `EXPLAINED.md` (plan, task T1: all ten sections)
   - `INVENTORY.md` (every library with its pinned version, dataset, model, file size and hash)
   - `PAPER_FACTS.md` (plan, section 9: all nineteen items and the five questions)
   - `HEADLINE_NUMBERS.md` (every number the paper should quote, with n, interval, source file and reproduce command)
3. Check `PROGRESS.md` every 20 to 30 minutes for `T0 done`.

### 2. As soon as T0 is done

1. Create your worktree: `git worktree add ../bima-trackB -b trackB/t1-docs`. **Work only inside `../bima-trackB` from now on.** Never edit files in the main checkout; that is Track A's.
2. Move your drafts into it (`docs/EXPLAINED.md`, `docs/INVENTORY.md`, `docs/PAPER_FACTS.md`, `reports/HEADLINE_NUMBERS.md`), commit, rebase on `main`, run the suite, and merge.
3. Next, before anything else: build **`src/bima/llm/budget.py`**, the shared spend ledger (plan, section 4.6), with tests, on its own branch. Merge it and announce `budget ledger merged at <hash>` in `PROGRESS.md`. Track A's LLM features are waiting on it.

### 3. Your queue, in order

Use a new branch for each item (`trackB/<task>`). The plan's section 6 has the dependencies and what to do while one isn't ready.

| # | Task | Plan section |
|---|---|---|
| B1 | Read-only drafting (above) | T1, section 9 |
| B2 | Worktree, commit the drafts, **budget ledger** | 4.6, 4.7 |
| B3 | Finish T1: `EXPLAINED.md`, `INVENTORY.md`, `HEADLINE_NUMBERS.md`, `PAPER_FACTS.md` complete | T1, section 9 |
| B4 | **V1 step 1:** parse the 211 health wordings into PolicySpecs. Announce the handoff with a commit hash and counts (parsed / executable / failed with reasons). Track A builds V1's scores on top of it | V1 |
| B5 | Start **R2** and **R3** as background jobs; write `RUNNING:` lines in `PROGRESS.md` with expected end times | Research tasks |
| B6 | **W1:** insurer scorecard from published data | W1 |
| B7 | **R5** (Anthropic paraphrase study and guided completion, cap $14) and **R4** (56 uncertain CIS) | Research tasks |
| B8 | **R8** (product-name linking of awards to wordings) and the **W5 research add-on** (red flags in mis-selling awards) | Research tasks, W5 |
| B9 | **W4:** switching and porting advisor | W4 |
| B10 | **R7:** bill reading on synthetic bills only | Research tasks |
| B11 | **R6:** silver PolicySpecs, only after the owner says the demo has happened | R6 |
| B12 | Final `HEADLINE_NUMBERS.md`, `PAPER_FACTS.md` and Track B report | Section 8 |

Collect R2's and R3's results whenever their jobs finish, whatever item you are on, and put the numbers in `HEADLINE_NUMBERS.md`.

### 4. What you own, and what you never touch

**You own** (only you edit these): `src/bima/llm/budget.py`; changes under `src/bima/parsing/` for the 211 wordings; `src/bima/scorecard/` (W1); `src/bima/porting/` (W4); research scripts and `reports/R*`; `docs/EXPLAINED.md`, `docs/INVENTORY.md`, `docs/PAPER_FACTS.md`, `docs/PERMISSIONS.md`; `reports/HEADLINE_NUMBERS.md`. For W1 and W4 screens and endpoints: `src/bima/api/scorecard.py`, `src/bima/api/porting.py`, `web/src/features/scorecard/`, `web/src/features/porting/`.

**You never edit:** `src/bima/engine/`, `src/bima/eval/gate.py`, `src/bima/eval/metamorphic.py`, `prototype/app.py` and the API router, the `web/` shell (layout, routing, shared components), `requirements-demo.txt`, `DEMO_SCRIPT.md`, `docs/LAPTOP_SETUP.md`. If you need a change there, write a `NEEDS-A:` line in `TASKS.md` saying what and why, then carry on with your queue.

**Shared files** (`TASKS.md`, `PROGRESS.md`, `REPORT_FOR_REVIEW.md`, `FEATURES.md`, `PARKING_LOT.md`): write only under the `## Track B` heading.

**If a `NEEDS-B:` line appears in `TASKS.md`**, handle it at the start of your next work block.

### 5. Working alongside Track A on one machine

- **Before a long GPU or CPU-heavy job**, write `RUNNING: <job>, expected end <time>` in `PROGRESS.md`, and remove it when the job ends. Track A won't take laptop speed or memory measurements while one is active.
- **Git:** commit at least once per green step. Rebase on `main` before every merge, run the full suite, `scripts/verify_silent_bugs.py` and ruff inside your worktree, then merge. If you break `main`, fixing it comes before anything else.
- **GitHub:** Track A connects the remote once the owner links their GitHub account. After that, push your branches at least once per work session.
- **Budget:** every API call goes through `budget.py`. If a call would exceed a task's cap, stop and ask; don't work around the ledger.

### 6. Reporting

Write your part of `REPORT_FOR_REVIEW.md` under `## Track B`, using the nine items in the plan's section 8, at the end of each work session and at each merge that completes an item. Your **first report**, after B3, must include the complete `docs/EXPLAINED.md`, `docs/INVENTORY.md`, `docs/PAPER_FACTS.md` (with answers to the five questions) and `reports/HEADLINE_NUMBERS.md`. These are what I will use to explain the project to its owner and rewrite the paper, so completeness matters more than polish. Where something wasn't recorded, write "not recorded"; don't reconstruct it.

---

# Part 2: The Shared Build Plan

You are continuing work on **Bima Sahayak**, the repository you have been building on the lab PC. This document replaces the earlier continuation prompt. Phases 0 to 8 of that prompt are done; do not redo them.

**This is the shared plan, and you are Track B (research and data).** Your kickoff in Part 1 above says what is different for you; where Part 1 and this plan differ, Part 1 wins for Track B. Track A runs this same plan at the same time in another session. How the two work together is in section 4.7.

**There are no intermediate dates. Every task is due as soon as possible.** Work continuously through your track's queue (section 6), never idle waiting for the other track, and report when something is at risk.

Read this whole document before you change anything. Then read, in this order: your own 9 October handoff (`dist/bima-handoff.zip` contents, or `reports/00` to `reports/08`), `results/paper_tables.json`, `prototype/README.md`, and the current `TASKS.md` / progress log if one exists. **If anything in this document disagrees with what is actually in the repository, the repository wins. Write the disagreement down in `PROGRESS.md` and tell me in your next report.**

You will work through five kinds of task, in this order:

1. **Protect the work** (git), first, and commit continuously from then on.
2. **Explain everything you have done**, so I can explain it to the project owner, who is not an ML specialist.
3. **Make the demo run on the owner's personal laptop**, with a frontend the owner can redesign there with their own coding agent.
4. **Build the remaining features as vertical slices**: V0 to V4, plus W1 to W5, which are buildable versions of the features earlier marked "not doable".
5. **Research tasks**, and the **facts the paper needs** (section 9).

**The owner's main concern is that most of the original brief is still unbuilt. Treat finishing the feature list as the goal.** Section 10 is a completion contract: every feature in the original brief ends as *built*, *built as the workaround version*, or *out of scope with a written reason*. Nothing is dropped silently.

---

## 1. Where things stand (from your 9 October handoff)

| Item | State |
|---|---|
| Tests | 537 passing; 20 of 20 bug reverts caught by `scripts/verify_silent_bugs.py`; ruff clean |
| Git | **Nothing committed.** About 190 changed paths. `.env` is gitignored |
| Corpus | 15,814 awards; 8,249 new life awards in `awards_recent.jsonl` not yet folded into Phase 7 |
| Policies | 76 executable PolicySpecs; 211 health wordings not parsed |
| Prototype | `prototype/app.py` + `index.html` + `scenarios.json`; calls `bima.engine.claims.adjudicate` and `bima.eval.gate.gate` live; stdlib + pydantic; offline |
| Gate | Two-sided interval; 704 of 704 under-payments caught; zero false alarms over 560 claims on seven seeds |
| Paper | The owner's paper (v3) quotes the old n = 12 and n = 26 numbers. It needs your current numbers |
| Budget | About $2 of API headroom before the top-up below |

---

## 2. Decisions already made (do not reopen these)

The owner made these on 13 October. Build to them. If one turns out to be impossible, stop and report with options; do not quietly substitute something else.

| # | Decision | What it means for you |
|---|---|---|
| D1 | **Build four features**: (a) policy issues report + scores, (b) appeal + Ombudsman letters, (c) policy explainer Q&A, (d) ULIP / endowment true-cost check | Plus a small pre-admission estimate (V0) because the engine already does it. Order and time boxes are in section 6 |
| D2 | **Demo contents**: trained models running offline on the laptop; live LLM explanations; voice input through a **Sarvam API key**; no voice model running on the laptop | Speech goes browser → backend → Sarvam API. Every LLM or voice feature must also work in an offline fallback mode |
| D3 | **Frontend**: React + Vite | In its own folder (`web/`). Its build output is served by the Python backend, so running the demo needs Python only. Node is needed only to edit the UI |
| D4 | **Git**: private GitHub repository. **The owner will connect their own GitHub account** | Commit locally from the first hour; push as soon as the remote is available. Section 5, task T0 |
| D9 | **The "not doable" features get buildable versions** (W1 to W5) | Insurer scorecard from published data; pre-authorisation pack; "My policies" with underinsurance checks; switching and porting advisor (no sale); mis-selling red flags. Section 5 |
| D10 | **Two sessions run in parallel from the start** | Track A (product slices) and Track B (research, data-heavy slices) in separate git worktrees. Sections 4.1 and 4.7 |
| D5 | **API budget**: about $25 added for all remaining work | Allocation and hard caps in section 4.6 |
| D6 | **Gold PolicySpecs**: done after the demo, mainly by model annotators, with under one hour of human time | Not gold; call them "silver, human-audited". Design in task R6 |
| D7 | **Permissions**: the owner reports that their professor obtained permission to use and release the corpus | Record this in `docs/PERMISSIONS.md` (task T0). Personal names in awards are still redacted before any public release |
| D8 | **Hospital bills**: synthetic only, and the paper says so | B3 runs on synthetic bills only, clearly labelled. No outreach for real bills |

---

## 3. Rules that do not bend

These carry over from earlier work. Breaking one of them makes the result unusable, however good it looks.

1. **Tools decide, the model explains.** Every rupee amount, date, eligibility decision, score and IRR comes from deterministic code. An LLM may choose which tool to call and may phrase the result. It never produces a number that reaches the user.
2. **Every claim about a policy cites a clause** (document, section, page) or is labelled as not found.
3. **No LLM is the main checker of another LLM's arithmetic.** The gate and deterministic checks do that.
4. **Never tune on a locked test split.** If a test split has been looked at for tuning, say so and stop using it as a test split.
5. **Never fabricate a number, an award ID, a citation or a rule reference.** If you cannot find it, write "not found".
6. **Legal and regulatory text comes from the primary source** (IRDAI circular, Insurance Ombudsman Rules, CIO site), with the URL and date retrieved stored next to it. Your memory of a rule is not a source.
7. **Secrets** live only in `.env`, which stays gitignored. Never log keys, never send them to the frontend, never commit them. Commit a `.env.example` with empty values.
8. **No scraping of PolicyBazaar or any aggregator**, and no fabricated personal data submitted to any form.
9. **The owner's email address** is used only for git authorship if needed. Never send it to any other service.
10. **Report honestly.** Separate "measured", "checked by hand" and "assumed" in every report. A smaller true result beats a larger shaky one.

---

## 4. How to work

### 4.1 Vertical slices, not horizontal layers

Do **one feature at a time, end to end**, before starting the next. A slice goes through every layer: data → deterministic logic → API endpoint → UI screen → tests → evaluation → demo script step. Do not build "all the parsers", then "all the endpoints", then "all the screens". Half-built layers cannot be demoed, and if time runs out they are worth nothing.

Inside each slice, first build a **walking skeleton**: the thinnest version that works through every layer with real data on one example (one policy, one letter, one question). Commit it. Then deepen it. If time runs short, a working skeleton is still a demo; an unfinished deep layer is not.

Long GPU or batch jobs (tasks R2, R3) may run **in the background** while you code a slice.

**Two tracks, in parallel.** There is more work than one session can finish quickly, so two sessions run at once, each in its own `git worktree` on its own branches. Track B has a short kickoff message (`docs/TRACK_B_KICKOFF.md`):

- **Track A, product:** T2, V0, W2, V1 steps 2 to 4, V2, V3, W3, V4 + W5.
- **Track B, research and data:** T1, R1 to R8, W1 (the scorecard, which is mostly data work), W4 (the porting rules are mostly reading regulations), and V1 step 1 (parsing the 211 wordings), handed to Track A when done.

Each track does one slice at a time, from its own queue in section 6. Files have one owner track (section 4.7); shared modules (`bima/engine`, `bima/eval/gate.py`) change only on Track A. Both tracks update the same `TASKS.md` and `PROGRESS.md` on `main`, each under its own heading.

### 4.2 Before you write code for a slice

Write a short plan in `TASKS.md` under the slice's heading:

- the user-visible outcome, in one sentence
- **acceptance criteria** you can check (for example: "for all 76 executable specs, the coverage score is in [0, 100] and adding a 10% co-pay never raises it")
- the files you expect to touch
- what you will measure, and on what data
- the estimate (the time box)

Then proceed. You do not need approval for a plan unless it touches something in section 7.

### 4.3 While you code

- **Tests first** for any logic: known-answer tests (hand-computed examples), edge cases, and metamorphic tests (relations that must hold, such as monotonicity). A test you wrote after the code tends to test what the code does, not what it should do.
- **Small diffs, one concern per commit.** No drive-by refactors. If you see something worth fixing outside the slice, write it in `PARKING_LOT.md` and keep going.
- **Never edit or delete a test to make it pass.** If a test is wrong, fix it in its own commit with a message saying why it was wrong.
- **Pin dependencies.** Add a library only when it earns its place; record name, version and reason in `docs/INVENTORY.md`.
- **Determinism:** fixed seeds; LLM responses cached to disk keyed by (model, prompt hash, parameters), so tests and fixtures never call a live API.
- **Provenance:** every generated result file records the git commit, command, data version and date.
- **Read before you write.** Look at the existing module before adding a new one; reuse `bima.engine`, `bima.eval.gate`, `bima.eval.metamorphic`, `bima.eval.stats` and the parsers rather than writing parallel versions.

### 4.4 Definition of done for a slice

A slice is done only when **all** of these hold. Run them, do not assume them.

1. Unit, known-answer and metamorphic tests for the new logic pass.
2. The full suite passes, `scripts/verify_silent_bugs.py` still catches every bug revert, and `ruff` is clean.
3. The endpoint is documented in `web/API_CONTRACT.md`, its fixtures are regenerated by `scripts/make_fixtures.py`, and the contract test passes (section 5, T2).
4. The screen works in `web/` (plain styling is fine; the owner will redesign it).
5. The demo smoke test passes in offline mode (section 5, T2).
6. Evaluation numbers, with intervals, are in `reports/Vx_<name>.md`, each with the command that reproduces it.
7. `DEMO_SCRIPT.md` has a step for the feature, with the exact input to use.
8. `PROGRESS.md` and `TASKS.md` are updated, the branch is merged to `main`, and `main` is tagged `v0.<n>-<slice>`. The laptop zip in `dist/` is rebuilt.

`main` must always pass the suite, and the demo must always run from `main`.

### 4.5 Stop rules

- **Time boxes** in this plan are estimates of working time, not dates; go faster where you can. If a slice reaches 1.5× its estimate, stop. Commit what works behind a feature flag, write the status in `PROGRESS.md`, and move to the next slice in your queue. Report the overrun.
- **Uncertainty:** if you are unsure what the owner would want, and the choice is expensive to reverse, stop and ask (section 7). Ask with two or three concrete options and your recommendation, not an open question.
- **Three failed attempts** at the same fix: stop, write down what you tried, and move on.
- **Context:** keep `PROGRESS.md` current (done, in progress, next, open questions, last green commit) so a fresh session can resume from it alone.

### 4.6 Budget

The top-up is about $25. Enforce it in code: a `bima/llm/budget.py` ledger that records every call's cost and **refuses** a call that would exceed its task's cap. Log spend to `results/spend.jsonl`.

| Use | Cap |
|---|---|
| R5: Anthropic prompt-paraphrase study (~$12.93) + guided completion at n = 200 (~$1) | $14 |
| V2 and V3 development and evaluation | $5 |
| Demo rehearsals and final fixture recording | $3 |
| Reserve (ask before using) | $3 |

Use the cheapest model that does the job during development, and record the final model ID used for each feature. Sarvam has its own key; use its free credits and report what the demo costs per minute of audio.

### 4.7 Working in parallel (both sessions follow this)

1. **Separate worktrees.** Track A works in the main checkout. Track B works only in `../bima-trackB` (`git worktree add ../bima-trackB -b trackB/<task>`). Neither session edits files in the other's worktree.
2. **File ownership.** Each file has one owner track. Only the owner edits it; the other track asks through `TASKS.md`.

   | Owned by Track A | Owned by Track B |
   |---|---|
   | `src/bima/engine/**`, `src/bima/eval/gate.py`, `src/bima/eval/metamorphic.py`, `prototype/app.py` and the API router, `web/` shell (layout, routing, shared components), `requirements-demo.txt`, `DEMO_SCRIPT.md`, `docs/LAPTOP_SETUP.md`, V0 to V4, W2, W3, W5 code | `src/bima/llm/budget.py`, `src/bima/parsing/**` changes for the 211 wordings, `src/bima/scorecard/**` (W1), `src/bima/porting/**` (W4), research scripts and `reports/R*`, `docs/EXPLAINED.md`, `docs/INVENTORY.md`, `docs/PAPER_FACTS.md`, `reports/HEADLINE_NUMBERS.md`, `docs/PERMISSIONS.md` |

   Shared append-only files: `TASKS.md`, `PROGRESS.md`, `REPORT_FOR_REVIEW.md`, `FEATURES.md`, `PARKING_LOT.md`. Each track writes only under its own heading (`## Track A` / `## Track B`), so merges don't conflict.
3. **Track B's screens and endpoints** (W1, W4) live in their own files: `src/bima/api/scorecard.py`, `src/bima/api/porting.py`, `web/src/features/scorecard/`, `web/src/features/porting/`. Registering them in the router or navigation is a one-line change that Track B requests with a `NEEDS-A:` line in `TASKS.md`; Track A makes it at the start of its next work block.
4. **Requests between tracks:** a line in `TASKS.md` starting `NEEDS-A:` or `NEEDS-B:`, with what is needed and by when. Check for requests at the start of each work block.
5. **Merging:** rebase on `main` before every merge, run the full suite in your own worktree, then merge. Small merges, at least once per work session. If `main` breaks, the track that broke it fixes it before doing anything else.
6. **Handoffs** are announced in `PROGRESS.md` with a commit hash: "V1 step 1 done at `abc123`: 187 specs parsed, 142 executable". The receiving track starts from that commit.
7. **Shared machine:** before starting a long GPU or CPU-heavy job, write it in `PROGRESS.md` (`RUNNING:` with expected end time). Track A doesn't take laptop latency or memory measurements while a `RUNNING:` job is active.
8. **One budget ledger** (`budget.py`, built by Track B as its first coding task) is used by both tracks, with the caps in 4.6. Until it is merged, Track A uses only cached or template responses.
9. **Never wait.** If you need something from the other track that isn't ready, write the `NEEDS-` line, take the next item in your own queue, and come back when the handoff is announced. Where a task depends on the other track, the queue in section 6 says what to do first.

---

## 5. Tasks

### T0. Protect the work (do this first, about one hour)

**Commit locally now. Do not wait for GitHub.** Nothing in this repository has ever been committed, and a single disk failure on the lab PC would lose it.

0. **Only the Track A session does T0.** Track B starts at the same time with read-only work (see its kickoff) and creates its worktree as soon as T0's first commit is on `main`. **Do T0 before anything else and announce it in `PROGRESS.md`** (`T0 done at <hash>`), because Track B is waiting on it for its first commit. Save this document as `docs/BUILD_PLAN.md` and, if the owner has given you Track B's kickoff message, save it as `docs/TRACK_B_KICKOFF.md`; include both in the first commit, so both sessions read the same plan from the repository.
1. If the folder is not a git repository, `git init -b main`. Set the commit author to the owner's name and email only if the owner gives them; otherwise use a neutral local identity and say so.
2. Check `.gitignore` **before** the first commit: `.env`, `data/raw/`, `runs/**/checkpoints/`, model weights, caches, `node_modules/`, `web/dist/` and anything over 50 MB stay out. Run `git status` and **read the list**. Then run a secret scan over the staged files (for example `gitleaks protect --staged`, or a grep for `sk-`, `AIza`, `api_key` and the key names in `.env`) and stop if anything is found.
3. Commit in a few logical commits (engine, eval, parsing, models, prototype, reports, tests, scripts), not one giant one. Each message says what the commit contains.
4. **Connecting GitHub.** The owner will connect their own GitHub account. When they have (either `gh auth status` succeeds, or they give you a remote URL):
   - if no repository exists, `gh repo create <name> --private --source . --push`;
   - otherwise `git remote add origin <url>` and `git push -u origin main`;
   - confirm with `gh repo view --json visibility` that it is **private**, and paste the result into `PROGRESS.md`.

   Until then, at the end of each work session, also write a `git bundle` of the repository to a second disk or USB drive (`git bundle create /path/bima-YYYYMMDD.bundle --all`), so the history exists in two places.
5. Put large files somewhere that is not git history: trained weights and the BM25 index as **GitHub Release assets** (2 GB limit per file) once the remote exists, with `scripts/fetch_models.py` that downloads them and checks SHA-256 hashes. Record sizes and hashes in `docs/INVENTORY.md`. Until the remote exists, keep the hashes and copy the files with the bundle.
6. Write `docs/PERMISSIONS.md`: the owner reports their professor obtained permission to use and release the corpus. Record each source (CIO awards, e-Jagriti, each insurer's documents, CIS, IRDAI material), what the permission covers, and leave a line for the professor's written confirmation, which the owner will add. Do not block on this.
7. **From now on, commit continuously:** at least once per green step inside a slice, never with failing tests on `main`, and push at least once per work session once the remote exists. A branch per slice; merge to `main` only when the definition of done (4.4) holds. If a work session ends with uncommitted work, commit it to the slice branch with a `WIP:` prefix rather than leave it uncommitted.
8. Add a `pre-commit` configuration that runs ruff and the secret scan, so these can't be forgotten.

### T1. Explain everything you have done (Track B; estimate: one day)

I will read this and explain it to the project owner, who has no ML background. Write for me: precise, complete, and plain. Explain each technical term the first time you use it. Put it in `docs/EXPLAINED.md`, with a machine-readable companion `docs/INVENTORY.md`.

`docs/EXPLAINED.md` must cover, in this order:

1. **The system in one page:** what goes in, what comes out, and which parts are deterministic, which are trained models, and which are LLM calls. Include one diagram (Mermaid is fine).
2. **The engine, stage by stage.** Each of the 8 stages: what it does, the policy fields it reads, the formula, and one worked example with real numbers (use the prototype's room-upgrade scenario: ₹2,61,000 billed, ₹71,750 proportionate deduction, ₹1,48,275 payable). Show the trace that example produces.
3. **The gate.** How the interval [B − D_hi, B − D_lo] is built, why it is two-sided, what makes it wide (the 24.7% case), and every metamorphic relation (MR1 to MR13) in one line each.
4. **Every experiment** (A1, A2, A3, B1, B2, B4, Phase 4 contamination, Phase 6 detectors, Phase 7 life entailment, and B3 if run): the question, the data and its size, the methods compared, the metric, the result with its interval, and what it means in one plain sentence. Include the withdrawn results and why they were withdrawn. Mark each number as current or superseded.
5. **Every trained model:** base model, what it was trained on, how it was evaluated, size on disk, RAM needed at inference, and where its weights live.
6. **Every dataset:** source, URL, date retrieved, size, how it was cleaned, licence/permission status, and where it is used. Refer to the 67-dataset data register; do not duplicate it, but flag any dataset whose status changed.
7. **Every library:** name, pinned version, what it is used for, and whether the laptop demo needs it. Generate the version list from the lock file, not by hand.
8. **Every bug found (1 to 20):** what it was, how it was caught, and what it would have done to the results.
9. **What is not done, and why.**
10. **Glossary** of every term used above.

Also produce `reports/HEADLINE_NUMBERS.md`: every number the paper should quote, one per row, with n, interval, source file and reproduce command. I will rewrite the paper from that file, so it must be complete and current.

### T2. The laptop demo (Track A; estimate: four days)

**Target:** the owner unzips one file on their personal laptop (Windows or Mac, assume 8 GB RAM and no GPU), installs Python, runs one command, and the full demo works in a room with no internet. With internet and keys present, LLM explanations and voice also work.

**Backend**

1. Keep `prototype/app.py` as the single entry point (or move to a small framework only if you need it; record why). It serves the API and the built frontend from `web/dist/`.
2. Settings from `.env`: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `SARVAM_API_KEY`, `BIMA_MODE` (`offline` or `online`).
3. **Trained models offline on CPU:** the InLegalBERT + ContractNLI entailment model, the calibrated outcome model (B2), and BM25 precedent search. Load lazily, so start-up stays fast. If BGE-M3 does not fit in 8 GB alongside everything else, ship BM25 by default and BGE-M3 as an option; report B1's numbers for each so the cost of the choice is visible. Consider int8 or ONNX only if CPU latency is over 3 seconds per request; record before and after numbers if you do.
4. **Fallbacks:** with no key or no network, LLM explanations fall back to deterministic templates, and the voice button falls back to a text box with a visible "offline" note. The demo must never crash or hang on a missing key. Set a 10-second timeout on every external call.
5. **Voice:** browser records audio (MediaRecorder) → backend → Sarvam speech-to-text → the same text pipeline. Look up Sarvam's current speech-to-text API, model name and limits in their official docs and record them with the date. The key never reaches the browser. Optional: Sarvam text-to-speech for the reply, only if V3 is done and time remains.
6. Measure on a machine limited to 8 GB (or report the lab PC's peak RSS): cold start time, peak memory, and latency per endpoint. Put the numbers in `docs/LAPTOP_SETUP.md`.

**Frontend, ready for the owner's redesign**

7. `web/`: React + Vite + TypeScript. One screen per feature, plain styling. All data comes from the API; **the frontend never computes money, scores or dates**.
8. `web/API_CONTRACT.md`: every endpoint, method, request and response schema (generated from the Pydantic models where possible), error shapes, and one example each.
9. `web/fixtures/*.json`: real recorded responses for every endpoint and every demo scenario, generated by `scripts/make_fixtures.py`.
10. **Fixture mode:** `npm run dev:fixtures` runs the UI against the fixtures with no backend, so the owner can redesign without Python running.
11. **Contract test:** a test that calls each endpoint and checks the response still matches its fixture's schema. A redesign then cannot silently drift from the API.
12. `web/UI_BRIEF.md`, written for the owner's coding agent: each screen, the data it shows, the user's goal on that screen, and the **rules the redesign must keep**:
    - never compute or round money in the frontend; show the engine's figures as returned
    - every deduction, flag and answer keeps its clause citation, clickable to the clause text
    - the gate's interval and its width stay visible, including when the interval is wide
    - LLM-written text is visibly marked as such; model-suggested flags are visibly marked "unverified"
    - offline mode is visibly indicated
    - the disclaimer stays on the ULIP and letters screens

    Also list what the agent is free to change (layout, colours, type, components, copy tone) and the commands to run.

**Setup and checks**

13. `docs/LAPTOP_SETUP.md`: step by step for Windows and Mac, written for someone who has never used a terminal. Python version, the PATH tick box on Windows, unzipping, `pip install -r requirements-demo.txt`, `python scripts/fetch_models.py` (or weights included in the zip; choose and say which), running, opening the browser, adding keys to `.env`, and a troubleshooting section for the five most likely failures. A separate section for UI work: Node LTS install, `npm install`, `npm run dev:fixtures`, `npm run build`, how to commit and push on a branch.
14. `requirements-demo.txt`: only what the demo needs, pinned. Keep it CPU-only (for PyTorch, the CPU wheel).
15. `scripts/doctor.py`: checks Python version, installed packages, model files and hashes, free RAM, port 8000, which keys are present (never printing them), and whether the network is reachable. Plain-language output and a fix for each failure.
16. **Demo smoke test:** a Playwright script that starts the server in offline mode and clicks through every step of `DEMO_SCRIPT.md`, checking the key figures on screen. Run it in CI or before every tag.
17. `dist/bima-laptop.zip`: code, built frontend, `requirements-demo.txt`, setup doc, demo script and (if size allows) model weights. Report its size.
18. `DEMO_SCRIPT.md`: a 7 to 10 minute script with the exact clicks, inputs and the figures that should appear, plus one prepared answer for "what if the LLM is wrong?" (answer: the gate and the citations).

### V0. Pre-admission estimate (time box: 1 day)

**Outcome:** before admission, the user picks their policy, a procedure, a city tier and a room type, and sees what the policy is likely to pay and what they will pay, with each deduction cited.

- Reuse the engine and the synthetic bill generator to build an expected bill for the procedure (state the source of the procedure cost ranges, for example CGHS or PMJAY rates, and that it is an estimate).
- Show the deductions and, above all, **the room choice that avoids proportionate deduction**: this is the most useful single number for a policyholder.
- Tests: known-answer cases from the prototype scenarios; metamorphic: a cheaper room never increases the patient's share.

### V1. Policy issues report and scores for every policy (time box: 6 days)

**Outcome:** for any policy in the corpus, the user sees (a) its problem clauses highlighted, each with a plain explanation, and (b) two scores, each traceable to the clauses behind it. A table ranks every parsed policy.

**Step 1, coverage of the corpus.** Parse the 211 unparsed health wordings into PolicySpecs (time box: 2 of the 6 days). Report how many parse, how many become executable, and why the rest fail. Do not hand-patch individual policies to raise the count.

**Step 2, problem clauses.** Use the existing detectors D1 to D4 and the two existing findings (proportionate deduction without stating exempt charges; IRDAI standard exclusions restated without their code). Add new detectors only if they are deterministic and cheap, for example: discretionary wording ("at the sole discretion of the company"), undefined terms used inside exclusions, vague qualifiers ("reasonable and customary", "medically necessary") with no definition, and two clauses in the same document giving different values for the same limit (the clearest case of a clause with two possible readings).

- **Every detector must be precision-checked before it counts:** sample 50 hits, label them (you may label; record that you did and how), and report precision with a Wilson interval. A detector below 0.80 precision is shown as "possible issue" and excluded from the score.
- An LLM may **suggest** ambiguous clauses as a separate, visibly labelled "model-suggested, unverified" list. These never enter the score.
- An LLM may write the plain-language explanation of a flagged clause; the flag itself and its location come from the detector.

**Step 3, two scores, kept separate.**

- **Clarity score (0 to 100):** from the validated detectors, per policy. Define the formula and weights in `docs/SCORES.md` **before** computing any scores, and commit that file first, so the weights cannot be tuned to make a particular insurer look good or bad.
- **Coverage score (0 to 100):** run the engine on a **fixed basket of standard claims** (about 10 to 12 synthetic claims: planned surgery with a private room in a metro, an ICU stay, cataract, day care, a pre-existing condition inside and outside the waiting period, a high-value claim near the sum insured, and so on) at a stated sum insured and city tier. The score is the average share of the bill the policy pays. Also show the rupee out-of-pocket for each basket claim. Commit the basket before computing scores.
- Policies without an executable spec get a clarity score and "coverage: not available (schedule not parsed)".
- Do not merge the two into one number.

**Step 4, checks.** Metamorphic: adding a co-pay or a room-rent cap never raises the coverage score; removing a flagged clause never lowers the clarity score. Sensitivity: recompute rankings under a second basket and under ±25% weight changes; report Kendall's tau. Report the number of policies scored, by insurer.

**Wording on screen:** "These scores describe the wording and the money paid on a standard set of claims. They are not a recommendation to buy or not buy a policy."

### V2. Appeal and Ombudsman letters (time box: 5 days)

**Outcome:** from a denied or short-paid claim, the user gets the right letter for where they are in the process, with every fact and figure taken from the engine's output, and is told whether they can go to the Ombudsman yet.

1. **Get the process from primary sources** and store the text with URL and date: the Insurance Ombudsman Rules, 2017 as amended (eligibility, time limits, monetary limit, complaint form), the insurer grievance step, Bima Bharosa, and the IRDAI health insurance master circular provisions you rely on (for example on claim decision timelines). Cite rule numbers in the code that uses them.
2. **Eligibility checker (deterministic):** written complaint to the insurer made; insurer rejected it or did not reply within the period the Rules set; filed within the time limit after the insurer's reply; amount within the Ombudsman's limit; matter not before a court or consumer forum. Output: eligible or not, each reason with its rule.
3. **Fact sheet:** a JSON object built from the engine trace and user inputs (policy, clause citations, amounts claimed / paid / disputed, dates, the deductions disputed and why, and precedent awards from B1, which must be real award IDs from the corpus).
4. **Letters:** (a) grievance to the insurer, (b) Ombudsman complaint in the format the Rules require. An LLM writes the prose from the fact sheet. A template version works offline.
5. **Fact lock, applied to text:** after drafting, extract every amount, date, clause reference and award ID from the letter and check each against the fact sheet (normalise ₹1,48,275 and 148275 to the same value). Any mismatch: regenerate once, then fall back to the template. Log the pre-check violation rate; it is a result for the paper.
6. Output as DOCX and PDF. The screen shows the letter, the fact sheet beside it, and the eligibility result.
7. **Evaluation:** 50 synthetic denial scenarios. Report the fact-lock violation rate before the check (with interval), after the check (should be zero), eligibility checker known-answer tests, and B1's precedent precision on these cases. The owner reads 5 letters for tone (about 10 minutes); record their notes.
8. On screen: "This letter is a draft to help you. It is not legal advice."

### V3. Policy explainer Q&A with voice input (time box: 4 days)

**Outcome:** the user picks a policy (or one of the parsed ones), asks a question in English or Hindi by text or voice, and gets an answer that cites the clause it came from, or is told the policy does not say.

1. **Tools:** `get_field(spec, path)`, `get_clause(id)`, `search_clauses(query)` (BM25 over that policy's text), `run_scenario(...)` (the engine), `define(term)` (from the IRDAI standard definitions, stored from the source).
2. **Answer contract:** answer text, citations, and the numbers used, each tied to the tool call that produced it. Any number in the answer that did not come from a tool fails the check, as in V2. The model must say "the policy does not say" when tools return nothing.
3. **Evaluation set, built from the specs so the answers are known:** about 200 field questions ("What is the room rent limit?"), 50 scenario questions answered by the engine, 50 questions the policy cannot answer, and 50 Hindi questions (translate, then check a sample of 20 by hand and record who checked). Report answer accuracy, citation accuracy, and abstention precision and recall, with intervals. Keep the evaluation set's specs out of any prompt tuning.
4. **Voice:** wire Sarvam speech-to-text into the same pipeline (see T2). Test with 10 recorded clips and report whether the transcript led to the right answer. Do not report a word error rate unless you measure one properly; voice is a demo feature, not a paper contribution.

### V4. ULIP and endowment true-cost check (time box: 3 days, including W5)

**Outcome:** the user enters (or uploads) a policy's benefit illustration and sees the policy's real return, what it costs them compared with buying term cover and investing the difference, and where the money goes.

1. Get the IRDAI benefit illustration format from the primary source (the required return scenarios and the charges shown), with URL and date.
2. Parser for benefit illustrations, plus a manual entry form as fallback. Collect 10 to 20 real illustrations from insurer websites with source and date.
3. **Deterministic finance:** the policy's IRR from its cash flows in each illustrated scenario; the alternative of a term premium plus investing the difference at the same gross return less a stated index fund expense ratio; the difference in final value; the charges breakdown where the illustration gives it. Term premiums come from user input or a small dated table taken from insurer sites. No live quotes, no aggregator scraping.
4. Tests: IRR known-answer cases (including one you verify against a spreadsheet's IRR), and metamorphic relations (a higher premium for the same benefits lowers the IRR; higher charges lower the maturity value).
5. On screen: "This compares cash flows under stated assumptions. It is not financial advice." Show every assumption.
6. W5 (mis-selling red flags) is built inside this slice.

### The workaround slices (W1 to W5)

These are buildable versions of features the original brief wanted but that need a licence, a government registration, or data nobody publishes. The owner has a separate document explaining each; the short version is in the table. Build them as slices with the same definition of done.

| Original feature | Why the full version is blocked | What you build |
|---|---|---|
| Faster cashless pre-auth through NHCX | NHCX connects hospitals, insurers and TPAs, not patient apps | W2 |
| Comparison from Account Aggregator data | Only a regulated FIU can receive AA data | W3 (upload instead) |
| Health records through ABHA / ABDM | Needs ABDM registration, NHA approval, security audit; bills aren't a standard record | W3 (upload instead); ABDM sandbox only as a stretch |
| Rebroking (Clark style) | Needs an IRDAI broker or agent licence | W4 (advisor, no sale) |
| Portfolio dashboard | Not blocked, never built | W3 |
| Insurer scorecard with cashless speed and rejection reasons | Not published by anyone (Lok Sabha reply, 24 July 2026) | W1 (from published data) |
| Lapse and mis-selling prediction with ML | No labelled Indian data | W5 (rule-based red flags) |
| Bima Sugam integration | No public API yet | Nothing; keep the input layer pluggable |

#### W1. Insurer scorecard from published data (time box: 3 days, Track B)

**Outcome:** one page per insurer, every figure with its source and year, and the unpublished figures labelled "not published".

1. **Collect** from primary sources, with URL and retrieval date: insurer-level claims settled / repudiated (IRDAI annual report tables and insurers' own public disclosure forms: find which tables give insurer-level figures and record that); complaints per insurer (IRDAI grievance data, and the Council for Insurance Ombudsmen annual report); and anything else insurer-level that IRDAI publishes. Download the PDFs; extract tables deterministically; check each extracted table's totals against the printed totals.
2. **From our own corpus:** Ombudsman awards per insurer, the share decided in the policyholder's favour (Wilson interval), and the top grounds. Normalise insurer names (mergers and renamings) with a mapping file you commit and that I can review.
3. **From V1:** average clarity score of the insurer's parsed policies, and how many policies that average covers.
4. **Rules:** normalise per claim or per policy where the source allows, and say when it doesn't. Show volume next to every rate. Don't combine the metrics into one rank. Show this warning beside the award metrics: "Only disputed claims reach the Ombudsman. This shows how disputes end, not how often claims are denied." Cashless approval time and rejection reasons are shown as "not published by IRDAI or insurers", with the Lok Sabha reply as the source.
5. **Tests:** extracted totals reconcile with printed totals; the name mapping is one-to-one per year.

#### W2. Pre-authorisation pack (time box: 1.5 days, Track A, after V0)

**Outcome:** before admission, the user downloads a PDF to hand to the hospital's insurance desk: the cashless request fields filled in from their policy and the planned procedure, a document checklist for that procedure and policy, the expected approved amount with every deduction explained (from V0), and the problems flagged in advance (waiting period not served, sub-limit, pre-existing condition to declare, room choice that triggers proportionate deduction).

- Take the standard cashless request form's fields from the primary source (IRDAI's standard forms for health claims), with URL and date.
- Every field is either filled from the spec or user input, or left blank and marked "fill at hospital". Nothing is guessed.
- Tests: the expected amount equals V0's output for the same input; each flag has a known-answer test.

#### W3. "My policies" with gap and underinsurance checks (time box: 2 days, Track A)

**Outcome:** the user uploads several policy PDFs (health, term, ULIP, endowment) or an e-Insurance Account statement, and sees all of them on one page: what each covers, renewal dates, premiums, and the gaps.

1. Reuse the parsers; for a policy that won't parse, show "could not read this policy" with the reason, never a guess.
2. **Health underinsurance:** the sum insured against the V1 standard claim basket's costs for the user's city tier, accounting for a family floater being shared by members. Output in rupees: "a typical X would leave you paying ₹Y".
3. **Life underinsurance:** term cover against a multiple of annual income. The multiple is a **visible assumption the user can change**, with the default and its source stated.
4. **Overlap and gap flags:** two health policies with the same exclusions, no term cover with dependants declared, renewal within 30 days.
5. Tests: known-answer cases; metamorphic: raising the sum insured never increases the out-of-pocket amount.

#### W4. Switching and porting advisor, no sale (time box: 2 days, Track B, after V1)

**Outcome:** the user sees how their health policy compares with every parsed policy (V1's two scores, plus the out-of-pocket amount on each basket claim), what they would keep and lose by switching, and how to port.

1. **Portability rules from the primary source** (IRDAI's health master circular and any later circular), stored with URL and date: credit for waiting periods already served, when to apply before renewal, what happens to cumulative bonus and to any increase in sum insured.
2. **What you keep and what you lose**, computed per user: waiting periods already served, waiting periods that restart on extra sum insured, pre-existing condition cover earned.
3. A dated porting checklist and timeline.
4. **No sale, no "best" label, no ranking presented as a recommendation**, no commission, no live prices. Link only to insurers' own sites. On screen: "This compares wording and coverage. It does not recommend a policy to buy."
5. Tests: the waiting-period credit logic has known-answer tests at the boundaries.

#### W5. Mis-selling red flags (inside V4's time box)

**Outcome:** for a ULIP or endowment policy, a list of checkable warning signs, each with the rule behind it and its source.

1. Rules, each sourced: policy term running past a stated age, long lock-in for a buyer near retirement, premium as a share of income above a stated threshold (only if the user gives income), life cover below the regulatory minimum multiple for that product type (take the rule from the IRDAI regulation, not memory), V4's IRR far below the term-plus-index-fund alternative, and "guaranteed" wording that the benefit illustration doesn't support.
2. Thresholds that are judgement calls, not regulation, are labelled as such and can be changed on screen.
3. **Research add-on (Track B, 1 day):** in the life awards, find the ones about mis-selling (with a validated filter: precision checked on 50 samples), and report how often each red flag is mentioned in mis-selling awards compared with other life awards. Descriptive only.

### Research tasks

Run these around the slices. R2 and R3 can run in the background.

| Task | What | Notes |
|---|---|---|
| **R1** | Keep `reports/HEADLINE_NUMBERS.md` current after every slice | V1's precision and score sensitivity, V2's fact-lock violation rate and V3's accuracy are all paper results |
| **R2** | Fold the 8,249 new life awards into Phase 7 | **Deduplicate first** (2,622 of 5,930 rows were duplicates last time). Report the before and after numbers, including if the result gets weaker |
| **R3** | Exchangeability test with a larger open-weights model | Current p = 0.21 at 60 sequences. Pre-state the number of sequences and the model before running |
| **R4** | Re-check the 56 uncertain CIS extractions | Report how many changed |
| **R5** | Anthropic paraphrase study and guided completion at n = 200 | Budget cap $14. Run once the budget ledger is merged |
| **R6** | Silver PolicySpecs, **after the demo** | Design below |
| **R7** | B3 bill reading on **synthetic bills only** | Render synthetic bills as images with varied layouts, fonts, skew and scan noise; report transcription and reconciliation rates. Every mention says "synthetic". Low priority |
| **R8** | Retry Phase 6's predictive test by linking awards to wordings through **product names** | Awards often name the product. Match insurer + product name + year to a UIN; check precision on 50 links by hand. If precision is under 0.90, or fewer than about 5 insurers link with at least 20 awards each, report the link rate and keep Phase 6 descriptive |

**R6 design: silver PolicySpecs with under one hour of human time.** An LLM-made answer key is not gold, and if it comes from the same model family as the system it grades, its errors are correlated with the system's. Reduce that, and say plainly what remains:

1. Pick 25 policies across insurers, stratified by the number of fields they fill. Choose them **before** looking at A2's output on them.
2. Two independent annotators, **blind to A2's output and to each other**: annotator A is a Claude session in the owner's Cowork app (this uses the owner's plan, not the API budget; give it the PDFs, the PolicySpec schema and `docs/ANNOTATION_GUIDE.md`); annotator B is a different model family through the API (for example Gemini). Neither may use the prompt A2 uses.
3. **Quote anchoring:** every field value must come with a verbatim quote and a page number. A script checks that the quote exists on that page of the PDF text and that the value appears in the quote. Fields that fail are re-done or marked unknown.
4. Fields where A and B agree and both pass anchoring are accepted. Disagreements go to a small review page (`tools/review.html`: field, both values, both quotes, the page image) for the owner, plus a random 20 agreed fields as an audit. Target: about 40 to 60 fields, roughly one minute each.
5. Report inter-annotator agreement, the human audit's error rate on agreed fields (with interval), and A2's accuracy against the silver set, separately for each model family. Call it "silver, human-audited" everywhere, and note the remaining family overlap if A2 uses Claude.

---

## 6. Order of work

There are no dates. Each track works through its queue **in order, as fast as it can**, and both run at the same time. Each slice ends with a tagged, demo-able build on `main`, so whenever the demo happens, the latest tag is the demo. R6 (silver PolicySpecs) waits until after the demo, at the owner's request.

### Track A queue (product)

| # | Task | Depends on | If the dependency isn't ready |
|---|---|---|---|
| A1 | T0: git, permissions file, `docs/BUILD_PLAN.md`; announce `T0 done` | nothing | do it first |
| A2 | T2: laptop demo, offline models, fallbacks, React + Vite split, UI handoff kit, setup guide, doctor script, smoke test | T0 | |
| A3 | V0: pre-admission estimate | T2 | |
| A4 | W2: pre-authorisation pack | V0 | |
| A5 | V1 steps 2 to 4: issues report, detectors, two scores | Track B's V1 step 1 | build on the 76 existing specs now; re-run on the new specs when the handoff lands |
| A6 | V2: letters, eligibility checker, fact lock | budget ledger | build with the template path and cached responses; switch on live LLM when the ledger is merged |
| A7 | V3: explainer Q&A and Sarvam voice | budget ledger | same as A6 |
| A8 | W3: "My policies" with underinsurance checks | V1 basket | |
| A9 | V4 + W5: ULIP true cost and mis-selling red flags | nothing | |
| A10 | Router and navigation lines for Track B's W1 and W4 screens | `NEEDS-A:` requests | do these at the start of any work block where one is waiting |
| A11 | Final pass: full smoke test, `DEMO_SCRIPT.md`, `dist/bima-laptop.zip`, final tag | everything above | |

### Track B queue (research and data)

| # | Task | Depends on | If the dependency isn't ready |
|---|---|---|---|
| B1 | Read-only start: read the repository and reports, draft `docs/EXPLAINED.md`, `docs/INVENTORY.md`, `docs/PAPER_FACTS.md` and `reports/HEADLINE_NUMBERS.md` outside the repository | nothing | start immediately |
| B2 | Create the worktree; commit the drafts; build and merge `src/bima/llm/budget.py` | T0 done | continue B1 |
| B3 | Finish T1 (explanation, inventory, headline numbers, paper facts) | B2 | |
| B4 | V1 step 1: parse the 211 health wordings; announce the handoff with a commit hash | B2 | |
| B5 | Start R2 (life awards into Phase 7) and R3 (larger exchangeability model) as background jobs | B2 | |
| B6 | W1: insurer scorecard from published data (the clarity column fills in when V1 lands) | B2 | build the published-data and award columns first |
| B7 | R5 (paraphrase study, guided completion) and R4 (56 uncertain CIS) | budget ledger | |
| B8 | R8 (product-name linking) and the W5 research add-on | B4 | |
| B9 | W4: switching and porting advisor | V1 scores from Track A | build the portability rules and keep-or-lose logic first, then wire in the scores |
| B10 | R7: synthetic bill reading | nothing | |
| B11 | R6: silver PolicySpecs | the demo has happened | do B10 and keep R1 current meanwhile |
| B12 | Final `HEADLINE_NUMBERS.md`, `PAPER_FACTS.md`, final report | everything above | |

R1 (keeping `reports/HEADLINE_NUMBERS.md` current) is continuous: update it whenever either track produces a number.

### If a track runs out of work

Take the next unstarted item from the **other** track's queue only after agreeing it through a `NEEDS-` line, so no item is built twice.

### If something is at risk

Do not cut anything on your own. **Tell me which items are at risk as soon as you see it**, with your estimate, and I will decide with the owner. If you must propose an order, cut in this order: R7, the ABDM sandbox stretch, V3's Hindi evaluation, W4's timeline view, V2's DOCX output. Never cut tests, the fact lock, the gate, offline mode, or committing.

---

## 7. When to stop and ask

Stop and ask (with options and a recommendation) before you:

- change any decision in section 2
- spend from the reserve, or anything beyond a task's budget cap
- make the repository public, publish a release, or share data outside the repository
- delete data, results or anything not reproducible
- use a source whose permission status is unclear in `docs/PERMISSIONS.md`
- change the engine's settlement logic in a way that moves any existing headline number
- relabel or re-split a test set

Everything else, decide, record the reason in `PROGRESS.md`, and continue.

---

## 8. What to send back

At the end of each working session, and at each tag, update `REPORT_FOR_REVIEW.md` with:

1. **Done since last report:** each item with its commit, test result and evidence file.
2. **Numbers:** any new or changed headline number, with n, interval and file. Changed numbers show old → new and why.
3. **Not done / cut / overrun**, and why.
4. **Decisions you made on your own,** one line each with the reason.
5. **Questions for the owner,** each with options and your recommendation.
6. **Spend:** per task, and remaining.
7. **How to run what exists now,** in three lines.
8. **Feature status:** the `FEATURES.md` table from section 10, current.
9. **Git:** last commit on `main`, whether it is pushed, and the date of the last bundle if not.

The first report, after T0 and T1, should also include the complete `docs/EXPLAINED.md`, `docs/INVENTORY.md`, `reports/HEADLINE_NUMBERS.md`, `docs/PAPER_FACTS.md`, and the link to the private repository (or a note that the owner hasn't connected GitHub yet).

---

## 9. Information I need from you, for the paper and in general

I am rewriting the paper and explaining the project to its owner. I can't see the repository, so put everything below in **`docs/PAPER_FACTS.md`**, one section per item, each fact with its source file. Write "not recorded" where something wasn't recorded; do not reconstruct it from memory. Fill it during T1 and keep it current.

**Data**

1. Per source: number of documents, date range, insurers covered, and the date collected. For awards: count by year, by insurer, by line of business (health, life, other), and by outcome.
2. Every deduplication step and how many rows it removed (including the 2,622 of 5,930 in Phase 7).
3. Train / validation / test split sizes for every experiment, how splits were made (by date, by insurer, random), and whether any test split was ever used for tuning.
4. Annotation: what was labelled, how many items, by whom (model, script or person), the guideline used, and any agreement figure.
5. Synthetic bills: how the generator works, where its price distributions come from, number of templates and line-item types, and any check of realism.
6. Personal data: what personal information the corpus contains and how it is (or will be) redacted.

**Models and compute**

7. Every LLM used: provider, exact model ID, the date of the runs, temperature and other parameters, number of seeds, number of calls, and cost.
8. Every trained model: base checkpoint, hyperparameters (learning rate, epochs, batch size, max length, seeds), training time, GPU type and memory, and the model selection rule.
9. Total GPU hours and total API spend for the project so far.

**Methods**

10. The exact prompts for every LLM condition (A1 PAL, CoT, structured JSON, direct; B4 judges, CoVe, self-consistency; contamination probes), as files I can put in an appendix.
11. The engine: number of stages, rules and policy fields it reads; lines of code; the list of metamorphic relations with their pass counts.
12. The gate: distribution of interval width as a share of the bill (median, IQR, max), and per-head false-alarm and miss rates.
13. Every statistical procedure used, and where (Wilson, cluster bootstrap, McNemar, Benjamini-Hochberg, isotonic calibration, equal-mass ECE), with the number of bootstrap resamples and the clustering unit.

**Results and figures**

14. For each figure the paper could use, the plotted data as CSV in `results/figures/`: B2 reliability diagram before and after calibration; gate detection rate against size of mis-payment, both directions; interval width histogram; PAL vs CoT accuracy by claim complexity (number of line items or stages triggered); B4 ladder comparison.
15. Three to five **concrete failure examples** for the qualitative section: an LLM settlement that is wrong and why, a judge that approved a wrong answer, a bill transcription that doesn't reconcile. Anonymised, with file references.
16. Every result that was withdrawn or reversed, with the old number, the new one and the reason. The paper reports these as lessons.

**Product and context**

17. For each built feature: what it does, latency on the laptop, and any evaluation number.
18. Your list of limitations and threats to validity, in your own words.
19. Anything you noticed that you think I should know but that no task covers.

**Questions I have now (answer in `PAPER_FACTS.md`, section "Questions")**

- Which model family does A2's extractor use? This determines how independent R6's annotators are.
- B4: was the +38 to +42 point gate effect measured on the same 100 claims for every condition? If yes, give the paired differences.
- A3: the ContractNLI result (helps 4 of 4 encoders, adjusted p = 0.0062, n = 415). Which encoders, and what are the absolute scores with intervals?
- B1: what is the relevance proxy, exactly, and how was it validated?
- The 300 synthetic bills: how many were used in each experiment, and were any reused across tuning and testing?

---

## 10. Completion contract

Keep a file **`FEATURES.md`** at the repository root, with one row for every feature below. Each row has: status, the tag where it became demo-able, the test file, the evaluation report, and the demo script step. Statuses: **built**, **built (workaround version)**, **in progress**, **not started**, or **out of scope** (with the reason, and only after I have agreed).

| # | Feature from the original brief | Planned as |
|---|---|---|
| 1 | Vernacular voice input | T2 + V3 (Sarvam) |
| 2 | Read the policy | V1 step 1, W3 |
| 3 | Read the bill | R7 (synthetic only) |
| 4 | Predict deductions before admission | V0 |
| 5 | Faster cashless pre-authorisation | W2 (pack, not NHCX) |
| 6 | Fight denials: entailment, win chance, precedents | Existing A3, B2, B1, surfaced in V2 |
| 7 | Appeal letters up to the Ombudsman | V2 |
| 8 | Audit the bill, catch proportionate deduction | Existing engine and gate, in the demo |
| 9 | Underinsurance check | W3 |
| 10 | ULIP / endowment mis-selling and true cost | V4 + W5 |
| 11 | Insurance Q&A copilot | V3 |
| 12 | Portfolio dashboard | W3 |
| 13 | Rebroking | W4 (advisor, no sale) |
| 14 | Comparison from AA / ABHA data | W3 (upload); out of scope for AA and ABHA themselves |
| 15 | Insurer scorecard | W1 (published data) |
| 16 | Problem clauses in policy wordings | V1 |
| 17 | Score for every policy | V1 |
| 18 | Synthetic hospital bills | Done |
| 19 | Our own benchmarks | Existing, packaged with R1 |
| 20 | Deterministic engine and verification gate | Done |
| 21 | Bima Sugam integration | Out of scope (no public API); input layer kept pluggable |

**By the end of this work, every row must be built, built (workaround version), or out of scope with an agreed reason.** As soon as you can see a row won't make it, say so in the next report; don't wait until the end.
