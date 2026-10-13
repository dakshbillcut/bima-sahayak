# 00 — State check

Verifying the 17 September status report against what is on disk, before any
new work. 24 September 2026.

Every figure below was read from the artefact named, not from the report.

**Verdict: eight of nine claims confirmed. One is wrong, and it was wrong in my
own status report, not in the brief's restatement of it.** The discrepancy is
recorded in §2, fixed, and revert-verified as silent bug 12. Nothing else
blocks Phase 1.

---

## 1. Confirmed

| Claim | Found | Source |
|---|---|---|
| 9,832 awards parsed | **9,832** | `data/processed/awards.jsonl`, line count |
| A3 split 2,812 / 254 / 353 | **2,812 / 254 / 353** = 3,419 | the three `a3_entailment/*.jsonl` |
| B2 n = 2,209, five document-grouped folds | **n_test 2,209, n_folds 5**, all four arms | `runs/b2/results.json` |
| B4 26 claims, 2 generators, 5 rungs | **26 distinct claim ids, 2 generators, 5 rungs, 12 arms, 312 checks** | `runs/b4/results.json` |
| 382 tests passing | **382** collected, 382 passed, ruff clean | `pytest tests/` |
| `verify_silent_bugs.py` exits zero | **exit 0**, 11 of 11 verified | the harness itself |
| Budget $4.76 of $10 | **$4.7621 used** of $10 | OpenRouter `/auth/key` |

A3 split integrity re-checked directly, because everything downstream depends
on it: **zero shared source documents and zero shared example ids** between any
pair of train / dev / test. The splits are by document — 15 / 2 / 3 documents
respectively — which is what makes the clustering in Phase 2 necessary.

Test count is now **384**: the two tests added for the bug below.

---

## 2. The one discrepancy — A1's call count and cost

**Claimed:** "A1: 144 calls (12 claims × 4 methods × 2 providers × 3 repeats)."

**Found:** 12 claims × 4 methods × **3** providers × 3 repeats = **432 calls**,
costing **$0.6969**.

Two separate errors, and only the second is mine:

1. The restatement's arithmetic does not close: 12 × 4 × 2 × 3 = 288, not 144.
2. The run used **three** providers, not two. `runs/a1/results.json` holds 13
   arms — one deterministic control plus four methods against each of
   anthropic, openai and google — each LLM arm carrying 36 results over 12
   distinct claims at 3 repeats.

### Where 144 came from

It is exactly Google's share.

| Provider | Calls | Cost | Wall clock |
|---|---|---|---|
| anthropic | 144 | $0.6202 | 12.6 min |
| openai | 144 | $0.0186 | 107.2 min |
| google | 144 | **$0.0581** | 6.9 min |
| **total** | **432** | **$0.6969** | **126.8 min** |

`run_a1.py` opened one `LlmClient` per provider and wrote `usage = client.usage`
at the end of each provider's loop, so the variable held the **last** client's
counter rather than the sum. Google is third in the map and also the cheapest
of the three, so the summary line reported one third of the calls and one
twelfth of the cost.

This is the silent-failure pattern again: 144 is a *plausible* call count for
this experiment, and $0.0581 is a plausible cost. Neither is absurd on its
face. The only way to catch it was to ask what the number would have to be true
of — and 12 claims × 4 methods × 3 repeats is 144 **per provider**, which the
loop structure makes obvious the moment you look at it.

### What it does and does not invalidate

- **No experimental result changes.** Every per-arm figure — exact rate, MAE,
  catastrophic rate, per-claim cost — was computed from the 432 stored results,
  not from the usage counter. The counter was only printed.
- **The reported total spend was understated** for A1, and the status report
  repeated it. Corrected in §4.

### Fixed and verified

