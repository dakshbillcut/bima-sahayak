# Report for review

Each track writes only under its own heading. Items follow BUILD_PLAN §8.

---

## Track A

_Track A writes here._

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
