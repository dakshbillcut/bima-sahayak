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

## Recall and F1 on the same documents (28 Nov 2026, F1 everywhere)

Precision alone cannot say what LifeSpec misses. So every field of the **49
documents behind the 50-item sample** was judged against the PDF text: the
nine general fields, and the five charge fields where the document is unit
linked (511 cells; 175 charge cells of non-linked documents are not
applicable). Each miss or wrong value has its page and quote in
`results/lifespec_recall_sample.json`. The method is the same as for
precision: **judged by an agent (a Claude subagent on `lead/f1`), not a
person**. The rules were fixed before judging and apply to P and R alike
(`scripts/lifespec_recall_sample.py` docstring). The main ones: the grace
period is the non-monthly figure when two are given; a unit-linked plan's
five-year lock-in counts as its surrender period; a revival period counts
only in years; the Discontinued Policy Fund's 0.5% is not the plan's fund
management charge.

The cells are today's specs (parser of `117f2fd`, after the four fixes,
re-generated from the PDFs and identical to `life_specs.jsonl`). The 43/50
above was measured on the earlier specs, so it is not the precision of these
cells.

| Micro over 14 fields (TP 315, FP 28, FN 127) | Value [95% CI, document bootstrap, 1,000] |
|---|---|
| Precision | 315 / 343 = **0.918** [0.885, 0.947] |
| Recall | 315 / 442 = **0.713** [0.676, 0.754] |
| F1 | **0.803** [0.771, 0.834] |
| Macro F1 (14 fields, all with at least 5 positives) | 0.781 [0.748, 0.816] |

| Field | TP | FP | FN | F1 |
|---|---|---|---|---|
| individual | 27 | 0 | 7 | 0.885 |
| linked | 45 | 3 | 4 | 0.928 |
| participating | 37 | 0 | 5 | 0.937 |
| plan kind | 37 | 5 | 10 | 0.832 |
| free look | 45 | 1 | 1 | 0.978 |
| grace period | 19 | 10 | 23 | **0.535** |
| surrender after | 3 | 0 | 27 | **0.182** |
| revival | 15 | 0 | 26 | **0.536** |
| policy loan | 28 | 5 | 16 | 0.727 |
| fund management charge | 4 | 4 | 8 | 0.400 |
| premium allocation, policy administration, mortality, discontinuance | 14 / 14 / 14 / 13 | 0 | 0 | 1.000 |

(A filled value that is wrong where the document states another counts once
as an FP and once as an FN.)

What it misses, by pattern:

* **Definitions.** "Revival Period means a period of five consecutive years"
  (most of the 26 revival misses) and "Grace Period means 15 days for monthly
  and 30 days for all other modes" (most of the 15 grace periods left empty)
  are not read: the revival pattern needs "within N years", and neither
  pattern reads a figure written with its word in brackets ("fifteen (15)
  days", "15 (Fifteen) days").
* **Surrender** is filled in 3 of the 30 documents that state it ("acquire a
  Surrender Value after ... first 2 Policy Years", or a ULIP lock-in).
* **Grace periods read wrongly (10):** the bracketed monthly figure ("30
  days (15 days for monthly mode)", 4), the monthly figure given first (4),
  and a nearby sentence (2: a notice period, a "Not Applicable" row). **One is
  a regression:** sample item 12 (Reliance Fixed Savings) was read as 30, and
  judged right, before `117f2fd`; today's parser reads 15, because the
  monthly-only rule of `117f2fd` takes "30 days (15 days for monthly
  frequency)" for a monthly-only 30 and skips it. So the note above
  that "46 values remain, all right" does not hold for item 12. Sample item 9
  (FG Easy Invest, "15 days ... for payment of monthly premium and 30 days for
  Annual mode") was judged right at 15 in the precision sample; under the rule
  here it is wrong.
* **Loans (5 FP):** a heading or contents line ("Policy Loan") read as a loan
  that the text then refuses ("Loan facility is not available", "We shall not
  grant any loans", "Policy Loan, if applicable Not applicable").
* **Linked (3 FP):** "Non – Linked" with a spaced dash read as linked (2), and
  a CIS row "Lock-in period for Linked Insurance product – Not applicable".
* **Fund management charge (4 FP):** the Discontinued Policy Fund's 0.5% taken
  for the plan's charge (Future Generali and Reliance documents).

Reproduce: `BIMA_DATA_ROOT=<data checkout> python scripts/lifespec_recall_sample.py`,
then `python scripts/score_f1.py lifespec` (`results/lifespec_f1.json`). Nothing
was fixed after this measurement.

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
