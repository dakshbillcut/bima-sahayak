# F1 table (draft, 28 Nov 2026; branch `lead/f1`)

Every F1 the owner's "F1 everywhere" rule (lead prompt section 5, 27 Nov)
asks for, in one place. This draft covers items 1 to 4 (C1/R6, LifeSpec, A4,
B7). The lead adds items 5 to 8 (C4, B6, A3, A1 and the fact lock) from the
other streams.

**How every number here is computed.** `bima.eval.f1` (`src/bima/eval/f1.py`,
tested on a hand-made example in `tests/test_f1.py`): F1 = 2TP / (2TP + FP +
FN) from the counts, never from rounded P and R. The 95% interval is a
percentile bootstrap with 1,000 resamples, where the unit is the policy, the
document, the letter or the bill named in each row. Micro F1 pools the counts
over classes. Macro F1 is the mean per-class F1 over the classes with at least
5 positives; classes with fewer are listed, not averaged. "Agent-judged" means
a Claude agent judged the truth, not a person.

| # | Result | Who / what | Averaging | TP | FP | FN | P | R | **F1 [95% CI]** | Unit (n) | Truth | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | C1 / R6 policy reading, hosp21 | parser | micro, 15 fields | 126 | 44 | 119 | 0.741 | 0.514 | **0.607** [0.542, 0.670] | policy (21) | owner-reviewed silver | HEADLINE N-R6-10; `reports/R6_review.md` |
| 1 | same | parser | macro, 15 fields | | | | | | 0.563 [0.497, 0.621] | policy (21) | same | same |
| 1 | same | annotator A (Claude, model) | micro | 207 | 14 | 38 | 0.937 | 0.845 | **0.888** [0.860, 0.915] | policy (21) | same | same |
| 1 | same | annotator A | macro | | | | | | 0.874 [0.837, 0.902] | policy (21) | same | same |
| 1 | same | annotator B (Gemini, model) | micro | 189 | 21 | 56 | 0.900 | 0.771 | **0.831** [0.761, 0.886] | policy (21) | same | same |
| 1 | same | annotator B | macro | | | | | | 0.825 [0.751, 0.880] | policy (21) | same | same |
| 1 | C1 / R6, all25 | parser / A / B | micro | 134 / 216 / 196 | 50 / 14 / 30 | 131 / 49 / 69 | | | 0.597 / 0.873 / 0.798 | policy (25) | same | `results/r6_review.json` |
| 1 | C1 / R6, hosp19 | parser / A / B | micro | 123 / 192 / 179 | 38 / 13 / 15 | 105 / 36 / 49 | | | 0.632 / 0.887 / 0.848 | policy (19) | same | same |
| 2 | LifeSpec, 49 documents of the precision sample, all fields | LifeSpec parser (`117f2fd`) | micro, 14 fields | 315 | 28 | 127 | 0.918 | 0.713 | **0.803** [0.771, 0.834] | document (49) | **agent-judged** against the PDF, page and quote | HEADLINE N-B4-L2; `reports/B4_lifespec.md` |
| 2 | same | same | macro, 14 fields | | | | | | 0.781 [0.748, 0.816] | document (49) | same | same |
| 3 | A4 wrongful-deduction detection, text, test (after Excl02) | product audit | micro | 116 | 0 | 1 | 1.000 | 0.991 | **0.996** [0.986, 1.000] | letter (123) | generator's injected faults (synthetic) | HEADLINE E5-F1; `reports/A4_claim_understander.md` §5.3 |
| 3 | same, per deduction category | | macro, 5 categories | | | | | | 0.996 [0.986, 1.000] | letter (123) | same | `results/a4_wrongful_f1.json` |
| 3 | same, non-payable category | | per class | 24 | 0 | 1 | 1.000 | 0.960 | 0.980 [0.931, 1.000] | letter | same | same |
| 3 | same, co-pay / deductible / proportionate / room | | per class | 29 / 17 / 22 / 24 | 0 | 0 | 1 | 1 | 1.000 each | letter | same | same |
| 4 | B7 line items, strict (head + amount within Rs 1), current heads | OCR+rules | micro | 14,515 | 912 | 941 | 0.941 | 0.939 | **0.940** [0.935, 0.945] | bill (200; 600 readings) | generator's lines (synthetic) | HEADLINE N-B7-5; `reports/B7_readers.md` addendum 28 Nov |
| 4 | same | OCR+Haiku 5.5 / OCR+Flash-Lite | micro | 14,614 / 14,603 | 819 / 826 | 842 / 853 | | | 0.946 / 0.946 | bill (200) | same | `results/b7_line_f1.json` |
| 4 | same | Haiku 5.5 vision | micro | 14,455 | 976 | 1,001 | 0.937 | 0.935 | 0.936 [0.928, 0.943] | bill (200) | same | same |
| 4 | same | **Flash-Lite vision (default)** | micro | 14,554 | 877 | 902 | 0.943 | 0.942 | **0.942** [0.935, 0.949] | bill (200) | same | same |
| 4 | same | Sonnet 5.5 vision (poor only) | micro | 4,900 | 252 | 252 | 0.951 | 0.951 | 0.951 [0.945, 0.957] | bill (200) | same | same |
| 4 | same, ceiling | true lines, heads re-classified | micro | 4,926 | 226 | 226 | 0.956 | 0.956 | 0.956 [0.951, 0.961] | bill (200) | same | same |
| 4 | B7 line items, heads on payable lines only, current | OCR+rules / Flash-Lite vision | micro | 15,123 / 15,202 | 304 / 229 | 333 / 254 | | | 0.979 / 0.984 | bill (200) | same | same |
| 4 | B7 wrongful deductions, end to end (letters v2), current heads | OCR+rules | micro | 114 | 59 | 93 | 0.659 | 0.551 | 0.600 [0.510, 0.693] | bill (200) | same | HEADLINE N-B7-6 |
| 4 | same | Flash-Lite vision | micro | 128 | 21 | 77 | 0.859 | 0.624 | **0.723** [0.635, 0.801] | bill (200) | same | `results/b7_wrongful_f1.json` |

