# Review response AREG: the June 2020 circular (D2, D3, clause 7)

*Decided 28 Nov 2026 (owner):* clause 7 is not applied to policies whose record is silent on ICU; the warning stays. The owner decision listed below as open is closed.

Agent AREG, branch `lead/areg` (from `b5de90f`), 28 Nov 2026. Cost: USD 0 (no API call; nothing
fetched from irdai.gov.in). Supersedes the D2 and D3 parts of `reports/review/RD.md` and paper edits
P34 (D2 sentences only) and P49 of `reports/REPORT_REVIEW_RESPONSE.md`. Number format in the NEW
paper text: Indian grouping and "Rs" (owner, 28 Nov).

**Source.** `data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf`,
2 pages, 665,134 bytes, SHA-256 `8b786b22ae9d0526a66a8748bb169240ad4eaf1dd6d7dd9279c146e0bbe938ec`
(verified). Read in full, from the text layer and the rendered pages. Ref. IRDAI/HLT/REG/CIR/151/06/2020,
11 June 2020, "Modified Guidelines on Product filing in Health Insurance Business- Norms on
Proportionate Deductions", to the CEOs of all general and standalone health insurers, signed by the
General Manager (Health). Clauses 1 and 2 add the norms to clause (4) of Chapter II of the 2016
product-filing guidelines. Verbatim (quote marks as printed; every quote checked against the text
layer, `results/review_areg.json` → `circular`, 7 / 7 found on the page given):

* **Clause 4, page 1:** "The following expenses are not allowed to be part of the definition of 'associate medical expenses'. a. Cost of pharmacy and consumables; b. Cost of implants and medical devices c. Cost of diagnostics"
* **Clause 5, page 1:** "Insurers shall not recover any expenses towards proportionate deductions other than the defined 'associate medical expenses' while processing claims."
* **Clause 6, page 1:** "Insurers shall ensure that proportionate deductions are not applied in respect of the hospitals which do not follow differential billing or for those expenses in respect of which differential billing is not adopted based on the room category. This shall be clearly specified in the policy terms and conditions."
* **Clause 7, page 1:** "Insurers are not permitted to apply proportionate deduction for 'ICU charges' as different categories of ICU are not there."
* **Clause 8, page 2:** "The provisions of these guidelines shall be applicable to the Health Insurance products filed as per Guidelines on Product Filing in Health Insurance Business on or after 01st October, 2020. All policy contracts of the existing health insurance products that are not in compliance with these guidelines shall be modified as and when they are due for renewal from 01st April, 2021 onwards."

