# Spend reconciliation

Built by `python scripts/spend_reconciliation.py --extra-ledger C:/Users/dc163/Desktop/bima-sahayak/results/spend.jsonl` from `spend.jsonl` (29,964 settled calls or batches; last event 2026-11-27T20:28:07Z). Dates are UTC, as both consoles show them. Re-run it for current figures: runs in progress add to the ledger.

## One total

| Part | Amount | Where it is recorded |
|---|---|---|
| Before the shared ledger (to 25 Sep, OpenRouter) | $18.00 | old OpenRouter ledger reading $17.79 + $0.21; `docs/PAPER_FACTS.md` §9 |
| Shared ledger, settled, billed calls | $267.27 | `spend.jsonl` |
| Shared ledger, settled, estimate for spend outside it (Track A's 22 Oct model ladder) | $30.00 | one settle event marked `estimated_outside_ledger`; computed from tokens, not billed |
| Shared ledger, open reservations at the snapshot | $0.00 | calls in flight |
| Kept in another ledger, `C:/Users/dc163/Desktop/bima-sahayak/results/spend.jsonl` (A1_advisor; bulbul:v4-flash, saaras:v4; 2026-11-25): $0.02 (0.0197), **already moved** into the shared ledger | $0.00 here | all 36 settles found in the shared ledger by id; counted once, in the rows above |
| **All spend recorded, all time** | **$315.27** | |

Not in any run's counter: the Claude judge's 100 calls on Google's drafts in B4 scaled (September; `docs/PAPER_FACTS.md` §7); whether the September ledger reading includes them is not recorded. The ledger records each response's usage at the ledger's price records, so a console can differ by rounding and batch discounts. **Only one provider-side figure has been read** (OpenRouter, 14 Oct, below); none from the Anthropic console (`docs/LIMITATIONS.md` item 20).

## The totals quoted earlier

Each earlier total is the running ledger total at the moment it was written. Located by replaying the settle events in time order:

| Quoted | Where | Ledger reached it at (UTC) | Last task before it |
|---|---|---|---|
| $226.66 | reports/SPEND_RECONCILIATION.md of 16 Nov ('Ledger total committed') | 2026-11-15T21:26:16 (running total 226.6554) | `oct22_trackA_untracked` |
| $243.92 | docs/PAPER_FACTS.md §20, Spend row, 16 Nov ('all-time ... recorded') | 2026-11-15T22:46:48 (running total 243.9151) | `B8_counterfactual` |

**$226.66 to $243.92** (+$17.26): spent between the two moments, all on 15 Nov UTC:

| Task | Spend | Calls |
|---|---|---|
| `A4A5_claims` | $15.18 (15.1758) | 474 |
| `B3_ladder` | $1.28 (1.2808) | 1 |
| `B8_counterfactual` | $0.80 (0.8030) | 359 |

**$243.92 to the ledger now** ($297.27 settled): +$53.35 after 2026-11-15T22:46:48, by task:

| Task | Spend | Calls |
|---|---|---|
| `B2_frontier_arms` | $27.27 (27.2738) | 4 |
| `A1_advisor` | $17.13 (17.1343) | 5137 |
| `A1_voice_adapt` | $4.77 (4.7745) | 33 |
| `B7_readers` | $2.92 (2.9178) | 1290 |
| `A4A5_claims` | $0.98 (0.9835) | 73 |
| `B6_termrisk` | $0.26 (0.2639) | 1 |
| `B8_counterfactual` | $0.00 (0.0026) | 35 |

## The one provider-side reading

OpenRouter's own counter read **$30.06** used just before the R5 PAL v4 re-run (first call 2026-10-14T08:40:26 UTC; `docs/PAPER_FACTS.md` §9). Recorded for OpenRouter up to then: $18.00 before the shared ledger + $12.15 in it = **$30.15**, or $30.48 with the $0.33 of reservations from the run that died at 01:43 IST on 14 Oct, closed at their estimate on 16 Nov. The counter is $0.09 to $0.42 below what was recorded: the records do not under-count OpenRouter at that point. No Anthropic console figure has been read.

## The A4A5 line

The 16 Nov reconciliation showed `A4A5_claims` at $0.00 because it was written at 21:26 UTC on 15 Nov, before Track A's first A5 letter call at 22:03 UTC. The line now:

| Day (UTC) | Calls | Spend | First-last call |
|---|---|---|---|
| 2026-11-15 | 474 | $15.18 (15.1758) | 22:03-22:32 |
| 2026-11-27 | 73 | $0.98 (0.9835) | 17:26-17:30 |

Total $16.16 of $25.00. The 15 Nov calls are the A5 pilot and 450-letter evaluation; the 27 Nov calls are the C7 re-check and the live-letter selection (L8(a)). `reports/A5_appeal.md` gives the 15 Nov run as $14.92 and `PROGRESS.md` as $15.18; the ledger has $15.18 for those calls, so $15.18 is the figure to use.

## Caps

Sum of caps $389.81 (`TOTAL_CAP`, enforced on its own): October tasks closed at what they spent $129.81, the November $200, and the lead prompt's $60.00 added since the 16 Nov reconciliation.

| Task | Cap | Group | Settled | Calls | Left |
|---|---|---|---|---|---|
| `R5` | $13.95 | October, closed 11 Nov | $13.95 | 4,605 | $0.00 |
| `V2V3` | $0.00 | October, closed 11 Nov | $0.00 | 0 | $0.00 |
| `demo` | $0.00 | October, closed 11 Nov | $0.00 | 0 | $0.00 |
| `reserve` | $1.53 | October, closed 11 Nov | $1.53 | 1,569 | $0.00 |
| `claude_direct` | $84.34 | October, closed 11 Nov | $84.34 | 83 | $0.00 |
| `claude_direct_A` | $0.00 | October, closed 11 Nov | $0.00 | 0 | $0.00 |
| `oct22_trackA_untracked` | $30.00 | October, closed 11 Nov | $30.00 | 1 | $0.00 |
| `B3_ladder` | $70.60 | November plan, 11 Nov ($200) | $67.82 | 4,784 | $2.78 |
| `B6_termrisk` | $4.40 | November plan, 11 Nov ($200) | $3.20 | 11,490 | $1.20 |
| `B7_readers` | $6.00 | November plan, 11 Nov ($200) | $2.92 | 1,290 | $3.08 |
| `B8_counterfactual` | $4.00 | November plan, 11 Nov ($200) | $0.81 | 394 | $3.19 |
| `B4B5_docs` | $10.00 | November plan, 11 Nov ($200) | $0.00 | 0 | $10.00 |
| `B5_r6_annotator` | $5.00 | November plan, 11 Nov ($200) | $0.38 | 25 | $4.62 |
| `A1_advisor` | $40.00 | November plan, 11 Nov ($200) | $17.13 | 5,137 | $22.87 |
| `A4A5_claims` | $25.00 | November plan, 11 Nov ($200) | $16.16 | 547 | $8.84 |
| `demo_nov` | $5.00 | November plan, 11 Nov ($200) | $0.00 | 0 | $5.00 |
| `reserve_nov` | $30.00 | November plan, 11 Nov ($200) | $26.99 | 2 | $3.01 |
| `B2_frontier_arms` | $40.00 | lead prompt, 27 Nov (L10, L11) | $27.27 | 4 | $12.73 |
| `A1_voice_adapt` | $20.00 | lead prompt, 27 Nov (L10, L11) | $4.77 | 33 | $15.23 |

## By provider and day

| Provider | Day (UTC) | Ledger spend |
|---|---|---|
| Anthropic (direct) | 2026-10-22 | $78.50 |
| Anthropic (direct) | 2026-11-11 | $100.81 |
| Anthropic (direct) | 2026-11-15 | $17.58 |
| Anthropic (direct) | 2026-11-16 | $2.14 |
| Anthropic (direct) | 2026-11-27 | $45.64 |
| Anthropic (estimated, outside ledger) | 2026-10-22 | $30.00 |
| OpenRouter | 2026-10-13 | $8.24 |
| OpenRouter | 2026-10-14 | $6.57 |
| OpenRouter | 2026-10-22 | $0.66 |
| OpenRouter | 2026-11-11 | $1.87 |
| OpenRouter | 2026-11-15 | $0.09 |
| OpenRouter | 2026-11-16 | $0.35 |
| OpenRouter | 2026-11-27 | $0.02 |
| Sarvam (direct) | 2026-11-25 | $0.02 |
| Sarvam (direct) | 2026-11-27 | $4.77 |

**Totals by provider:** Anthropic (direct) $244.67; Anthropic (estimated, outside ledger) $30.00; OpenRouter $17.80; Sarvam (direct) $4.79.

## By ledger task and provider

| Task | Provider | Spend | Cap | Left | Status |
|---|---|---|---|---|---|
| `A1_advisor` | Anthropic (direct) | $17.11 | $40.00 | $22.87 | open |
| `A4A5_claims` | Anthropic (direct) | $16.16 | $25.00 | $8.84 | open |
| `B2_frontier_arms` | Anthropic (direct) | $27.27 | $40.00 | $12.73 | open |
| `B3_ladder` | Anthropic (direct) | $67.32 | $70.60 | $2.78 | open |
| `B6_termrisk` | Anthropic (direct) | $2.20 | $4.40 | $1.20 | open |
| `B7_readers` | Anthropic (direct) | $2.49 | $6.00 | $3.08 | open |
| `B8_counterfactual` | Anthropic (direct) | $0.78 | $4.00 | $3.19 | open |
| `claude_direct` | Anthropic (direct) | $84.34 | $84.34 | $0.00 | closed |
| `reserve_nov` | Anthropic (direct) | $26.99 | $30.00 | $3.01 | open |
| `oct22_trackA_untracked` | Anthropic (estimated, outside ledger) | $30.00 | $30.00 | $0.00 | closed |
| `B3_ladder` | OpenRouter | $0.50 | $70.60 | $2.78 | open |
| `B5_r6_annotator` | OpenRouter | $0.38 | $5.00 | $4.62 | open |
| `B6_termrisk` | OpenRouter | $0.99 | $4.40 | $1.20 | open |
| `B7_readers` | OpenRouter | $0.43 | $6.00 | $3.08 | open |
| `B8_counterfactual` | OpenRouter | $0.03 | $4.00 | $3.19 | open |
| `R5` | OpenRouter | $13.95 | $13.95 | $0.00 | closed |
| `reserve` | OpenRouter | $1.53 | $1.53 | $0.00 | closed |
| `A1_advisor` | Sarvam (direct) | $0.02 | $40.00 | $22.87 | open |
| `A1_voice_adapt` | Sarvam (direct) | $4.77 | $20.00 | $15.23 | open |
| `V2V3` | — | $0.00 | $0.00 | $0.00 | closed |
| `demo` | — | $0.00 | $0.00 | $0.00 | closed |
| `claude_direct_A` | — | $0.00 | $0.00 | $0.00 | closed |
| `B4B5_docs` | — | $0.00 | $10.00 | $10.00 | open |
| `demo_nov` | — | $0.00 | $5.00 | $5.00 | open |

## By model

| Provider | Model | Calls or batches | Spend |
|---|---|---|---|
| Anthropic (direct) | `claude-fable-5-1` | 16 | $43.72 |
| Anthropic (direct) | `claude-fable-5-2` | 1 | $15.93 |
| Anthropic (direct) | `claude-haiku-4-5` | 22 | $11.13 |
| Anthropic (direct) | `claude-haiku-5-5` | 2,851 | $6.47 |
| Anthropic (direct) | `claude-opus-5-5` | 193 | $91.40 |
| Anthropic (direct) | `claude-sonnet-4-6` | 1 | $11.07 |
| Anthropic (direct) | `claude-sonnet-5-5` | 2,708 | $64.97 |
| Anthropic (estimated, outside ledger) | `claude ladder (8 models)` | 1 | $30.00 |
| OpenRouter | `anthropic/claude-haiku-4.5` | 3,972 | $14.76 |
| OpenRouter | `google/gemini-2.5-flash` | 25 | $0.38 |
| OpenRouter | `google/gemini-2.5-flash-lite` | 20,105 | $2.67 |
| Sarvam (direct) | `bulbul:v4-flash` | 35 | $4.78 |
| Sarvam (direct) | `saaras:v4` | 34 | $0.02 |

## Notes

* Open reservations at the snapshot: $0.00. The $0.33 that sat open on the closed R5 task (8 reservations from the 14 Oct run that died at 01:43 IST) was closed on 16 Nov at its estimate; it was already counted in R5's total.
* `oct22_trackA_untracked` ($30) is Track A's 22 Oct model ladder, which ran outside the ledger. It is an estimate from token counts (computed as about $30.05, recorded as $30.00), not a billed figure, and is the one row the consoles may not match exactly.
* `claude_direct` spent $5.84 on 11 Nov: the A3 v2 prompted batches submitted on 22 Oct and collected then; it is an October task.
* `docs/PAPER_FACTS.md` §20's "November $98.13" is B3_ladder + B5_r6_annotator + B6_termrisk + reserve_nov at that moment, each rounded first (67.82 + 0.38 + 2.94 + 26.99); unrounded it is $98.12.
* Sarvam charges are in rupees; the ledger converts at the rate in each settle note.
* Shared ledger committed now (settled + open): $297.27.