Not averaged (fewer than 5 positives): A4 kind `W_prop_exempt_heads` (2
positives, both found); B7 head `procedure` (no true line). C1/R6, LifeSpec:
every field had at least 5 positives.

**Caveats a reader needs.**

* C1/R6: the silver is the owner's review of the two model annotators'
  disagreements (one person); A and B are models, not people. The lead
  prompt's expected "about 0.91 / 0.83 / 0.62" came from the superseded hub
  P/R; from today's counts they are 0.888 / 0.831 / 0.607.
* LifeSpec: agent-judged, on today's specs; the precision sample's 43/50 was
  on the specs before `117f2fd`. Judging rules are in
  `scripts/lifespec_recall_sample.py`.
* A4: dev and test share the generator and phrase bank, and the test set has
  been scored more than once (report 5.3). No false positive, so the interval
  is narrower than it should be.
* B7: every bill is synthetic. "Current" heads are post hoc (the word-join
  fixes were written from B7 failures). The wrongful-deduction counts equal
  the published ones only on the `8a87c21` tree; today's engine gives more
  false flags on letters v2, which need re-pricing.

*Superseded 28 Nov (lead/records, B10): "Items 5 to 8 (to be added by the
lead)".* The complete table, items 1 to 8 (C4 positive agreement and the
model's per-flag F1 against each person; B6 on silver-dev and on the human
labels; A3 terms to watch and A3 entailment; the A5 fact lock, the claim
number, the A6 reader; A1 marked `[PENDING lead/a1-evals]`), is the "F1 table"
section of the combined report in `REPORT_FOR_REVIEW.md` (Lead, Report L1).
