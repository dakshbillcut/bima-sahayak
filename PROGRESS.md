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

### Next

- T2: laptop demo — offline models, fallbacks, React+Vite split in `web/`, UI
  handoff kit, `docs/LAPTOP_SETUP.md`, `scripts/doctor.py`, Playwright smoke test.

### RUNNING jobs

(none)

---

## Track B

### Status

| | |
|---|---|
| Current task | B2: budget ledger (`src/bima/llm/budget.py`), then B3 (finish T1) |
| Worktree | `../bima-trackB` (`C:\Users\dc163\Desktop\bima-trackB`) |
| Branches | `trackB/t1-docs` (drafts), `trackB/budget` (next) |
| Last green commit on `main` from Track B | `71b9629` (budget ledger) |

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

### Done

- **B1 (read-only drafting), 13–14 Oct.** Read the plan, reports 00–08,
  `results/`, the source tree and the handoff zip. Drafted `docs/EXPLAINED.md`
  (sections 1–4, 8–10), `docs/INVENTORY.md` (+ `docs/INVENTORY_FILES.md`, the
  per-file hashes) and `reports/HEADLINE_NUMBERS.md` outside the repository.
  Committed on `trackB/t1-docs` at `f265dee`; merged to `main` at `32a2680`.
- **`verify_silent_bugs.py` restores byte-for-byte** (`32a2680`). It used
  `write_text`, which on Windows turned LF into CRLF; with T0's
  `.gitattributes` every harness run left ~15 files showing as modified in
  whichever worktree ran it. Still 20/20 verified.
- **B2 budget ledger** merged at `71b9629`: 553 passed, 8 skipped
  (data-dependent tests skip in a worktree without `data/processed`),
  ruff clean, 20/20 bug reverts caught.

### Findings (each is in the relevant document)

1. **No final trained model is on disk.** `runs/` holds only the *ContractNLI
   stage* checkpoints (18 files, 10.5 GiB). The ombudsman-stage A3 models
   behind every reported A3 score were evaluated and never saved
   (`train_entailment.py` passes no `save_to` for that stage). There is also no
   B2 model file and no BM25 index. **This affects T2 step 2** (see the
   `NEEDS-A:` line in `TASKS.md`).
2. **`results/paper_tables.json` has empty `phase2_underpowered` and
   `phase2_current` sections.** `scripts/merge_paper_tables.py` moves the
   Phase 2 tables into those keys; a second run finds nothing to move and
   writes `{}`. So the B2/A3/B1 Phase 2 tables have no machine-readable file.
   The numbers survive in `reports/02` and can be regenerated from stored
   predictions with no API spend. Track B fixes this as **bug 21**, with a
   revert-verified test.
3. **`reports/02` §7 mislabels one comparison:** "+0.145 [+0.087, +0.203],
   weakest encoder vs best prompted arm" is legal-bert vs 3-shot *Google*, the
   *worst* prompted arm. The weakest-vs-best gap is 0.091 on point estimates;
   its interval was not recorded.
4. **The demo depends only on pydantic** today; the prototype loads no weights.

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

1. B3: finish `EXPLAINED.md` §5–7 and `PAPER_FACTS.md`; fix bug 21.
2. B4: V1 step 1.
3. Produce the missing offline models if Track A answers `ok` (TASKS.md).

### RUNNING jobs

(none)
