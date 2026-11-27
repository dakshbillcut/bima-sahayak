# Track B handover (written by the lead, 27 Nov 2026)

The owner asked Track B to write this file and stop (`AGENT_B_MSG_HANDOVER.md`, placed in `Desktop\bima-trackB` on 27 Nov, 04:13). Track B did not act on it. Its last commit is `387f786` (26 Nov, 11:13 IST) and its worktree was clean apart from that message. The lead wrote this handover from the repository: Track B's PROGRESS, TASKS, HEADLINE_NUMBERS, LIMITATIONS and REPORT_FOR_REVIEW entries, its git log and the spend ledger. Where Track B's own records are stale, this file says so.

## State of Track B's queue at `387f786`

| Item | State | Where it is now |
|---|---|---|
| B1, B3, B7 | Done | — |
| B2 (A3 v3 re-split and retrain) | Done; report file missing | `lead/research`: B2 report and the L10 Sonnet/Opus arms |
| B4 (census-first coverage) | Partial | `lead/data`. The crawler was blocked by LIC (HTTP 503), HDFC Life and ICICI Lombard (firewall); 52 scorecard cards read "not collected"; the Care/Star question is open |
| B5 (R6, premiums, NSS) | Mostly done; no CGHS/PMJAY city-tier prices | `lead/data` (B5); `lead/handchecks` (C1 re-import) |
| B6 (term-risk model) | The step-4 gold was single-reader; zero-shot and rule-detector baselines not run | `lead/b6` |
| B8 | Items 1–3 dropped (C5, C6, C8); items 4–6 done | — |
| B9 (award corpus) | Package `8e0a5d0` and upload script `8011bbb`/`433b61e` built; not published | `lead/research` (L4, L5) |
| B10 (paper materials) | Stale since about 13 Nov | Lead, after the merges |
| Hand checks C1, C3, C4 | Imported in `387f786` from the hub, which is the wrong set | Superseded by the record page (L3); being redone in `lead/handchecks` and `lead/b6` |

## Open requests

- **NEEDS-B from Track A**, not done at `387f786`:
  - eligibility facts for A1 (entry ages, sum-insured options, maternity);
  - the Care Heart co-pay misread as 10% on every claim;
  - the Oxygen-mask flag in the bill generator.

  Now in `lead/library` and `lead/claims`.
- **NEEDS-A from Track B:**
  - the B7 reader recommendation and the `classify_head` word-join fix (in `lead/claims`);
  - re-run A2 and A4 after Excl02 (in `lead/engine`);
  - LifeSpec for A7 (in `lead/a7`);
  - premium rows for A1 (in `lead/a1-advisor`).
- **Remote branches** Track B was asked to delete (`AGENT_B_MSG_SYNC.md`): `trackB/nov-b1`, `nov-b2`, `b3-docs`, `demo-models`, `r2-r3`, `t1-finish`, `v1-step1`. The lead deletes those already merged into `main`.

## Jobs, caches and paths

- **Running or queued jobs:** none at handover.
- **Data:** in the data checkout, `Desktop\Minor Project_DakshAmey\data\raw` and `data\processed`. Every working checkout links to them by junction.
- **IRDAI files:** supplied by the owner in `data\manual\irdai\` (`regulations/`, `lists/`, `life_products/`, `SOURCES.txt`).
- **Backups:**
  - the hand-check hub stores: `bima-trackB\runs\handchecks_backup_2026-11-26\`, copied to the lead's checkout before the worktree is removed;
  - the hub-based CSVs and results: in git history at `387f786`.
- **Spend ledger:** `Desktop\Minor Project_DakshAmey\results\spend.jsonl`. Every checkout points to it with `BIMA_SPEND_LEDGER`.

## Caps at handover (ledger, 27 Nov 22:55 IST)

| Cap | Spent | Left |
|---|---|---|
| B3_ladder | $67.82 | $2.78 |
| B6_termrisk | $3.20 | $1.20 |
| B7_readers | $2.90 | $3.10 |
| B8_counterfactual | $0.81 | $3.19 |
| B4B5_docs | $0.00 | $10.00 |
| B5_r6_annotator | $0.38 | $4.62 |
| reserve_nov | $26.99 | $3.01 |

`reserve_nov`'s spend is the B3 Sonnet 4.6 and Fable 5.2 batches, approved by the owner on 11 Nov ("option 2, 99 dollars").

All-time ledger total: $275.08 (this includes the lead's new caps).