Clauses 3 and 9 are in `docs/REGULATORY_FINDINGS.md` §5a. Status: listed as superseded in the Health
Master Circular 2024 (Annexure-6, item 19); the 2024 body we hold does not restate it (RD). The IRDAI
(Insurance Products) Regulations, 2024 and the English annexure of the Health MC 2024: **not
checked (not supplied)**.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| D2 | DEFEND + CHANGE (code, wording) | Examiner: "apply the regulatory default in the engine or defend the warning". **Defended, with the warning made concrete; the parser gap closed.** Engine default unchanged (pharmacy, consumables, implants, ambulance), because the circular is listed as superseded in 2024, the 2024 body held does not restate it, and the 2020 standard product spares medicines only; clause 8 limits it to products filed from 1 Oct 2020 and renewals from 1 Apr 2021. The default-heads warning now quotes clause 4 with its page, gives the payable as applied and with diagnostics spared as well, and states clause 8 and the superseded listing. **Parser:** a wording that carries the 2020 definition ("'Associated Medical Expenses' does not include cost of pharmacy and consumables, cost of implants and medical devices and cost of diagnostics", or the circular's own "shall not be part of ...: a. ... b. ... c. ...") now gives its spared heads with page and quote: **20 of 130 documents, 18 of the 110 standalone products**, all four clause 4 heads in all 20, quotes on their page 20 / 20. RD's "30 of the 110" is corrected to **25 of 110** (definition read, ICU carve-out or differential-billing clause); RD's regex also matched 4 inclusive definitions (3 Niva Bupa, Aditya Birla Diamond, which list diagnostics among the scaled heads) and Oriental OSSSP (spares the four heads in other words; not read, a remaining gap). No B3/B7 key moves (synthetic specs, which all state their spared heads). | `src/bima/engine/claims.py` (`IRDAI_151_*`, step 4), `src/bima/parsing/wording_spec.py` (`associated_expenses_spared`); `tests/test_proportionate_norms_151.py`; `results/review_areg.json` → `wordings`, `clause_4_default_heads`; commits 06bfd93, 820c5ef, 8c82b1c | Done |
| D3 | CHANGE | The differential-billing warning now quotes IRDAI's clause 6 with its page, then the wordings that carry it (Oriental ART & Surrogacy Policy, clause 5.13, p. 16), then clause 8 and the superseded listing. The paper cites the clause (P49 below). RD's input `hospital_differential_billing` unchanged: demo claim Rs 1,48,275 (yes / unknown), Rs 2,12,850 (no). | `engine.DIFFERENTIAL_BILLING_NORM`; `test_the_differential_billing_warning_cites_irdai_clause_6`; `tests/test_engine_differential_billing.py` (unchanged, passes) | Done |
| D2-ICU (clause 7; new) | RUN + CHANGE (code) | **Does any path apply proportionate deduction to ICU charges?** The ICU charge itself: **no**, in the engine, gate v1 and gate v2 (ICU head excluded from the scaled base; test `test_the_icu_charge_itself_is_never_scaled`). An ICU stay above the ICU cap: **yes**, it scales the associated heads, because the engine uses the ICU cap as the stay's room cap. That is what the 2020 standard product says ("Room/ICU/ICCU", Standardization MC 2020, p. 121) and what every B3/B7 sheet tells the models ("the ICU limit applies"), but clause 7 forbids it for the products it covers. Fix, versioned: new field `room_rent.proportionate_deduction_on_icu_stay`, False where the wording carries clause 7 ("Proportionate deductions are not applicable for ICU charges"; parser: 5 of 130 documents, 4 of the 110); then neither the engine nor gate v2 applies the deduction to an ICU stay. Record silent: deduction kept, warning quotes clause 7 with page and gives the payable as applied and without it (or says a later stage absorbs it). No stored key moves. Sensitivity if clause 7 were the default: **B3 test 16 / 300 keys higher** (Rs 4,175 to Rs 1,00,009), dev 6 / 60, hard 8 / 100, B7 12 / 200; identical in v1, v2_wait, v2_both. ICU worked example (`icu_high_value`): Rs 4,27,500 either way (the sum-insured cap absorbs the Rs 26,818.16). | `tests/test_proportionate_norms_151.py` (17 tests); `src/bima/eval/gate.py` (`_proportionate_v2`); `results/review_areg.json` → `icu_clause_7`, `demo_icu_high_value` | Done (default unchanged; owner decision listed in Blocked) |
| D5 | — | Not touched. | — | — |

### What moved (none silently)

| What | Old | New | Why | File |
|---|---|---|---|---|
| B3 / B7 keys, all readings | — | unchanged (60/60, 300/300, 100/100, 200/200 reproduced) | engine defaults unchanged | `results/review_areg.json` |
| Standard basket payouts (200 claims x 130 specs) | — | 85 of 26,000 pairs, 2 specs (Oriental ART, Star Net Plus) | re-parse | `results/spec_change_areg_28nov.json` |
| A3 market flags on the 110 (N-A3T-1) | 16 of 110, 24 flags [0.092, 0.223] | **18 of 110, 26 flags [0.106, 0.244]** | 7 of the 9 standalone policies with a proportionate clause now state spared heads, so "proportionate deduction on every head" now flags the 2 that do not (ReAssure 2.0, Star Accident Care). On the 123: 18 → 20, 27 → 29 flags | `results/a3_market_flags_110.json` |
| V1 fill rate, exempt heads (V1-5c) | 0% of 110 (0); 0.8% of 130 | **16.4% of 110 (18); 15.4% of 130 (20)**; ICU carve-out 4 / 110 (new field). Informative 106 / 95 unchanged | re-parse | `results/v1_step1_parse.json` |
| A4/A5 demo claim (Star Net Plus) | policy should pay Rs 1,38,400; owed Rs 20,140; proportionate not supported Rs 4,000 | **Rs 1,40,000; Rs 21,740; Rs 5,600** | the wording's own definition spares the Rs 8,000 lab line (p. 3) | `tests/test_demo_claim.py`, `tests/test_demo_appeal.py` (fixed in their own commit a3d7e31), `DEMO_SCRIPT.md`, `web/fixtures/` |
| Oriental ART & Surrogacy spec | exempt heads "doctor, icu" (misread of the ICU sentence) | pharmacy, consumables, implant, investigation; ICU carve-out | definition preferred to the cue near the clause | spec `8bb4bb302e23536c` |
| R6 parser F1 on exempt heads (N-R6-8b, N-R6-10) | 0 / 0 / 14 | **not recomputed** (`results/r6_compare.json` holds the old parser values) | — | — |

## Paper edits

**D2, clause 7 · report page 13, Section 5.3, paragraph after Table 5.2 (supersedes the D2 sentences of P34 only; the D1 order sentences and the X13 and E27 sentences of P34 stay as merged)**
OLD (in P34's NEW text): When a policy record does not list the heads that a proportionate deduction spares, the engine spares pharmacy, consumables, implants and ambulance, and warns. IRDAI's June 2020 norm, as policy wordings reproduce it, also spared diagnostics, but it is listed as superseded in the 2024 Master Circular, the 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only.
NEW: When a policy record does not list the heads that a proportionate deduction spares, the engine spares pharmacy, consumables, implants and ambulance, and warns. The warning quotes IRDAI's June 2020 norm, under which pharmacy and consumables, implants and medical devices, and diagnostics may not be part of the associated medical expenses (clause 4, p. 1 [29]), and states what the claim would pay with diagnostics spared as well. The norm covers products filed from 1 October 2020 and renewals from 1 April 2021 (clause 8, p. 2). We keep the default because the 2024 Master Circular lists the norm as superseded, the 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only. Where a policy wording carries the 2020 definition, the parser reads the spared heads from it (20 of the 130 parsed documents, 18 of the 110 standalone products). The norm also forbids a proportionate deduction for ICU charges (clause 7, p. 1). The engine never scales the ICU charge itself. For an ICU stay above the ICU limit it scales the other associated charges, as the 2020 standard product does, unless the wording says that proportionate deduction does not apply to ICU charges (5 documents); it then warns and states the amount without the deduction.

**D2, clause 7 · report page 13, Table 5.2, row 4 (new edit)**
OLD (table cell): Scales associated charges by the ratio of entitled to charged room rent, except exempt heads; warns when the policy does not name them
NEW (table cell): Scales associated charges by the ratio of entitled to charged room rent, except exempt heads and the ICU charge; warns, citing IRDAI's 2020 norm, when the policy does not name the exempt heads or is silent on ICU stays

**D3 · report page 15, Section 7.1 (supersedes P49)**
OLD: In the eligible room the same policy pays Rs. 2,12,850 (Figure 7.2).
NEW: In the eligible room, with every other charge unchanged, the same policy pays Rs 2,12,850 (Figure 7.2). The Rs 71,750 assumes that the hospital bills associated services by room category. IRDAI's June 2020 norm does not allow a proportionate deduction where the hospital does not follow such differential billing (clause 6, p. 1 [29]), and 17 of the 110 standalone products repeat this in their own wording. The engine takes the hospital's practice as an input (yes, no or unknown; unknown keeps the deduction and states the amount at stake), and with "no" the worked example claim pays Rs 2,12,850. The gate's interval, Rs 1,48,274.50 to Rs 2,12,850.50, covers both answers.

**Clause 7 · report page 21, Section 9, Limitation 3 (adds one sentence to P84's NEW item 3)**
OLD (end of P84's NEW item 3): so with such a cover it under-pays by the value of those lines.
NEW: so with such a cover it under-pays by the value of those lines. When a policy record is silent on ICU stays, the engine scales the associated charges of an ICU stay above the ICU limit, which IRDAI's 2020 norm does not permit for the products it covers; under that norm 16 of the 300 test reference answers would be higher.

**D2, D3 · References (new entry after P91's [28])**
NEW: [29] Insurance Regulatory and Development Authority of India: Modified Guidelines on Product Filing in Health Insurance Business: Norms on Proportionate Deductions, Ref. IRDAI/HLT/REG/CIR/151/06/2020, 11 June 2020.

## New evidence

| Result | Path | Provenance | Cost |
|---|---|---|---|
| Circular quotes and pages; clause 7 and clause 4 sensitivity on B3/B7 (3 readings); the 130 re-parsed wordings (20 with spared heads, 5 with the ICU carve-out, quotes on page 20 / 20); ICU worked example | `results/review_areg.json` | `scripts/review_areg_evidence.py`, no seed (deterministic); inputs hashed in `_provenance` (circular 8b786b22, B3/B7 sets and keys_v2, spec_product_lines, v1_step1_parse, review_rd, scenarios) | 0 |
| Payout effect of the re-parse on the standard basket (200 claims, seed 11, x 130 specs) | `results/spec_change_areg_28nov.json` | `scripts/measure_spec_change.py <b5de90f specs> data/policy_specs/wordings` | 0 |
| A3 market flags after the re-parse | `results/a3_market_flags_110.json` | `scripts/a3_market_on_110.py` | 0 |
| Re-parsed specs and parse ledger | `data/policy_specs/wordings/`, `results/v1_step1_parse.json` | `scripts/parse_health_wordings.py` at 06bfd93 (diff: 20 exempt-head fields, 5 ICU fields, and the empty `cover_type` and ICU fields that every spec now serialises) | 0 |

## Viva answers

**Why does the engine not apply IRDAI's spared heads by default?** IRDAI's June 2020 circular (clause 4, p. 1) keeps pharmacy and consumables, implants and medical devices, and diagnostics out of the associated medical expenses, but only for products filed from 1 October 2020 and renewals from 1 April 2021 (clause 8, p. 2), and the 2024 Health Master Circular lists it as superseded without restating it in the body we hold. The 2020 standard product spares medicines only. So the binding text is the policy's own definition: where a wording carries the 2020 definition, the parser now reads it (20 of 130 documents, 18 of the 110), and where the record is silent the engine keeps its default and states, quoting clause 4, what the claim would pay with diagnostics spared (`results/review_areg.json`).

**Does the engine apply a proportionate deduction to ICU charges?** Never to the ICU charge itself, in the engine and both gates. An ICU stay above the ICU limit does scale the other associated charges, as the 2020 standard product's "Room/ICU/ICCU" clause says, unless the wording carries clause 7 ("Proportionate deductions are not applicable for ICU charges"; 5 documents), in which case neither the engine nor gate v2 applies it. With a silent record it warns, quoting clause 7. Had clause 7 been the default, 16 of the 300 B3 test reference answers would be higher; the keys are unchanged because the synthetic sheets state that the ICU limit applies.

**Is the Rs 71,750 in the worked example legitimate?** Only if the hospital bills associated services by room category. IRDAI's clause 6 (p. 1) forbids the deduction otherwise, and 17 of the 110 standalone products repeat it. The engine asks; with "no" the claim pays Rs 2,12,850, and the gate's interval covers both answers.

**Is the circular in force?** We cannot say from what we hold. It is listed as superseded in Annexure-6 of the 2024 Health Master Circular, and the 2024 Insurance Products Regulations and the English annexure, where it might be carried forward, were not supplied. Policy wordings that reproduce it bind their own claims either way, which is why the engine follows the wording.

## Terminology

| Old | New | Reason |
|---|---|---|
| "IRDAI's June 2020 norm, as policy wordings reproduce it" | "IRDAI's June 2020 norm (clause n, p. n [29])" | the circular is now held and cited directly |

## Records

HEADLINE_NUMBERS (add; mark N-RD-4 superseded by N-AREG-2):
- `| N-AREG-1 | IRDAI/HLT/REG/CIR/151/06/2020 (11 Jun 2020, 2 pp., SHA-256 8b786b22...e938ec) held; clauses 3-9 quoted verbatim, each found on its page (7/7); clauses 4-7 p. 1, clause 8 p. 2 | — | — | current | results/review_areg.json (circular) | python scripts/review_areg_evidence.py |`
- `| N-AREG-2 | Wordings carrying the 2020 associated-medical-expenses definition, spared heads read by the parser: 20 of 130 documents, 18 of the 110 (all four clause 4 heads; quotes on page 20/20); ICU carve-out (clause 7) 5 of 130, 4 of 110; definition, ICU carve-out or differential-billing clause: 25 of 110 (corrects N-RD-4's 30, which counted 4 inclusive definitions and Oriental OSSSP) | 130; 110 | — | current | results/review_areg.json (wordings) | as N-AREG-1 |`
- `| N-AREG-3 | Clause 7 as default (not applied): keys higher in B3 test 16/300 (Rs 4,175 to Rs 1,00,009), dev 6/60, hard 8/100, B7 12/200; ICU stays with a proportionate deduction 21/77 (test); identical in v1, v2_wait, v2_both; all stored keys reproduced | 660 | — | sensitivity | results/review_areg.json (icu_clause_7) | as N-AREG-1 |`
- `| N-AREG-4 | Re-parse of 06bfd93: 85 of 26,000 basket payouts move (2 specs); A3 market flags on the 110 16 -> 18 (24 -> 26 flags); exempt-heads fill on the 110 0% -> 16.4% (18); A4/A5 demo claim Rs 1,38,400 -> Rs 1,40,000 payable, owed Rs 20,140 -> Rs 21,740 | — | — | current | results/spec_change_areg_28nov.json; results/a3_market_flags_110.json; results/v1_step1_parse.json | scripts named in those files |`
- N-A3T-1: append "Re-parse 28 Nov (AREG, spared heads read from the wording): **18 of 110** [0.106, 0.244], 26 flags; 20 of 123, 29 flags; the 2 new flags are 'proportionate deduction on every head' (ReAssure 2.0, Star Accident Care)"; mark 16/110 superseded.
- V1-5d (supersedes V1-5c for exempt heads only): "exempt heads **16.4% (18)** of the 110, 15.4% (20) of 130; new field ICU carve-out 3.6% (4) of 110; informative unchanged (106; 95 of 110)".
- N-R6-8b / N-R6-10: add "parser values from before the 28 Nov re-parse; exempt heads not recomputed".

PAPER_FACTS: clause 4 / 6 / 7 page 1, clause 8 page 2 ([29]); 20 of 130 / 18 of 110 spared heads read; 5 documents with the ICU carve-out; 17 of 110 with the differential-billing clause (RD); 16 of 300 test answers higher under clause 7; gate interval Rs 1,48,274.50 to Rs 2,12,850.50; each citing `results/review_areg.json` or `results/review_rd.json`.

LIMITATIONS (Track A, claims engine):
- "ICU stays: with a silent policy record the engine scales the associated charges of an ICU stay above the ICU limit (as the 2020 standard product does); IRDAI 151/06/2020 clause 7 forbids this for products filed from Oct 2020. Applied where the wording carries it (5 documents); otherwise warned. Under clause 7, 16/300 B3 test keys would be higher."
- Replace RD's parser line with: "Parser: spared heads now read for the 20 documents with the 2020 definition; not read for Oriental OSSSP's 'not applicable in respect of Medicines/...' form; for 11 of the 18 standalone ones the proportionate clause itself is not found (6 Care, 5 Aditya Birla Activ One), so no proportionate deduction is applied for them; a list read from a wording is taken as complete, so ambulance is scaled under those 20."
- L9 / item 5: "The circular is now held (28 Nov). Not checked (not supplied): IRDAI (Insurance Products) Regulations 2024; Health MC 2024 English annexure."

PROGRESS: "28 Nov (AREG): June 2020 circular held and quoted (clauses 4-8, pages). Engine warnings cite clauses 4, 6, 7; ICU-stay carve-out field (engine, gate v2, parser); parser reads spared heads from 20 wordings. No B3/B7 key moved; A3 on the 110 16 -> 18; demo claim 1,38,400 -> 1,40,000. results/review_areg.json."

TASKS: "Owner: make clause 7 the engine default for silent records? (keys_v4: 16/300 test, 6/60 dev, 8/100 hard, 12/200 B7 move)." "Parser: proportionate clause not found for 6 Care and 5 Activ One wordings; OSSSP spared-heads form; R6 compare re-run for the exempt-heads field." "Optional: cite clause and page in `claims/writer.py` SOURCES and `claims/audit._diagnostics_note` (they quote the same text without page)."

REPORT_FOR_REVIEW: the D2, D3 and clause 7 rows of the response log above.

## Blocked

1. **Owner decision (strengthens the clause 7 answer most):** make clause 7 the default for policy records that are silent on ICU? It is a one-line change behind the new field, but moves 16 of 300 B3 test keys (and 6/60 dev, 8/100 hard, 12/200 B7), so it needs `keys_v4` beside v1, v2 and AV3's v3. Recommendation: no, because the synthetic sheets the models were given state that the ICU limit applies.
2. **To test "carried into 2024"** (about 10 minutes): the IRDAI (Insurance Products) Regulations, 2024 and the English annexure volume of the Health MC 2024, saved under `data/manual/irdai/regulations/` with SOURCES lines. Until then: not checked (not supplied).
3. **Merge note for the lead:** AV3 is changing the stage order in `src/bima/engine/claims.py`. AREG's engine edits are confined to the constants block after `NON_PAYABLE_SOURCE` (`IRDAI_151_*`, `DIFFERENTIAL_BILLING_NORM`, `_with_room_rule`, `_both_readings`, `_icu_rule`), one import line, and stage 4. The fixtures (`cae0fc6`) will need re-recording after the merge. The re-parse commit 8c82b1c and the demo commits a3d7e31 / 6e77766 / cae0fc6 go together; the agent re-running A3 on the 110 should use the re-parsed specs.
