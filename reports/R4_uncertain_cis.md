# R4: the 56 "uncertain" CIS documents, re-checked

14 October 2026. Script: `scripts/recheck_uncertain_cis.py` (no API). Result:
`results/r4_uncertain_cis.json`.

The first CIS pass (`scripts/fetch_and_classify_cis.py`, a keyword count) left
56 of 251 CIS documents "uncertain". `docs/STATUS_REPORT.md` hoped that "even
half being health would add ~28 specs". Re-read with the content classifier
built for V1 step 1 (`bima.parsing.wording_spec.classify`):

| Now classified as | Documents |
|---|---|
| Health indemnity | **0** |
| Personal accident | 4 |
| Travel | 3 |
| Motor | 1 |
| Fixed benefit | 1 |
| Duplicate of another uncertain file (same bytes) | 4 |
| Unclear to the classifier | 43 |

The 43 "unclear" are other general-insurance lines the classifier has no
category for, which their names confirm: marine (specific voyage, open
policy/cover, duty, increased value), burglary, plate glass, money,
professional indemnity for doctors, carriers' liability, home, cyber, poultry,
aquaculture, engineering (erection all risk, contractors' plant and
machinery, all risk), fire (SFSP), roadside-assistance and compulsory PA
add-ons, PMSBY and other micro/group accident covers, and a few travel and PA
products the keyword count could not place.

**Changed: 56 of 56 moved out of "uncertain"; 0 became health.** The health
CIS count stays at 77, and no PolicySpec is added.