`Usage.merge()` added to `src/bima/models/llm.py`; `run_a1.py` accumulates into
a run-level `Usage` instead of overwriting. Two regression tests
(`test_usage_from_several_clients_adds_up_instead_of_replacing`,
`test_merging_leaves_the_source_usage_untouched`), and the defect is now
**bug 12 in `scripts/verify_silent_bugs.py`** — reintroduced, confirmed to fail
the tests, restored. The harness reports **12 verified, 0 not**, suite green
before and after.

---

## 3. Sample units, stated correctly

The brief's §1.3 is already answered by the audit above, and the answer is not
what the previous report implied. Recorded here so Phase 2 inherits it:

| Experiment | Independent units | Observations | Why they differ |
|---|---|---|---|
| **A1** | **12 claims** | 432 calls (36 per arm) | 3 repeats × 3 providers of the same 12 claims |
| **B4** | **26 claims** | 312 checks (26 per arm) | 12 arms over one shared draft per claim per generator |
| **B2** | **2,209 awards** in 20 documents | 2,209 out-of-fold predictions | grouped 5-fold; documents are the cluster |
| **A3** | **353 test examples** in **99 awards**, 3 documents | 353 | ~3.57 examples per award |
| **B1** | **200 queries** | 200 | queries drawn from 1/5 of source documents |
| **A2** | **77 CIS documents** | 77 | one call per document |

A1 at n = 12 and B4 at n = 26 are the two that Phase 5 has to scale. Everything
A1 reports as a percentage is a percentage of twelve claims.

---

## 4. Spend ledger, reconciled

| Experiment | Cost | Calls | Source |
|---|---|---|---|
| A3 prompted (4 arms × 353) | $1.2881 | 1,412 | `runs/a3_llm/results.json` |
| B4 verification | $0.8231 | — | run-reported total |
| — of which attributable to rungs | $0.6824 | 286 | `runs/b4/results.json` checks |
| — the remainder | $0.1407 | 52 | draft generation, shared across rungs |
| A1 deduction | $0.6969 | 432 | `runs/a1/results.json` |
| A2 extraction | $0.0463 | 77 | `runs/a2/cis_llm_extraction.jsonl` |
| **Attributable total** | **$2.85** | | |
| **OpenRouter ledger** | **$4.7621** | | `/auth/key` |
| **Unattributed** | **$1.91** | | see below |

The $1.91 gap is real spend that no results file claims: smoke tests (a
3-claim B4 run, a 2-claim run killed after ten minutes), the first A1
cross-provider run that was stopped and discarded when its metrics code was
found to be buggy, model-catalogue probes, and the `a1_raw.py` empty-output
investigation. None of it produced a reported number. It is recorded rather
than quietly netted off, because a budget table that only counts successful
runs understates what an experiment costs to get right.

**Remaining: $5.24 of $10.** Phase 5's scaling has to fit inside that, and §5
of the brief asks for an estimate before each run.

Note also that B4's per-check costs do not include draft generation, because
one draft is shared by every rung for that generator and charging it to a rung
would multiply it by six. The run total is the honest figure; the per-rung
figures are marginal costs.

---

## 5. Git and provenance

The repository has **no commits** — 158 changed paths, all staged or untracked.
The brief requires every result file to record "the script, commit, seed and
date that produced it", and a commit hash does not exist to record.

`src/bima/runprov.py` now supplies that stamp and states the situation rather
than leaving the field blank: `commit: "uncommitted"` plus a
`source_digest` over `src/**/*.py` and `scripts/*.py`. That digest cannot be
checked out, which is weaker than a hash, but it does distinguish two runs made
from different code — which is the failure a missing provenance field actually
causes. Every artefact written from Phase 2 onward carries it, along with seed,
UTC timestamp, argv, package versions, and a sha256 of each input file
consumed.

Committing is a decision for the project owner and has not been taken
unilaterally.

---

## 6. Ready for Phase 1

No blocker. Carried forward as corrections:

- **A1 is 432 calls at $0.6969**, not 144 at $0.0581.
- **A1's n is 12 claims**, and every A1 percentage should be read against that.
- **Silent bug count is 12**, all revert-verified.
- **$5.24 remains** of the $10 budget.
