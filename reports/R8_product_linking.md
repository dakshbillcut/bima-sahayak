# R8: linking awards to wordings through product names

14 October 2026. Script: `scripts/link_awards_to_wordings.py` (no API).
Result and hand check: `results/r8_links.json`.

**Rule fixed before running** (BUILD_PLAN R8): attempt Phase 6's predictive
test only if hand-checked link precision is ≥ 0.90 and at least 5 insurers
have ≥ 20 linked awards. Otherwise report the link rate and keep Phase 6
descriptive.

## Result

| | |
|---|---|
| Policy documents with a usable product phrase (V1 step 1 specs) | 102 |
| Health awards (text-deduplicated) | 3,257 |
| Awards linked to a document | **13 (0.4%)** |
| Linked by insurer | Star Health 11, Niva Bupa 2 |
| Insurers with ≥ 20 links | **0** (rule needs 5) |
| Hand-checked precision (all 13) | **5 / 13 = 0.38** [Wilson 0.18, 0.64] (Claude-reviewed, not human) |

**Decision: Phase 6 stays descriptive.** Both conditions fail.

## Why it fails, and why better matching would not save it

The ceiling is structural. The insurers whose wordings we hold barely appear
among the health awards: Star Health 68 awards, Niva Bupa 7, ManipalCigna 3,
Care Health 2, Aditya Birla Health 0. The award corpus is dominated by the four
public-sector insurers (New India, United India, National, Oriental: 1,673
health awards together), and their awards name the product generically:
"Mediclaim Policy" appears in 360 health awards, "Individual Mediclaim" and
"Group Mediclaim" in about 100 more, names that do not identify one wording
version among products revised many times between 2004 and 2026. Even perfect
matching of the 68 Star awards could not supply 5 insurers with 20 links each.

The 8 wrong links matched ordinary words to product names ("cardiac arrest" →
Star Cardiac Care; "out-patient treatment" → Star Out-Patient Care; "special
endorsement" → Star Special Care). The 5 right ones name the product in the
award's policy-details block ("Medi-Classic Health Insurance Policy", "Heart
Beat Platinum", "Senior Citizens Red Carpet", "Star Comprehensive Insurance
Policy", "Health Companion Policy").

## What would make the predictive test possible

1. Awards from the years and insurers the wordings cover: the recent
   (2018–2023) month-wise awards contain only 113 health awards, from one PDF.
   More recent health award bundles would be needed.
2. Or wordings from the years and insurers the awards cover: archived
   2005–2015 public-sector mediclaim wordings (e.g. via the Wayback Machine),
   matched to awards by insurer and year.
3. Matching on the policy-details block only ("Type of Policy: …"), which the
   5 correct links all came from, would raise precision but not the volume.
