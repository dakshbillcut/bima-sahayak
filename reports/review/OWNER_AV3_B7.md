# AV3 follow-up: B7 letters re-priced in the wording order (closes AV3 Blocked item 3)

Agent AV3, branch `lead/av3` (after merging `lead/integ` at `8a5dbb9`), 28 Nov 2026. Cost USD 0 (no API call).
Synthetic bills and letters.

## What was done

- `scripts/reprice_b7_letters.py` (S1) now takes the stage order and the sub-limit match: `reprice(cases,
  medical=..., sub_limit=None, order="cap_first")`. The default is cap first, the order the locked letters and
  `letters_v2_medical.json` were priced in. Before this, S1's own `main()` would have stopped under the engine's
  new default (its keyword check would miss the 4 order-moved letters).
- `scripts/reprice_b7_letters_v3.py` prices the letters with S1's procedure in the wording order with the v3
  match (waiting periods by cited disease group, sub-limits literal) into
  **`data/benchmarks/b7/letters_v2_v3.json`**. The locked files are untouched.
- Checks (the script stops if either fails): in the old modes the procedure reproduces `letters_v2.json` 200/200
  (cap first, keyword match) and `letters_v2_medical.json` 200/200 (cap first, medical match on both).
- Result: exactly the 4 order-moved letters change (`B7-20261120-00124`, `-00151`, `-00158`, `-00170`), each priced
  at its v3 key. All 200 letters are now consistent with B7's v3 reference (was 196/200).
- Every arm re-scored from `runs/b7` (`SHA256SUMS` checked), stored and current heads, in the v3 reading:
  **`results/b7_letters_v3.json`** (`write_json`, bootstrap seed 20261127). Tests first: `tests/test_b7_letters_v3.py`.

## Old (v3, cap-first letters; `results/b7_rescore_v3.json`) → new (v3, re-priced letters)

Wrongful-deduction F1 (micro, from counts TP/FP/FN; 95% bootstrap over bills), current heads:

| Arm | Old F1 (TP/FP/FN) | New F1 [95% CI] (TP/FP/FN) | Payable exact |
|---|---|---|---|
| OCR + rules | 0.583 (114/70/93) | **0.600** [0.510, 0.693] (114/59/93) | 443/600 (unchanged) |
| OCR + Haiku 5.5 | 0.637 (114/37/93) | **0.659** [0.571, 0.740] (114/25/93) | 476/600 |
| OCR + Flash-Lite | 0.633 (114/39/93) | **0.655** [0.566, 0.741] (114/27/93) | 472/600 |
| Vision Haiku 5.5 | 0.677 (128/43/79) | **0.700** [0.616, 0.772] (128/31/79) | 462/600 |
| Vision Flash-Lite | 0.701 (128/32/77) | **0.723** [0.636, 0.801] (128/21/77) | 470/600 |
| Vision Sonnet 5.5 | 0.733 (44/7/25) | **0.759** [0.681, 0.826] (44/3/25) | 161/200 |

Stored heads move the same way (e.g. OCR + rules 0.580 → 0.590, false positives 43 → 37). On every arm and in
both head modes, the new v3 F1 equals the v2_wait F1 on the locked letters exactly. The only false flags v3 had
added came from the 4 cap-first letters. Payable-exact counts do not depend on the letters and are unchanged
(N-B7-9).

## Paper

No change: no sentence in the report or in the edit set (`reports/REPORT_REVIEW_RESPONSE.md`, `OWNER_AV3.md`)
cites B7's wrongful-deduction F1. Table 7.3's bill-reading row gives payable exact only (AV3-17: Flash-Lite 470,
OCR + rules 443). The wrongful-deduction row of Table 7.3 is A4 (unchanged on v3).

## Records

HEADLINE_NUMBERS (beside N-B7-9; N-B7-9's F1 clause superseded):
- `| N-B7-10 | **B7 letters re-priced in the wording order with the v3 match** (letters_v2_v3.json; S1's procedure reproduces letters_v2 and letters_v2_medical 200/200 in the old modes): 4 letters change (00124, 00151, 00158, 00170), 200/200 consistent with the v3 reference. Wrongful F1 on v3, current heads: OCR + rules 0.600 [0.510, 0.693], OCR + Haiku 5.5 0.659, OCR + Flash-Lite 0.655, vision Haiku 5.5 0.700, vision Flash-Lite 0.723 [0.636, 0.801], vision Sonnet 5.5 0.759 [0.681, 0.826]; equal to v2_wait on every arm; payable exact as N-B7-9 | 600 images (Sonnet 200) | bootstrap over bills | current | results/b7_letters_v3.json | python scripts/reprice_b7_letters_v3.py |`
- N-B7-9: change "wrongful F1 −0.02 to −0.03 per arm, because 4 letters priced cap first ..." to "superseded by N-B7-10 (letters re-priced)". Status column "current, F1 pending re-priced letters" → "current (payable exact); F1 → N-B7-10".
- Superseded table: `| N-B7-9 wrongful F1 (v3 with cap-first letters) | N-B7-10 | letters v2 re-priced in the wording order (AV3, 28 Nov) |`
- Line 665 of the moved-numbers table ("Table 7.3 bill reading (B7) | N-B7-9, v3 payable exact; F1 pending re-priced letters"): "F1 pending re-priced letters" → "F1 N-B7-10".

LIMITATIONS item 21 → resolved:
"21. ~~B7 letters v2 were priced cap first~~ **Resolved 28 Nov (AV3):** re-priced in the wording order with the v3
match beside the locked file (`data/benchmarks/b7/letters_v2_v3.json`, N-B7-10); 200/200 consistent with the v3
reference. *(Was: 4 letters inconsistent with v3; B7's v3 wrongful-deduction F1 understated.)*"

TASKS (row "Re-price B7 letters v2 in the wording order (4 letters), then re-score B7 F1"):
`| ~~Re-price B7 letters v2 in the wording order (4 letters), then re-score B7 F1~~ | lead | Done 28 Nov (AV3; N-B7-10) |`

PROGRESS: "28 Nov (AV3): B7 letters re-priced in the wording order with the v3 match (letters_v2_v3.json; 4
letters; old modes reproduce both earlier letter files 200/200); B7 v3 F1 equals v2_wait on every arm (vision
Flash-Lite 0.723). results/b7_letters_v3.json."

## Tests

`tests/test_b7_letters_v3.py` (3), `tests/test_b7_letters_reprice.py` (S1's, still passing), plus the b3/b7 rekey,
engine stage-order, claims engine, gate, api_contract and prompts_extracted tests: all pass (exit code 0).
`ruff check .` is clean.
