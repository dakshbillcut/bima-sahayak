# B7: which bill reader should the product use? (16 Nov 2026)

Design, arms, prompt and primary test were fixed before any paid call
(`reports/B7_design.md` and its two amendments). 200 synthetic bills, each
as a clean, a scanned and a poor image (600 readings per arm; Sonnet 5.5 read
the 200 poor images only, by the amendment's rule). Scoring against letters
v2. Results: `results/b7_readers_v2.json` (`python scripts/run_b7_readers.py
--summarise --letters v2`). Spend: **$2.90 of the $6 `B7_readers` cap**.

## Results

| Arm | Bills with every line found, clean / scan / poor | Payable exact, clean / scan / poor | Wrongful deductions: precision / recall | Cost per bill | Median seconds |
|---|---|---|---|---|---|
| Ceiling: true lines | 200 | 200 | 1.00 / 0.65 | — | — |
| Ceiling: true lines, heads from the classifier | 200 | 194 | 0.94 / 0.65 | — | — |
| `ocr_rules` (free, offline; what A4 ships) | 177 / 160 / 129 | 71 / 52 / 81 | 0.74 / 0.50 | $0 | 15.3 (CPU) |
| `ocr_llm_haiku55` | 183 / 168 / 162 | 159 / 74 / 117 | 0.78 / 0.55 | $0.00036 | 2.5 |
| `ocr_llm_flashlite` | 173 / 164 / 155 | 155 / 72 / 118 | 0.77 / 0.55 | $0.00041 | 0.8 |
| `vision_haiku55` | 188 / 188 / 147 | 162 / 163 / 137 | 0.81 / 0.62 | $0.00054 | 2.5 |
| **`vision_flashlite`** | 171 / 182 / 166 | **163 / 162 / 146** | **0.86 / 0.62** | **$0.00029** | 2.6 |
| `vision_sonnet55` (poor only) | — / — / **189** | — / — / **161** | 0.94 / 0.64 | $0.0097 | 2.5 |

Precision and recall pool all readings of an arm (three images per bill), so
their intervals in the JSON are approximate; the by-quality figures, which
are independent by bill, are in the JSON too. Recall is capped at 0.65 by the
audit itself: with perfect reading it marks "consumables excluded" deductions
unclear when the insurer names no items.

## The pre-registered primary test

Poor images, bills with every line found, `ocr_rules` against each LLM arm,
paired by bill (McNemar), Benjamini-Hochberg across the five arms:

| Arm | `ocr_rules` / arm (of 200) | Only `ocr_rules` / only arm | p (BH) |
|---|---|---|---|
| `ocr_llm_haiku55` | 129 / 162 | 2 / 35 | 3.6e-07 |
| `ocr_llm_flashlite` | 129 / 155 | 11 / 37 | 3.9e-04 |
| `vision_haiku55` | 129 / 147 | 27 / 45 | 0.045 |
| `vision_flashlite` | 129 / 166 | 15 / 52 | 1.8e-05 |
| `vision_sonnet55` | 129 / 189 | 0 / 60 | 1.3e-13 |

All five are better than the free reader after correction. On payable exact
(secondary, same test) every arm is better too (BH p ≤ 5e-09). The design's
"keep the free reader" rule needed `ocr_rules` within 0.05 of the best arm on
**both** poor-image recall and payable exact: it is within 0.05 on line
recall (0.974 against 0.995) but 0.40 behind on payable exact (0.41 against
0.81), so the rule does not apply.

## With and without the ambulance-rule-ambiguous cases (owner decision, 27 Nov 2026)

The engine now applies IRDAI List I item 67 (road ambulance payable only as the policy's own capped
benefit; lead prompt L8(b), `reports/A0b_engine_rules.md`). Today's engine would pay **27 of the 200**
B7 cases differently from the reference the letters were built on. The keys stay frozen; those 27
cases are flagged as an "ambulance-rule ambiguity" (`results/engine_rule_impact.json`,
`ambulance_rule_ambiguous`). Offline re-scoring of the stored readings, no call made:
`python scripts/rescore_b7_excluding.py` → `results/b7_readers_v2_excl_ambulance.json`. It scores with
the earlier engine's ambulance behaviour (each synthetic policy given an unlimited ambulance benefit),
and its all-200 figures **reproduce the table above exactly** for every arm (checked field by field in
the output). Excluding the 27 leaves 173 bills (519 readings an arm).

| Arm | All lines found, clean / scan / poor: all 200 → excl. (n 173) | Payable exact, clean / scan / poor: all 200 → excl. | Wrongful deductions P / R: all → excl. |
|---|---|---|---|
| Ceiling: true lines | 200 → 173 | 200 → 173 | 1.00 / 0.65 → 1.00 / 0.67 |
| Ceiling: true lines, heads from the classifier | 200 → 173 | 194 → 167 | 0.94 / 0.65 → 0.93 / 0.67 |
| `ocr_rules` | 177 / 160 / 129 → 151 / 138 / 112 | 71 / 52 / 81 → 67 / 50 / 73 | 0.74 / 0.50 → 0.73 / 0.52 |
| `ocr_llm_haiku55` | 183 / 168 / 162 → 157 / 144 / 138 | 159 / 74 / 117 → 138 / 70 / 103 | 0.78 / 0.55 → 0.78 / 0.57 |
| `ocr_llm_flashlite` | 173 / 164 / 155 → 148 / 140 / 132 | 155 / 72 / 118 → 134 / 68 / 104 | 0.77 / 0.55 → 0.77 / 0.57 |
| `vision_haiku55` | 188 / 188 / 147 → 163 / 163 / 129 | 162 / 163 / 137 → 140 / 141 / 121 | 0.81 / 0.62 → 0.80 / 0.63 |
| `vision_flashlite` | 171 / 182 / 166 → 146 / 156 / 145 | 163 / 162 / 146 → 140 / 139 / 129 | 0.86 / 0.62 → 0.84 / 0.63 |
| `vision_sonnet55` | 189 → 163 | 161 → 139 | 0.94 / 0.64 → 0.93 / 0.65 |

Primary test without the 27 (poor images, McNemar paired by bill, BH across the five arms):

| Arm | `ocr_rules` / arm (of 173) | Only `ocr_rules` / only arm | p (BH) | Payable exact p (BH) |
|---|---|---|---|---|
| `ocr_llm_haiku55` | 112 / 138 | 2 / 28 | 1.3e-05 | 1.2e-07 |
| `ocr_llm_flashlite` | 112 / 132 | 10 / 30 | 0.0033 | 8.9e-08 |
| `vision_haiku55` | 112 / 129 | 21 / 38 | 0.037 | 5.6e-10 |
| `vision_flashlite` | 112 / 145 | 11 / 44 | 2.7e-05 | 1.6e-11 |
| `vision_sonnet55` | 112 / 163 | 0 / 51 | 1.3e-11 | 6.2e-15 |

Every conclusion above stands without the 27: all five arms still beat `ocr_rules` after correction
on both tests, `vision_flashlite` keeps the best payable exact of the full arms (408 of 519) and
precision falls by at most 0.02 for any arm. Caution: running `--summarise` on today's engine
without the frozen-key setting would change the reference for these 27 cases and move the table
above; re-score with `scripts/rescore_b7_excluding.py` until the keys are re-made.

## Why the OCR arms lose money on scans

On scanned images every OCR-based arm finds nearly all lines (160–168 of 200)
but gets the payable right on only 52–74. The cause is not missing or extra
lines (0.17 spurious lines a bill; 195 of 200 reconcile). It is spacing: the
OCR joins words on scans ("CBCwithESR", "Oxygenmaskadult",
"Roomcharges-SinglePrivate ACRoom(day1)"), and the shared head classifier
(`bima.bills.lines.classify_head`, Track A's) then finds no keyword and files
the line as "other": 260 investigation lines, 99 consumables and 95 room
lines on scans. Head accuracy for OCR arms is 0.98 on clean images and
0.87–0.90 on scans; for vision arms it is 0.99 on all three. The OCR-then-LLM
arms copy the OCR's joined words, so the LLM does not repair them. A
classifier that also matches the text with spaces removed would likely close
most of this gap for the free reader; that is Track A's module, so it is a
`NEEDS-A`, not changed here.

## Recommendation to Track A

* **Default reader: Gemini 2.5 Flash-Lite on the image** (`vision_flashlite`):
  the best payable-exact of the full arms (471 of 600), the best precision on
  wrongful deductions (0.86), the cheapest per bill ($0.00029), about 2.6 s.
* **Keep `ocr_rules` as the offline fallback**, and fix the classifier's
  spacing sensitivity (above): it costs nothing and runs without a network.
* **Sonnet 5.5 on poor images only** is the most accurate reader measured
  (189/200 all lines, 161/200 payable on poor images) at about 33 times
  Flash-Lite's cost; worth it only as a second pass when the first reading
  does not reconcile.
* A vision reader sends the bill image to an outside model. For real users
  that needs consent and the provider's data terms; all bills here are
  synthetic.

## Limits

Synthetic bills from one generator and one layout family; one run per arm
(temperature 0 for Flash-Lite; Haiku and Sonnet at default); latency from
batch calls for Claude arms is per request inside a batch, not a user's wait;
the OCR arm ran on this lab PC's CPU.

## Addendum, 27 Nov 2026: re-scored after the word-join fixes (lead, branch `lead/claims`)

The recommendation was carried out: Flash-Lite on the image is A4's default
reader, with OCR + rules as the offline fallback (`reports/A4_claim_understander.md`
5.5). The `classify_head` fix suggested above was made, and B7's stored
readings were re-scored with today's code (`scripts/rescore_b7_heads.py`; no
image re-read, no spend). **This is post hoc**: the fixes were written from
B7's failure examples, so the gains show the fixes work on the failures they
were written for, not how they do on new bills.

**The diagnosis above was incomplete.** Fixing heads alone raised OCR head
accuracy on scans from 0.871 to 0.984 and moved payable exact by 2 bills of
600 (`results/b7_rescore_after_wordjoin.json`). Two other word-join faults
cost the money: glued IRDAI item names ("Oxygenmaskadult") escaped the
non-payable matcher, so 291 non-payable lines on scans were paid; and the
total printed as "GROSSTOTAL" (544 of 600 OCR readings) was read as one more
charge, doubling the bill. Both are fixed (the matcher's fallback is opt-in
and used by the claim audit only).

Payable exact of 600 (clean / scan / poor), current code at each step:

| Arm | B7 (16 Nov) | + heads | + IRDAI matcher | + glued totals |
|---|---|---|---|---|
| `ocr_rules` | 204 (71/52/81) | 206 | 235 | **444 (157/157/130)** |
| `ocr_llm_haiku55` | 350 | 352 | 476 | 476 (163/159/154) |
| `ocr_llm_flashlite` | 345 | 347 | 472 | 472 (159/158/155) |
| `vision_haiku55` | 462 | 462 | 462 | 462 |
| `vision_flashlite` | 471 | 471 | 471 | **471 (163/162/146)** |
| `vision_sonnet55` (poor only) | 161/200 | 161 | 161 | 161 |

Files: `results/b7_rescore_before_wordjoin.json` (reproduces the table above
exactly), `..._after_wordjoin.json`, `..._after_wordjoin_matcher.json`,
`..._after_wordjoin_all.json`. Wilson 95% for `ocr_rules` now: clean and scan
0.785 [0.72, 0.84], poor 0.65 [0.58, 0.71]; `vision_flashlite` clean 0.815
[0.76, 0.86], scan 0.81 [0.75, 0.86], poor 0.73 [0.66, 0.79].
Wrongful-deduction precision, pooled: `ocr_rules` 0.66 (was 0.74),
`vision_flashlite` 0.86 (unchanged), OCR-then-LLM arms 0.81–0.82.

**What it means for the recommendation.** On payable exact the OCR-then-LLM
arms now tie with Flash-Lite on the image (476 and 472 against 471), and the
free reader is 27 bills behind. The design's "keep the free reader" rule
still does not apply (poor images: 0.65 against 0.73). Flash-Lite on the
image stays the default: it needs no OCR engine (the laptop demo has none),
takes 2.6 s against about 15 s of CPU OCR plus a call, and has the best
precision on wrongful deductions. No arm was re-run, and none of this is a
fresh test.

## Addendum, 28 Nov 2026: line-item and wrongful-deduction F1 (branch `lead/f1`)

From the stored readings only (`runs/b7/`, every file matching
`runs/b7/SHA256SUMS`); no reading repeated, $0. Every bill is synthetic.
F1 is computed from counts (`bima.eval.f1`), with a 95% bootstrap over bills
(1,000 resamples; the three qualities of one bill resample together).

**Line items.** A read line matches a true line when the head is the same and
the amounts differ by at most Rs 1, one to one (the largest such matching per
bill). TP = matched lines, FP = read lines left over, FN = true lines left
over; micro over all lines of the 600 readings (200 for Sonnet).
"Strict" applies the owner's rule to every line. Under it even the true lines
score 0.956 (`truth_classified`: the generator files most non-payable items
as "other" where the classifier names a head), so the table also gives the
rule with heads compared on payable lines only, as B7's head accuracy is.
"Stored" uses the heads B7 recorded, "current" today's word-join code (post hoc).

| Arm | Payable exact, stored / current | Line F1 strict, stored | Line F1 strict, current | Line F1 payable heads, current (P, R) |
|---|---|---|---|---|
| `truth_classified` (ceiling) | 194/200 | 0.956 [0.951, 0.961] | same | 1.000 |
| `ocr_rules` | 204 / 444 | 0.887 [0.878, 0.896] | 0.940 [0.935, 0.945] | 0.979 [0.976, 0.983] (0.980, 0.979) |
| `ocr_llm_haiku55` | 350 / 476 | 0.919 [0.913, 0.925] | 0.946 [0.941, 0.951] | 0.986 [0.983, 0.989] (0.987, 0.985) |
| `ocr_llm_flashlite` | 345 / 472 | 0.918 [0.912, 0.924] | 0.946 [0.941, 0.951] | 0.985 [0.983, 0.988] (0.986, 0.984) |
| `vision_haiku55` | 462 / 462 | 0.936 [0.928, 0.943] | same | 0.978 [0.973, 0.983] (0.979, 0.977) |
| `vision_flashlite` | 471 / 471 | 0.942 [0.935, 0.949] | same | 0.984 [0.980, 0.989] (0.985, 0.984) |
| `vision_sonnet55` (poor only) | 161/200 / 161/200 | 0.951 [0.945, 0.957] | same | 0.992 [0.989, 0.995] (0.992, 0.992) |

Counts (TP, FP, FN), strict, current: `ocr_rules` 14,515 / 912 / 941;
`vision_flashlite` 14,554 / 877 / 902. On payable heads, current:
`ocr_rules` 15,123 / 304 / 333; `vision_flashlite` 15,202 / 229 / 254. Per
quality, payable heads, current: `ocr_rules` clean 0.987, scan 0.985, poor
0.966; `vision_flashlite` 0.991 / 0.992 / 0.970. Macro over the 11 heads with
positives (strict, current): `ocr_rules` 0.936, `vision_flashlite` 0.927; the
`procedure` head has no true line and stays out. Line F1 and payable exact do
not rank the arms the same way: one wrong line can move the payout, and a
missed non-payable line moves nothing.

**Wrongful deductions, end to end** (letters v2; TP = a wrongful deduction
called "not supported"):

| Arm | Stored: TP / FP / FN, F1 | Current: TP / FP / FN, F1 |
|---|---|---|
| `ocr_rules` | 104 / 37 / 103, 0.598 [0.496, 0.694] | 114 / 59 / 93, 0.600 [0.510, 0.693] |
| `ocr_llm_haiku55` | 113 / 31 / 94, 0.644 [0.557, 0.726] | 114 / 25 / 93, 0.659 [0.571, 0.740] |
| `ocr_llm_flashlite` | 113 / 33 / 94, 0.640 [0.552, 0.724] | 114 / 27 / 93, 0.655 [0.566, 0.741] |
| `vision_haiku55` | 128 / 31 / 79, 0.700 [0.616, 0.772] | same |
| `vision_flashlite` | 128 / 21 / 77, **0.723 [0.635, 0.801]** | same |
| `vision_sonnet55` (poor only) | 44 / 3 / 25, 0.759 [0.681, 0.826] | same |

These counts equal `results/b7_readers_v2.json` (stored) and
`results/b7_rescore_after_wordjoin_all.json` (current) for every arm, but only
on the code they were made with: they were re-run on the tree of `8a87c21`.
**On today's code the same readings give the same TP and FN but more false
flags** (for example `vision_flashlite` FP 78, not 21; even the true lines
give 20 false flags, mostly co-pay), because letters v2 were priced by the
16 Nov engine and the engine has changed since (L8(b) ambulance and later;
HEADLINE E4 lists 27 B7 keys the ambulance rule changes). That run is kept
apart in `results/b7_wrongful_f1_today.json` and is not a result. Letters v2
need re-pricing before any new end-to-end B7 score.

Files: `results/b7_line_f1.json`, `results/b7_wrongful_f1.json`;
`python scripts/score_f1.py b7` and `b7wrongful` (procedure for the `8a87c21`
tree in the script).

## Addendum, 28 Nov 2026: the medical match of waiting periods and sub-limits (owner decision)

Owner: "Match the waiting-period disease list (and sub-limits) medically, using a fixed, cited
synonym table, no LLM." The engine now applies a sub-limit named "calculus" to a diagnosis of
Cholelithiasis (ICD-10 K80; `src/bima/engine/disease_synonyms.py`). Re-scored offline from the
stored readings (`runs/b7/`, every file matching `runs/b7/SHA256SUMS`), $0, with frozen ambulance
semantics so that only the match changes: `python scripts/rescore_b7_medical.py` →
`results/b7_rescore_medical.json`. Every bill and letter is synthetic.

In B7 the engine sits on both sides (reference = engine on the true lines; reader = engine on the
lines read), and no reader saw a policy sheet, so there is no "followed its sheet" caveat here.
**v1 (keyword, superseded)** reproduces `results/b7_rescore_after_wordjoin_all.json` exactly, stored
and current heads, payable exact and wrongful TP / FP / FN. **v2_wait moves nothing** (no B7 claim
has gallstones inside a waiting period). **v2_both**: 7 of 200 keys move, all by a calculus
sub-limit (`data/benchmarks/b7/keys_v2.json`).

| Arm | Payable exact, current heads: v1 → v2_both | Stored heads | Wrongful-deduction F1, current: v1 → v2_both (TP / FP / FN) |
|---|---|---|---|
| OCR + rules | 444 → 448 | 232 → 242 | 0.600 → 0.595 (114 / 59 → 62 / 93) |
| OCR + Haiku 5.5 | 476 → 479 | 469 → 472 | 0.659 → 0.653 (114 / 25 → 28 / 93) |
| OCR + Flash-Lite | 472 → 475 | 465 → 468 | 0.655 → 0.650 (114 / 27 → 30 / 93) |
| Haiku 5.5 vision | 462 → 466 | 462 → 466 | 0.700 → 0.694 (128 / 31 → 34 / 79) |
| Flash-Lite vision | 471 → 474 | 471 → 474 | 0.723 → 0.717 (128 / 21 → 24 / 77) |
| Sonnet 5.5 vision (poor, of 200) | 161 → 162 | 161 → 162 | 0.759 → 0.752 (44 / 3 → 4 / 25) |

No reading that was exact becomes wrong; most of the gain is one case (`B7-20261120-00034`) whose
sub-limit caps it at 0.00, so any reading of it is exact. The wrongful-deduction F1 falls a little
for every arm alike (+3 false flags), because letters v2 were priced by the keyword engine: 7 of
200 letters now disagree with the reference. They are not re-priced here; re-price letters v2 before
any new end-to-end B7 score (already noted in the 28 Nov F1 addendum). The recommendation is
unchanged.
