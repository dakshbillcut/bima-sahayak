# B4 step 4: LifeSpec over the held life documents (16 Nov 2026)

`bima.parsing.life_spec.build_life_spec` reads a life policy document by
pattern, with the page and quote for every value and the reason for every
absent field; no model is used. `scripts/parse_life_specs.py` runs it over
the data checkout's `data/raw/life_wordings/` into
`data/processed/life_specs.jsonl` (data checkout); counts in
`results/life_specs_summary.json`.

## Counts

| | |
|---|---|
| PDFs | 2,525 (326 duplicates by hash, 70 without text, 2 unreadable) |
| Parsed | 2,127 |
| With a UIN | 1,839; 1,780 of them in IRDAI's life list (the census) |
| Riders | 156 |
| Linked (ULIP) documents | 617 |
| Plan kind | savings 471, term 193, annuity 85, pension 31, health 29, not stated 472 |

Fill rates: individual/group 0.35, linked 0.86, participating 0.48, plan kind
0.60, free look 0.81, grace period 0.61, surrender after 0.10, revival 0.27,
policy loan 0.64. For linked documents: fund management charge 0.41, premium
allocation 0.60, policy administration 0.59, mortality 0.64, discontinuance
0.57.

## Field precision (fixed seed 20261116, 50 fields)

**As measured: 43/50 = 0.86 [0.74, 0.93]** (`results/life_field_sample.json`,
judged by the Track B agent against each quote and, where the quote was cut
short, the source page; not a person). The seven wrong:

* **Four revival periods were Section 45** of the Insurance Act ("called in
  question within three years ... from the date of revival"), which names
  revival but is not a revival period.
* One free-look period read as 30 where the document says "fifteen (15) days
  (30 days ... distance marketing)": the bracketed figure was skipped.
* One "Policy Loan Not Applicable" read as a loan being available.
* One grace period read as 15 days, which applies to monthly payers only;
  other modes have 30.

All four defects are fixed with a test each, built from the real text. After
the fix, the three single-value errors read correctly and the four Section 45
items have no revival period (so 46 values remain, all right); that is
post-hoc, because this sample found the defects. **Revival fill fell from
0.66 to 0.27**: most revival values in the first run were Section 45. Free
look rose from 0.77 to 0.81. A new sample with a new seed is the way to
re-measure; the script refuses to pin the old verdicts on a new draw.

## Also fixed today

The classification pattern widened in `58a6b36` backtracked exponentially
(an empty alternative inside a repeat); a run sat for about two hours. Fixed
with atomic words and a timing test (`e7a42ed`).

## For Track A (A7)

`LifeSpec` (schema `bima.schemas.life_spec`) has individual/group, linked,
participating, plan kind, rider, free look, grace, surrender-after, revival,
policy loan, and for ULIPs five charge flags and the fund management charge,
each `Sourced`. Read the JSONL from the data checkout; join to the census by
UIN (`data/census/products.csv`). Low fill on surrender-after (0.10) and
revival (0.27) means those two should be shown only where present.
