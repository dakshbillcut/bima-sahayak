# L6: V1 scores and coverage restated on the 110 standalone hospitalisation products

Lead subagent, branch `lead/library`, 27 Nov 2026. Owner decision L6 (lead
prompt §1): restate the V1 scores and every coverage figure on the 110
standalone hospitalisation policies, keep 130 as "parsed", take the 8
non-hospitalisation specs out of the demo library and label add-ons as riders.

Commits: `0dbd968` (Care Heart co-pay), `57a94a9` and `22c9260` (eligibility
facts), `aec0c38` (L6 library and scores). Reproduce:

```
python scripts/parse_health_wordings.py        # 130 specs, ~40 s
python scripts/check_spec_product_lines.py     # the product-line verdicts (unchanged)
python scripts/run_policy_scores.py            # ~4 min; summary = 110, summary_all_parsed = 130
python -m pytest tests/test_library_l6.py tests/test_scores.py
```

Everything here is synthetic-basket scoring of published product wordings; no
real claim is involved. Bills in the coverage basket are synthetic.

## 1. Which 110

Track B's classification of 18 Nov (`results/spec_product_lines.json`, HEADLINE
N-SPEC-1, **agent-judged, not checked by a person**): of the 130 parsed specs,
110 hospitalisation, 8 add-on, 8 not hospitalisation, 3 narrow in-patient, 1
home-and-health package. Nothing in that file was changed.

| Group | n | In the demo library? | In the headline denominator? |
|---|---|---|---|
| Standalone hospitalisation | 110 | yes | yes |
| Add-ons (Star Extra Protect, Star Flexi, Young Star Extra Protect, Care Advanced, Care OPD add-on, Care Domestic Staff, Care Extra Care, Care Protect Plus) | 8 | yes, labelled **rider** | no |
| Narrow in-patient (Care Surrogacy and Oocyte, Oriental ART & Surrogacy, Star PM-JAY) | 3 | yes | no |
| Home-and-health package (Oriental Protection Plus) | 1 | yes | no |
| Not hospitalisation: Star Accident Trauma Care, Care Group Secure, Care Secure, Niva Bupa Saral Suraksha Bima (PA); Star Out Patient Care, Star Group OPD Care CIS and wording (out-patient); Oriental drone policy | 8 | **no** | no |

The demo library is what the app shows: My-policy search and load
(`bima.personal.policy`), the V1 policy table and detail (`/api/policies`,
`/api/policy`), and the porting list (`/api/porting/policies`). The rule lives
in one place, `src/bima/library.py`. All 130 specs stay on disk.
The 8 are not listed or searchable anywhere, but a request that already holds
one of their exact doc_ids still loads it (`load_spec`, `/api/mypolicy/*`,
`/api/terms`): the A2 evaluation's 30 users and the term-flag library include
some of them, and hiding them there would have moved A2's numbers, which belong
to another subagent.

## 2. V1 scores, old v. new

"130 before fixes" is the same scoring run on the specs as they were before
this branch (`097e9aa`); the step from it to "130 now" is the Care Heart co-pay
fix alone; the step to "110 now" is L6 alone.

| Figure | 133, 15 Nov (V1-7b) | 130 before fixes | 130 now | **110 now (headline)** |
|---|---|---|---|---|
| Clarity scored | 133 / 133 | 130 / 130 | 130 / 130 | **110 / 110** |
| Clarity mean (range) | 69.07 (28.0–97.0) | 69.24 | 69.24 (28.0–97.0) | **69.09 (28.0–97.0)** |
| Coverage scored (room-rent rule stated) | 35 / 133 (26.3%) | 35 / 130 | 35 / 130 (26.9%) | **32 / 110 (29.1%)** |
| Coverage mean (range) | 60.63 (37.4–84.1) | 60.63 | 60.83 (37.4–84.1) | **59.66 (37.4–80.0)** |
| Distinct coverage scores | 12 | 12 | 12 | **11** |
| Kendall tau-b v. basket B | +0.930 (35) | +0.930 | +0.927 | **+0.921 (32)** |
| Mean assumed defaults per scored policy | 3.54 | 3.54 | 3.57 | **3.59** |
| Clarity tau-b, weights ±25%, 20 draws (min / median / max) | 0.835 / 0.916 / 0.981 | 0.829 / 0.916 / 0.981 | same | **0.839 / 0.919 / 0.982** |

One policy score moved between "130 before" and "130 now": **Care Heart
(`c7129fd19a356f30`) coverage 64.5 → 71.6**, because the engine no longer
applies a 10% co-pay to every claim (§4). Its clarity score is unchanged. The
three coverage-scored specs outside the 110 are Care Advanced (add-on, 51.8),
Oriental ART & Surrogacy (narrow, 84.1) and Star Accident Trauma Care (PA, 84.1);
the last is why the 130 range tops out at 84.1 and the 110 at 80.0.

### Clarity findings (policies affected)

| Finding | of 133 (V1-8) | of 130 now | **of 110 now** |
|---|---|---|---|
| No findable definitions section | 93 (69.9%) | 91 (70.0%) | **78 (70.9%)** |
| At least one dangling cross-reference | 57 (42.9%) | 56 | **49 (44.5%)** |
| Discretionary language | 49 (36.8%) | 48 | **42 (38.2%)** |
| Standard exclusion restated without its code | 48 (36.1%) | 45 | **33 (30.0%)** |
| Reference chains of depth ≥ 3 | 41 | 39 | **35** |
| Undefined terms used more than once | 40 | 39 | **32** |

