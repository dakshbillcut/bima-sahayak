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

## 4. Bonus rate and bonus earned are separate fields (commit `46d5fca`)

`PolicySpec.cumulative_bonus_rate_pct` (new) holds the wording's rate per
claim-free year. `cumulative_bonus_pct` keeps the meaning it has everywhere
else in the code, **bonus already earned**, which the engine adds to the sum
insured. A wording cannot know what a customer has earned, so the parser now
leaves it absent ("earned bonus is printed on the policy schedule, not the
wording"), and A2 fills it from the user's schedule as before.

* **Migration:** the new field has a default, so specs written before 16 Nov
  still load (tested). No caller changed: A2 already blanked the parsed value.
* **Effect, measured** (`scripts/measure_spec_change.py`; 200 synthetic claims ×
  133 specs = 26,600 pairs; `results/spec_change_16nov_bonus.json`): 45 specs
  stop crediting a rate as bonus; 296 pairs change payout, all where the sum
  insured binds. Fixtures change only in product names; suite green.

## 5. Specified-disease lists (Excl02): read and measured, behind one switch

`specified_list()` reads the list under the standard item "List of specific
diseases/procedures" (or "the following listed conditions, surgeries"), up to
the next waiting-period code or heading, and records conditions from a fixed
vocabulary (cataract, hernia, hydrocele, hysterectomy, fibroids, piles,
fistula, fissure, sinusitis, tonsils, adenoids, gall bladder and urinary
stones, prostate, varicose veins, osteoarthritis, joint replacement, gout,
spondylosis, disc, nasal septum, pancreatitis, thyroid and others), with
synonyms, because the engine matches them as substrings of the diagnosis.

* **Found:** 54 of the 74 wordings with an Excl02 waiting period. The 20
  without are Niva Bupa's updated wordings and Aditya Birla's, whose lists sit
  in annexures under other headings.
* **Read by the agent**, 8 random lists against the source text: after one fix
  ("Pilonidal Sinus" and "Umbilical Sinus" had produced "sinusitis") every
  term was in its list. One Star top-up has two tiers (12 and 24 months)
  merged into the first period; a known limitation.
* **Switched on (16 Nov)** after Track A moved the A2 worked example's first
  inception to 15/03/2024 (`8453681`). With it on, 690 of 26,600 basket pairs
  on 54 specs become repudiated (`results/spec_change_16nov_lists_on.json`,
  measured before the exception fix below), which is right by the wordings.
  The A2 example now reads "Waiting period for 'hernia' was served on
  15 March 2026". Fixtures re-recorded: `mypolicy_estimate.json`,
  `mypolicy_estimate_no_schedule.json`, `mypolicy_preauth.json`,
  `_PROVENANCE.json`.
* **Exception fix (16 Nov, found by the re-check below).** Star's list reads
  "diseases of the ... Eye (other than retinal detachment)" and the parser had
  recorded "retina". A condition preceded by "other than", "except",
  "excluding" or "but not" is now skipped (test
  `test_a_condition_named_only_as_an_exception_is_not_on_the_list`).

## 5b. Road ambulance cap (16 Nov, for List I item 67)

`ambulance_benefit()` reads the first rupee cap on road or emergency ambulance
and what it is per ("Up to Rs. 750/- per hospitalization"; "subject to a
maximum of Rs.2000/- per hospitalisation"); "Ambulance collar" and "Ambulance
equipment" (List I items) are not read as a benefit. Found in **32 of 130**
wordings; 14 random quotes read by the agent were all right (Niva Bupa Heart
Beat's Rs 2,000 is its non-network cap, which the quote shows). A per-basis
the wording does not state is recorded as "unstated", not guessed. Not used by
the engine.

## 6. Field precision on the same 50 fields

`python scripts/recheck_v1_field_sample.py` finds each of sample 3's 50 fields
(seed 20261016) in today's specs.

* **Bonus split and exclusion fixes only:** 50 of 50 unchanged, **46/50, 0.92
  [0.81, 0.97], before and after**.
* **Lists switched on, as measured:** 45 unchanged, 5 Excl02 items changed and
  re-read against their source lists: 4 right, 1 wrong (#32, "retina" from
  "(other than retinal detachment)"). **45/50, 0.90 [0.79, 0.96]**
  (`results/v1_field_sample_v3_recheck_lists_on.json`).
* **After the exception fix, post-hoc:** #32's 20 terms are all in the Star
  Medi Classic list (p.7), so 46/50. This sample found the defect, so this
  figure is not an independent measure; the as-measured 45/50 is the one to
  quote. The script keeps post-hoc judgements in `POST_HOC`, tied to the exact
  value judged, and marks those rows `post_hoc`.

Judgements are the Track B agent's, against the source text, not a person's.

## Not done here, and why

* **`TRAVEL_TERMS` fixed (16 Nov, after Track A's `NEEDS-B`).** Line 83 of
  `wording_spec.py` held literal backspace characters where a word boundary
  was meant, so "travel" and "trip" never matched (silent bug 29). Fixed;
  `tests/test_no_control_bytes.py` now fails on any control byte in `src/`,
  `scripts/` or `tests/`. Parsed specs fall from 133 to **130**: Student
  Explore Health Unlimited (CIS and wording) and Group Domestic Travel are
  classed as travel, as V1 had already listed them as not in-patient. One of
  them (Student Explore, UIN CHITIOP24111V012324) is in R6's pre-drawn set of
  25; it stays there and is reported as "not parsed: travel", because
  dropping a pre-drawn item would bias R6.
