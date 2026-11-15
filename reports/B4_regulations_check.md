# B4 step 6: `bima` against IRDAI's own circulars

Track B, 16 Nov 2026. `python scripts/check_irdai_reference.py` →
`results/irdai_reference_check.json`. Source: IRDAI, *Master Circular on
Standardization of Health Insurance Products*, the owner's download of 15 Nov
2026 (`data/manual/irdai/regulations/`, SHA-256 in the results file). Read
from the PDF's text layer; nothing was typed in by hand.

## Standard exclusions (Chapter III, pp. 96–100)

* **All 18 codes, Excl01–Excl18, are in the circular and in
  `data/reference/irdai_standard_exclusions.csv`**, and each one's kind
  agrees: Excl01–Excl03 are waiting periods, the rest permanent (the parser
  now sets `permanent` from this table).
* Titles agree for 16. For Excl12 and Excl13 our table holds a shortened
  paraphrase ("Alcoholism, drug or substance abuse"; "Treatments in
  establishments not covered") of the circular's longer title ("Treatment for
  Alcoholism, drug or substance abuse or any addictive condition and
  consequences thereof"; "Treatments received in heath hydros, nature cure
  clinics, spas or similar establishments …"). Same exclusion; no change to
  behaviour. The parser's title cues already match the circular's wording.
* **Waiting-period caps:** this circular caps Excl01 and Excl02 at 48 months
  ("not exceeding 48 months"). The 29 May 2024 *Master Circular on Health
  Insurance Business* on disk (17 pages) does not restate a numeric cap. The
  lower caps widely reported for 2024 would sit in the IRDAI (Insurance
  Products) Regulations 2024, which we do not hold, so `bima` does not assume
  them. Our parser accepts 12–60 months for Excl01: 60 is above the circular's
  48 and is left only so that an out-of-rule wording is read rather than
  dropped (none of the 133 specs has more than 48).

## Items not payable or subsumed (Annexure-A, pp. 136–139)

| List | In the circular | In `bima` | Matched |
|---|---|---|---|
| I: not covered | 68 | 67 | 67 |
| II: part of room charges | 37 | 37 | 37 |
| III: part of procedure charges | 23 | 23 | 23 |
| IV: part of cost of treatment | 18 | 18 | 18 |

**One item missing: List I no. 67, "AMBULANCE".** `bima` has "Ambulance
collar" and "Ambulance equipment" (nos. 49, 50) but not item 67, in either
`data/reference/irdai_non_payable_items.csv` or the engine's table
(`bima.reference.non_payable`). A bill line "Ambulance charges" is therefore
treated as payable today. Adding it changes engine answers, and many policies
cover road ambulance as a separate benefit with its own limit (which the item
list does not override), so the change needs Track A's engine and the
policy's ambulance cover together: `NEEDS-A`.

## Not checked yet

* The TPA master circular's claim form (Track A checked it on 16 Nov).
* The standard products list (Arogya Sanjeevani, Saral Suraksha Bima, Corona
  Kavach): the census marks Arogya Sanjeevani by name per insurer; a check of
  each insurer's filing against the census is the next B4 step.
