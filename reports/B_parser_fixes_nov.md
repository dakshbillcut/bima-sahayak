# Parser fixes for Track A (November, 16 Nov 2026)

Track A's `NEEDS-B` lines on the health wording parser
(`src/bima/parsing/wording_spec.py`). All 133 PolicySpecs were regenerated with
`python scripts/parse_health_wordings.py` (no API calls).

## What changed in the specs, and what did not

Compared field by field against the specs before the change
(all 133 files, same file names):

| Field path | Specs or entries changed |
|---|---|
| `exclusions.value[].text` and `exclusions.evidence[].quote` | 1,638 of 1,638 |
| `exclusions.value[].permanent` | 247 (every Excl01, Excl02, Excl03) |
| `product_name` | 133 |
| `exclusions.evidence[].page` | 1 (the clause now starts on the page before its code) |
| **anything else, including every field the engine reads** | **0** |

Parsed 133, executable 133, with UIN 125: unchanged. The engine ignores
`permanent` for standard codes (`src/bima/engine/exclusions.py`), so no
payout, estimate or score moves. Suite: 1,291 passed, 8 skipped; ruff clean.

## 1. `permanent` is now false for waiting periods

Set from the reference table's `kind` (`data/reference/irdai_standard_exclusions.csv`):
Excl01–Excl03 are `waiting_period`, so `permanent=False`; the rest stay
`True`. Before, all 1,638 parsed exclusions were `True`.

## 2. Each exclusion quotes its own clause

**The defect.** The quote started at the code and ran 240 characters on. In
CIS tables ("Rest Cure … Excl 05 Obesity … Excl 06") that is the *next*
exclusion's title, and in wordings that put the code after the body it is the
next clause.

**The fix.** A clause starts at its own title when one is found shortly before
the code (one or two cue words per code, in `EXCLUSION_TITLE_CUES`), walking
back to the start of a title whose cue is mid-sentence; otherwise at the code.
It ends where the next exclusion's title begins, at the next code, or at a
"Specific / Other exclusions" heading, and never runs past 400 characters.
Codes above Excl18 still count as boundaries.

**Measured.**

| | Before | After |
|---|---|---|
| Proxy, all 1,638: quote contains its own title cue and no other code's cue | 388 (23.7%) | **1,552 (94.7%)** |
| Read by the agent, fresh sample of 40 (seed 20261117, drawn after the last change): the quote is this code's clause and carries no other exclusion's text | not measured | **34/40, 0.85 [0.71, 0.93]** |

The 40 were read by me (the agent), not by a person; treat it as a check, not
a precision estimate for the paper. A first sample (seed 20261116) was used to
find defects and is not reported as a result: 33/40 before the last fix.

Remaining failure modes in the held-out 40: two-column pages that the PDF text
layer interleaves (3), a capitalised word in the middle of the next title
(2), a non-standard clause run on after the last standard one (1). Some quotes
also carry page furniture (CIS headers and footers) between title and code;
none of those were counted as failures.

Track A's example (`aditya_birla_health__…active-one-NXT…__b734cc6d9ce06516.json`,
Excl04) now quotes "Investigation & Evaluation (Code- Excl04)" instead of
"Excl04) 2. Rest Cure, rehabilitation and respite care (Code-".

Reproduce: `python scripts/sample_exclusion_quotes.py --seed 20261117`.

## 3. A readable `product_name`

Found in this order, and recorded per document in `results/v1_step1_parse.json`
(`product_name`, `product_name_source`: method, page, quote):

| Method | Specs |
|---|---|
| The document's own "Product Name:" label (UIN and company cut off) | 45 |
| A title line just before the UIN on page 1 | 12 |
| The file name with storage words, versions, dates and hashes removed | 73 |
| The file stem, unchanged (nothing better found) | 3 |

Activ One's variants (MAX, NXT, VIP, VIP Plus, VYTL) are named from the
insurer's own folder, the only place the variant appears. A caller can still
pass `product_name` (the "My policy" upload does when the user types one).

`search_library` (Track A's `bima.personal.policy`) now also matches the spec's
file name, so a search for "active one max" still finds Activ One MAX; the
insurer spells it "Activ". One-line additive change, flagged to Track A.

## Not done here, and why

* **`cumulative_bonus_pct` holds the accrual rate.** Renaming it changes what
  the engine adds to the sum insured for 45 specs, so it moves numbers in
  Track A's engine and A2. Proposal for Track A: a product-level
  `bonus_rate_pct_per_claim_free_year` plus `bonus_cap_pct`, and the accrued
  amount only on `PersonalPolicy`. Not changed.
* **Specified-disease lists (Excl02 `applies_to`).** Filling them would let the
  engine apply a waiting period it never applies today, so estimates move.
  Next Track B parser task, announced before the specs change.
* **`TRAVEL_TERMS` is broken.** Line 83 of `wording_spec.py` holds literal
  backspace characters where `\b` was meant, so "travel" and "trip" never
  match (found 16 Nov). Fixing it reclassifies 5 documents: 3 parsed specs
  become "travel" (Student Explore Health Unlimited CIS and wording, Group
  Domestic Travel; all three are already on V1's "not in-patient" list), one
  personal-accident and one unclear document become "travel". Parsed would
  fall from 133 to 130. Left as is until Track A says whether A2's library
  may lose those three.
