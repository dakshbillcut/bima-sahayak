# TASKS

Slice plans and cross-track requests. Each track writes **only under its own
heading**. Requests to the other track start with `NEEDS-A:` or `NEEDS-B:` and
are checked at the start of every work block.

---

## Track A

### T0 — protect the work — **DONE**

See `PROGRESS.md` for what was done, the decisions taken and the two open
questions. 11 commits on `main`, tree clean, 537 tests passing, 20/20 bug
reverts caught, ruff clean.

### T2 — the laptop demo — **IN PROGRESS**

**User-visible outcome.** The owner unzips one file on their own laptop
(Windows or Mac, 8 GB RAM, no GPU), installs Python, runs one command, and the
whole demo works in a room with no internet. With keys and network present, LLM
explanations and voice also work.

**Acceptance criteria** (checkable, not assumed):

1. On a machine with no `.env` and no network, the server starts and every
   demo-script step completes with no crash, no hang and no traceback on screen.
2. Every external call has a 10-second timeout; pulling the network cable
   mid-demo degrades to templates rather than hanging.
3. Cold start under 20 s; peak RSS under 2.5 GB with the entailment and outcome
   models loaded; p50 latency per endpoint recorded in `docs/LAPTOP_SETUP.md`.
4. `npm run dev:fixtures` renders every screen with the backend stopped.
5. The contract test fails if any endpoint's response stops matching its fixture
   schema.
6. `scripts/doctor.py` reports a cause and a fix for each of: wrong Python,
   missing package, missing model file, bad hash, port 8000 busy, no key.
7. The Playwright smoke test clicks every `DEMO_SCRIPT.md` step in offline mode
   and asserts the key figures (₹2,61,000 → ₹1,48,275, the ₹71,750
   proportionate deduction, the gate interval).

**Files I expect to touch.** `prototype/app.py` (becomes the API router),
`src/bima/api/**` (new), `web/**` (new), `requirements-demo.txt`,
`scripts/doctor.py`, `scripts/make_fixtures.py`, `scripts/fetch_models.py`,
`docs/LAPTOP_SETUP.md`, `web/API_CONTRACT.md`, `web/UI_BRIEF.md`,
`DEMO_SCRIPT.md`, `tests/test_api_contract.py`, `tests/test_offline_mode.py`.

**What I will measure, and on what.** Cold start, peak RSS and per-endpoint p50
and p95 latency, on the lab PC with the process capped where possible, over the
four prototype scenarios. Reported with the machine's specs, since I cannot
measure the owner's laptop.

**Time box.** 4 days. Stop at 6.

**Order inside the slice** (walking skeleton first):

1. Skeleton: `/api/health`, `/api/scenarios`, `/api/adjudicate` behind a real
   router, `BIMA_MODE` honoured, one React screen calling one endpoint. Commit.
2. Offline model loading (entailment, B2 outcome, BM25), lazy, measured.
3. Fallback layer + timeouts + the offline banner.
4. Fixtures, contract test, `dev:fixtures`.
5. Voice through Sarvam, with the text-box fallback.
6. `doctor.py`, setup doc, smoke test, zip, tag.

### Blocked / waiting

- **GitHub remote.** Waiting on the owner for the repo URL. Not blocking any
  build work; a `git bundle` is written at each session end meanwhile.

### NEEDS-B

- `NEEDS-B:` **`src/bima/llm/budget.py`** — the ledger with the §4.6 caps. Until
  it is merged I use only cached or template responses and make no live LLM
  calls, per BUILD_PLAN §4.7.8. No deadline; tell me the commit hash in
  `PROGRESS.md` and I will wire V2/V3 onto it.
- `NEEDS-B:` **V1 step 1** (the 211 wordings parsed to PolicySpecs). I will
  build V1 steps 2–4 against the existing 76 executable specs and re-run on
  yours when the handoff lands.

---

## Track B

### NEEDS-A

- `NEEDS-A:` **Information for T2 step 2, and a proposal.** The offline
  models T2 plans to load do not exist as files. `runs/` holds only
  ContractNLI-stage checkpoints; the final A3 entailment models (health and
  life) were never saved, and there is no B2 model or BM25 index on disk
  (`docs/INVENTORY.md` §0). Options, recommendation first:
  1. **Track B produces them** (recommended: it is data and training work, and
     B already owns the inventory). Retrain InLegalBERT + ContractNLI on the
     A3 health split from the saved `runs/a3/checkpoints/law-ai__InLegalBERT-cnli-s0`
     (~7 min on the GPU), fit B2 LightGBM (metadata) and build the BM25 index;
     save each with its hash in `docs/INVENTORY.md`; check the retrained
     entailment model reproduces the reported A3 test score within seed
     variation. Estimate: half a day, scheduled right after the budget ledger.
     Reply `ok` under Track A, or say if you would rather do it.
  2. Track A trains them inside T2.

  Until then, build T2's model loading against an interface and a stub.

### B2: budget ledger

**Outcome.** Every paid API call, from either track, is checked against its
task's cap before it is sent and recorded after, in one ledger.

**Acceptance criteria.**
1. Caps in code equal BUILD_PLAN §4.6 (R5 $14, V2V3 $5, demo $3, reserve $3;
   total $25), pinned by a test.
2. A call whose estimate would cross a cap is refused before sending and
   writes nothing.
3. Open reservations count against the cap; a call that dies without settling
   is charged at its estimate; a cancelled call costs nothing.
4. The reserve refuses any call without an approval note.
5. 40 concurrent callers racing for $3 at $0.25 each get exactly 12 grants.
6. A corrupt ledger line raises rather than being skipped.
7. Both worktrees resolve to the same ledger file (the main checkout's
   `results/spend.jsonl`).

**Files.** `src/bima/llm/__init__.py`, `src/bima/llm/budget.py`,
`tests/test_budget.py`, `.gitignore` (lock file).

**Time box.** 2 hours.