The counting rule reproduces the old V1 report exactly on the old 133-spec
file (93 / 57 / 49 / 48 / 41 / 40), so the moves are the population, not the
rule.

### By insurer (110)

| Insurer | Policies | Mean clarity | Coverage scored | Mean coverage |
|---|---|---|---|---|
| Star Health | 32 | 79.0 | 11 | 65.9 |
| Aditya Birla Health | 15 | 67.5 | 0 | — |
| Care Health | 30 | 67.0 | 13 | 63.9 |
| Niva Bupa | 31 | 62.6 | 7 | 39.1 |
| Oriental | 1 | 57.6 | 1 | 80.0 |
| ManipalCigna | 1 | 54.0 | 0 | — |

(Old, 133: Star 41 / 78.1, Aditya Birla 15 / 67.5, Care 40 / 67.4, Niva Bupa 32
/ 62.9, ManipalCigna 1 / 54.0, Oriental 4 / 53.0.) Oriental and ManipalCigna are
one document each in the 110, so their rows say nothing about the insurer.

## 3. Other coverage figures, on the 110

| Figure | Old | **110 now** | Source |
|---|---|---|---|
| Parsed / executable / informative | 133 / 133 / 107 (V1-1, 15 Nov); 130 / 130 / 107 since 16 Nov | **110 / 110 / 96** of 130 parsed | `results/v1_step1_parse.json` + product lines |
| Fill: waiting periods | 69% of 133 | **86 (78.2%)** | same |
| Fill: room cap | 26% | **32 (29.1%)** | same |
| Fill: co-pay (a rate or a stated "no co-pay") | 25% | **30 (27.3%)** | same |
| Fill: ICU cap | 13% | **15 (13.6%)** | same |
| Fill: proportionate deduction | 8% | **9 (8.2%)** | same |
| Fill: sub-limits | 5% | **5 (4.5%)** | same |
| Fill: deductible | 2% | **2 (1.8%)** | same |
| Fill: exempt heads | 1% | **0 (0%)** | same |
| W4: standard portability clause | 69 / 133 | **68 / 110**; window stated in 67: 44 say 30–60 days before renewal, 23 say 45–60 days (20 before renewal, 3 before premium due date) | `data/policy_specs/portability_terms.json` (not rebuilt; counted on the 110) |

The 130-spec fill rates today: waiting periods 92 (70.8%), room cap 35
(26.9%), co-pay 30 (23.1%), ICU 17 (13.1%), proportionate deduction 11 (8.5%),
sub-limits 7 (5.4%), deductible 3 (2.3%), exempt heads 1 (0.8%).

**Not restated here** (they count something other than V1 coverage, and their
owners should decide): A3 term flags' market population
(`bima.terms.market.load_population`, "123 in-patient", filtered by file name);
B6's "14,730 clauses from 133 documents" (N-B6-1); R6 (already reports hosp21).

## 4. Care Heart co-pay (Track A's NEEDS-B)

Care Heart's wording (p. 10, Specific Conditions B.1-2) says the co-payment is
"as specified in the Policy Schedule" and the 10% is the yearly **increase**
after the eldest insured turns 71. The parser read `co_pay = 10%, always`.
Fix (`0dbd968`): a co-pay percentage that the wording states as an increase or
an additional co-payment ("will increase by", "additional", "over & above") is
not the rate on every claim; the field is absent with that reason, and the
reason says when the rate is on the schedule. Three tests.

Re-parse of all 130 and a field-by-field diff against the specs before the
branch: **only `co_pay` changed, in 9 specs**. 3 values: Care Heart, Care
(`7377ec73b8a13a54`: 10% only on the global cover outside India) and ReAssure
3.0 (`e33a168ae932ad5b`: 10% only on late intimation), each from "10%,
always" to absent. 6 specs that were already absent only change their reason.
The eligibility commits add 8 new fields and change no existing field (same
diff, new fields ignored). Engine effect: Care Heart's coverage 64.5 → 71.6;
the assistant's scenario fixture on Care Heart now pays ₹2,20,000 of ₹2,32,000
(was ₹1,98,000).

Still read as "always" and probably wrong (not fixed, outside this task; for
the parking lot): Care Supreme (`0ee0258712855b18`, 10% only when treatment is
taken without consulting the insurer's empanelled doctor, the "If" is outside
the 120-character window), Aspire (`ecb9091c62ef48f5`, `e970f2d6593535b5`:
10/15/25% only for a room above the eligible category) and Senior First
(`cb42f5537482f39d`: "default 50% which You can modify" at inception).

*Checked 28 Nov (lead/product, `reports/LEAD_product.md` section 4):* Care Supreme
and both Aspire wordings fixed (co-pay now absent with the reason); Senior First's 50%
is the product's stated default and stays. The co-pay fill on the 110 is now 27
(24.5%), informative 95 (HEADLINE V1-1c, V1-5c); the figures in section 3 are as of
this report.

## 5. Limitations

- The 110 is an agent's judgment (Track B, 18 Nov), not a person's.
- Scores still assume a ₹5 lakh sum insured; the coverage score still mostly
  compares room caps (11 distinct values on 32 policies).
- The porting terms file was not rebuilt; its counts were taken on the 110
  from the existing file.
