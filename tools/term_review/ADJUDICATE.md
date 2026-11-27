# C4 adjudication: the 30 clauses Daksh and Amey labelled differently

**For:** Daksh and Amey, together. **Time:** about 45 to 60 minutes (30 clauses, 1.5 to 2 minutes each).
This is the only human step left for C4 (owner's decision, 27 Nov 2026).

**File:** `adjudication_queue.csv` (this folder; opens in Excel or Google Sheets). One row per clause.

| Columns | What they are |
|---|---|
| `text_id` | the clause's id (do not edit) |
| `ambiguous` ... `not_a_clause` | the six labels. **Filled** (0 or 1) where you both agreed; **blank** where you disagreed. Fill each blank with 0 or 1. |
| `disputed` | which labels you disagreed on |
| `split`, `clause_id`, `text` | where the clause is from (dev or test), its id, and its full text |
| `Daksh_flags`, `Daksh_spans`, `Daksh_note` | what Daksh marked, the words he quoted and his note |
| `Amey_flags`, `Amey_spans`, `Amey_note` | the same for Amey |

**How to decide.** Use the guideline `docs/TERM_LABELS.md`, including its 27 Nov change ("directly or
indirectly" earns `ambiguous`). If `not_a_clause` ends up 1, the other labels on that row no longer
matter. A cell you cannot settle can stay blank: that clause then stays out of the gold for that label.
Do not change the filled cells.

**When done.** Save the file as `adjudicated.csv` in this folder (same columns, CSV), then run

    python scripts/run_b6_human_eval.py

It rebuilds the kappa file, the gold labels (now adjudicated), every model score, the thresholds in
`configs/term_flags.json` and the A3 library. The numbers in `reports/B6_dicey_terms.md`,
`reports/HEADLINE_NUMBERS.md` and `docs/PAPER_FACTS.md` §22 are then updated by the agent, with the
interim rows kept as superseded.
