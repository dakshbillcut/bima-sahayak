# Superseded B6 / C4 outputs (backup)

Written by commit `387f786` (26 Nov 2026) from the **hub** export of one reader's C4 labels, which the
owner's decision L3 (lead prompt, 27 Nov) replaces with the record-page exports
`tools/term_review/term_labels_Daksh.csv` and `term_labels_Amey.csv` (commit `0b2dc0f`).

| File here | Was at | Superseded by |
|---|---|---|
| `b6_gold.json` | `results/b6_gold.json` | the two-annotator import (`scripts/import_term_review.py`), see `reports/B6_dicey_terms.md` |
| `gold.json` | `data/benchmarks/b6/gold.json` | same |
| `b6_gold_scores.json` | `results/b6_gold_scores.json` | `scripts/score_b6_on_gold.py` on the new gold labels |

Kept unchanged as a backup; nothing reads these files. The headline rows built from them (N-B6-5, N-B6-6,
N-B6-7: macro-F1 0.368) are marked superseded in `reports/HEADLINE_NUMBERS.md`.
