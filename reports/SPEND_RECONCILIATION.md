# Spend reconciliation

Built by `python scripts/spend_reconciliation.py` from `spend.jsonl` (22,557 settled calls or batches). Dates are UTC, as both consoles show them.

**How to check in five minutes.** Open the Anthropic console (Usage → Cost, group by day) and compare it with the *Anthropic (direct)* rows below; open OpenRouter → Activity and compare with the *OpenRouter* rows. The ledger records what each response's usage cost at the price recorded in the ledger (`python -m bima.llm.budget prices`), so small differences from rounding and batch discounts are expected; a difference of more than a few cents on a day means a call was not recorded.

## By provider and day

| Provider | Day (UTC) | Ledger spend |
|---|---|---|
| Anthropic (direct) | 2026-10-22 | $78.50 |
| Anthropic (direct) | 2026-11-11 | $100.81 |
| Anthropic (estimated, outside ledger) | 2026-10-22 | $30.00 |
| OpenRouter | 2026-10-13 | $8.24 |
| OpenRouter | 2026-10-14 | $6.57 |
| OpenRouter | 2026-10-22 | $0.66 |
| OpenRouter | 2026-11-11 | $1.87 |

**Totals by provider:** Anthropic (direct) $179.31; Anthropic (estimated, outside ledger) $30.00; OpenRouter $17.34.

## By ledger task and provider

| Task | Provider | Spend | Cap | Left | Status |
|---|---|---|---|---|---|
| `B3_ladder` | Anthropic (direct) | $66.04 | $70.60 | $4.06 | open |
| `B6_termrisk` | Anthropic (direct) | $1.94 | $4.40 | $1.46 | open |
| `claude_direct` | Anthropic (direct) | $84.34 | $84.34 | $0.00 | closed |
| `reserve_nov` | Anthropic (direct) | $26.99 | $30.00 | $3.01 | open |
| `oct22_trackA_untracked` | Anthropic (estimated, outside ledger) | $30.00 | $30.00 | $0.00 | closed |
| `B3_ladder` | OpenRouter | $0.50 | $70.60 | $4.06 | open |
| `B5_r6_annotator` | OpenRouter | $0.38 | $5.00 | $4.62 | open |
| `B6_termrisk` | OpenRouter | $0.99 | $4.40 | $1.46 | open |
| `R5` | OpenRouter | $13.95 | $13.95 | $0.00 | closed |
| `reserve` | OpenRouter | $1.53 | $1.53 | $0.00 | closed |
| `V2V3` | — | $0.00 | $0.00 | $0.00 | closed |
| `demo` | — | $0.00 | $0.00 | $0.00 | closed |
| `claude_direct_A` | — | $0.00 | $0.00 | $0.00 | closed |
| `B7_readers` | — | $0.00 | $6.00 | $6.00 | open |
| `B8_counterfactual` | — | $0.00 | $4.00 | $4.00 | open |
| `B4B5_docs` | — | $0.00 | $10.00 | $10.00 | open |
| `A1_advisor` | — | $0.00 | $40.00 | $40.00 | open |
| `A4A5_claims` | — | $0.00 | $25.00 | $25.00 | open |
| `demo_nov` | — | $0.00 | $5.00 | $5.00 | open |

## By model

| Provider | Model | Calls or batches | Spend |
|---|---|---|---|
| Anthropic (direct) | `claude-fable-5-1` | 16 | $43.72 |
| Anthropic (direct) | `claude-fable-5-2` | 1 | $15.93 |
| Anthropic (direct) | `claude-haiku-4-5` | 20 | $9.34 |
| Anthropic (direct) | `claude-haiku-5-5` | 22 | $4.41 |
| Anthropic (direct) | `claude-opus-5-5` | 23 | $62.40 |
| Anthropic (direct) | `claude-sonnet-4-6` | 1 | $11.07 |
| Anthropic (direct) | `claude-sonnet-5-5` | 23 | $32.46 |
| Anthropic (estimated, outside ledger) | `claude ladder (8 models)` | 1 | $30.00 |
| OpenRouter | `anthropic/claude-haiku-4.5` | 3,972 | $14.76 |
| OpenRouter | `google/gemini-2.5-flash` | 25 | $0.38 |
| OpenRouter | `google/gemini-2.5-flash-lite` | 18,453 | $2.21 |

## Notes

* Open reservations now: $0.00. The $0.33 that sat open on the closed R5 task (8 reservations from the 14 Oct run that died at 01:43) was closed on 16 Nov at its estimate; it was already counted in R5's total.
* `oct22_trackA_untracked` ($30) is Track A's 22 Oct model ladder, which ran outside the ledger. It is an estimate from token counts, not a billed figure, and is the one row the consoles may not match exactly.
* The owner's $200 November budget is the open tasks; October tasks are closed at what they spent.
* Ledger total committed: $226.66.
