# PROGRESS

Running log for both tracks. Each track writes **only under its own heading**.
Keep this current enough that a fresh session can resume from it alone.

---

## Track A

### Status

| | |
|---|---|
| Current task | T0 complete; starting T2 (laptop demo) |
| Last green commit on `main` | see "T0 done" below |
| Branch | `main` (slice branches from here on) |
| Remote | **not yet connected** — waiting on the owner to create the private repo |
| Backup | git bundle written at each session end until the remote exists |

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

### Open questions for the owner

1. **GitHub.** Create an empty private repo (no README, no .gitignore, no
   licence) at <https://github.com/new> and paste me the URL. I will add the
   remote and push 11 commits. Git Credential Manager is installed, so the first
   push opens a browser sign-in once.
2. **Permissions.** The blank block in `docs/PERMISSIONS.md` §1 needs the
   professor's written confirmation, and specifically whether it covers
   *release* or only *use*. The paper's data-availability statement depends on it.

### Next

- T2: laptop demo — offline models, fallbacks, React+Vite split in `web/`, UI
  handoff kit, `docs/LAPTOP_SETUP.md`, `scripts/doctor.py`, Playwright smoke test.

### RUNNING jobs

(none)

---

## Track B

_Track B writes here. **T0 is done at `2cd3976`** — create your worktree and start committing._
