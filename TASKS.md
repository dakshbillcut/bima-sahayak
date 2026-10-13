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

_Track B writes here._
