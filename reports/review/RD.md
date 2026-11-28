# Review response RD: findings D1-D5 and viva question 4

Agent RD, branch `lead/rd`, 28 Nov 2026. Cost: USD 0 (no API call). Commits: `ad84ea0` (tests
first), `d812118` (test fix, own commit), `9c8c6fe` (engine, schema, API, reference table),
`fa659ed` (fixtures, API contract), `f8cd9b0` (evidence script), `572fbe0` (results), then this
report. Evidence file:
`results/review_rd.json` (script `scripts/review_rd_evidence.py`). Synthetic bills only.
Regulatory PDFs searched: all 13 in `Minor Project_DakshAmey/data/manual/irdai/regulations/`
(full text of every page, PyMuPDF). irdai.gov.in was not fetched.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| D1 | RUN + CHANGE | No source for the stage order in any IRDAI document held (13 PDFs searched); it is a modelling choice. The policy wordings themselves contradict one part of it: all 30 parsed wordings whose "progressive order" clause can be read (Care and Niva Bupa) take the deductible before deducting the claim from the sum insured, and 28 also take the co-payment first. The examiner's case on the engine as it was: **Rs 500,000** (cap, then deductible). 8 of the 130 specs (7 products) are top-ups or super top-ups, all counted among the 110 standalone hospitalisation products; none of the 20 others is one. Engine change (tests first): a spec typed `top_up` or `super_top_up` takes the deductible and co-pay before the cap, and a super top-up's deductible is aggregate over the policy year. Examiner's case on a typed spec: **Rs 700,000**. Ordinary policies keep the old order (no B3/B7 key moves: the engine still reproduces every stored key) and get a warning with the alternative figure whenever the cap binds. The 8 specs are typed in `data/reference/cover_types.csv` (page and verbatim quote each), applied when a user's schedule supplies the deductible. | `results/review_rd.json` → `d1_*`; `src/bima/engine/claims.py`; `tests/test_engine_topup.py`, `tests/test_cover_types_reference.py`; commits below | Done |
| D2 | DEFEND + CHANGE (wording) | The circular text the examiner cites (IRDAI/HLT/REG/CIR/151/06/2020, June 2020) is **not on disk**. The 2024 Health Master Circular body we hold does not restate it (no "associate(d) medical expenses", "differential billing" or "proportionate deduction"; "proportionate" appears only for premium refunds) and lists 151/06/2020 as superseded (Annexure-6, item 19). The 2020 standard product we hold spares **medicines only**. So no regulatory default can be cited as in force, and the warning plus the stated range stay. What is new: 30 of the 110 standalone products (28 distinct) carry the 2020 definition or its differential-billing clause in their own wording, and the parser records the spared heads for none of them, so for these the warning reflects a parser gap, not a silent wording. Demo claim if diagnostics are also spared: Rs 157,500 (from Rs 148,275). The "29 of 38 (76%)" figure is replaced (it is LIMITATIONS P6's unmeasured 9-of-38 figure). | `results/review_rd.json` → `d2_d3_policy_wording_carve_outs`, `d2_d3_d4_demo_claim.diagnostics_also_spared` | Done; text of 151/06/2020 BLOCKED (see Blocked) |
| D3 | CHANGE | The engine did not check differential billing. New claim input `hospital_differential_billing` (yes / no / unknown, default unknown) and `heads_not_differentially_billed`; API field `claim.differential_billing`. Unknown keeps the deduction and warns with the amount at stake; "no" drops the proportionate deduction only (the room-rent excess stays). Demo claim: yes **Rs 148,275**, unknown **Rs 148,275** (+ warning naming Rs 71,750), no **Rs 212,850**. The gate interval [148,274.50, 212,850.50] already covers both. Quote used: the policy wordings' (19 documents carry it), not IRDAI's text, which is not held. | `tests/test_engine_differential_billing.py`; `results/review_rd.json` → `d2_d3_d4_demo_claim.differential_billing` | Done |
| D4 | RUN + CHANGE | Realistic variant computed through the engine: in the eligible room, doctor, OT, investigation and nursing billed at the room ratio 0.5. Bill Rs 169,250; insurer pays **Rs 148,275** (the same as in the expensive room); policyholder pays **Rs 20,975**. Fig 7.2 as printed: Rs 212,850 / Rs 28,150. Caption caveat added. | `results/review_rd.json` → `d2_d3_d4_demo_claim.fig_7_2` | Done |
| D5 | RUN + CHANGE (wording) | The circular's Annexure I has **146** items (List I 68, II 37, III 23, IV 18; pp. 26-31). The repo table has 145 (List I 67); the missing item, ambulance (List I item 67), is applied by the separate ambulance rule (L8(b)). List I is "optional items" an insurer may cover; Lists II-IV are subsumed into room, procedure or treatment charges. The engine deducts all four lists, with a different reason per list. A consumables / "claim shield" cover is **not handled**: 28 parsed documents (24 standalone products, 4 add-ons) offer one, and the engine has no input for it. Wording fixed in 4.3, Table 4.1, Table 5.2 and Limitations. | `results/review_rd.json` → `d5_*` | Done (rider not implemented; stated as a limitation) |

### Engine changes (all behind new inputs; defaults reproduce every stored number)

1. `PolicySpec.cover_type` (`indemnity` / `top_up` / `super_top_up`, absent on all stored specs). Typed top-ups: deductible, then co-pay, then the sum-insured cap. `ClaimInput.deductible_already_met` for the super top-up's aggregate deductible.
2. Ordinary policy: order unchanged; new warning when the cap binds and a deductible or co-pay applies, giving the payable in the wording order.
3. `ClaimInput.hospital_differential_billing` and `heads_not_differentially_billed`; API `claim.differential_billing`.
4. `data/reference/cover_types.csv` + `bima.reference.cover_types`; `bima.personal.policy.effective_spec` writes the type only when a schedule deductible is given.
5. Fixtures regenerated (`scripts/make_fixtures.py`): only `warnings` lists gained the new unknown-billing line (adjudicate x2, claim_audit x2, portfolio_check); no payable changed. `web/API_CONTRACT.md` documents the new field.

### Moved numbers

- **No B3 or B7 key moved, no headline number moved.** The engine reproduces every stored key after the change: B3 dev 60/60, test 300/300, hard 100/100, B7 200/200, in each of v1, v2_wait and v2_both.
- Examiner's case: Rs 500,000 → Rs 700,000 **only** when the spec is typed as a top-up (no stored spec is).
- Demo claim: unchanged at Rs 148,275 by default; Rs 212,850 when differential billing is "no" (new input).
- Not applied, reported as sensitivity: if every benchmark policy used the wording order (deductible and co-pay before the cap), these keys would be higher: B3 test **18 of 300** (by Rs 3,900 to Rs 100,000; 10 co-pay only, 5 deductible only, 3 both), dev 5 of 60 (Rs 808.53 to Rs 60,502.21), hard 20 of 100 (Rs 54 to Rs 102,800), B7 5 of 200 (Rs 729 to Rs 60,000). Identical in all three readings. If the owner adopts the wording order for all policies, these need versioned keys (`keys_v3`).

### Parser errors found in passing (not fixed)

- Care Supreme Enhance wording spec (`f7c50e9fa20abaf2`): deductible Rs 5,000 read from the deductible illustration, not a product term.
- Care "Care" CIS spec (`7377ec73b8a13a54`): deductible Rs 5,000 read from the overseas-emergency note ("A Deductible of Rs. 5,000 is applicable per Claim"), so the engine applies it to every claim.
- For the 30 standalone products whose wording defines associated medical expenses or carries the differential-billing clause, `proportionate_deduction_excluded_heads` is empty in all 30; 7 of them have `proportionate_deduction_applies` true, so the engine scales diagnostics their own wording spares.
- The advisor simulates the 8 top-up specs as if they had no deductible (it is a schedule value), so their simulated payouts are those of a base policy.

## Paper edits

**D1 · report page 13, section 5.3, paragraph 1**
OLD: It applies eight stages in the order a third-party administrator uses (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause.
NEW: It applies eight stages in a fixed order (Figure 5.2, Table 5.2), and every stage writes a deduction step naming the rule and, where available, the supporting clause. No IRDAI document we hold prescribes this order, so it is a modelling choice.

**D1 · report page 13, Table 5.2, row 6**
OLD: Sum insured plus bonus
NEW: Sum insured plus bonus; after stages 7 and 8 for a top-up product

**D1, D2 · report page 13, section 5.3, paragraph after Table 5.2**
OLD: Order matters: applying co-payment before the sum-insured cap, or the deductible after co-payment, moves the answer by thousands of rupees. The order is therefore stated once and tested. It is still a modelling choice. Of 38 policies that force proportionate deduction, 29 (76%) never say which charges it spares, so the engine warns instead of guessing. All findings are outputs of the applied rule set, not a general statement of insurance practice.
NEW: Order matters because the deductions do not commute, so the order is stated once and tested. Policy wordings that state an assessment order differ from it in one respect: all 30 such clauses we could read (Care and Niva Bupa wordings) apply the deductible before the claim is deducted from the sum insured, and 28 apply the co-payment first as well. For products typed as top-ups (8 of the 130 specifications), the engine therefore applies the deductible and co-payment before the sum-insured cap, with a super top-up's deductible counted over the policy year. For other policies it keeps the order above and states the alternative amount whenever the cap binds. Applied to every benchmark policy, the wording order would raise 18 of the 300 test reference answers. When a policy record does not list the heads that a proportionate deduction spares, the engine spares pharmacy, consumables, implants and ambulance, and warns. IRDAI's June 2020 norm, as policy wordings reproduce it, also spared diagnostics, but it is listed as superseded in the 2024 Master Circular, the 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only. All findings are outputs of the applied rule set, not a general statement of insurance practice.

**D3 · report page 15, section 7.1**
OLD: In the eligible room the same policy pays Rs. 2,12,850 (Figure 7.2).
NEW: In the eligible room, with every other charge unchanged, the same policy pays Rs 212,850 (Figure 7.2). The Rs 71,750 assumes that the hospital bills associated services by room category. Policy wordings that carry IRDAI's June 2020 norm do not allow a proportionate deduction where the hospital does not follow such differential billing. The engine takes this as an input (yes, no or unknown; unknown keeps the deduction and states the amount at stake), and with "no" the demo claim pays Rs 212,850. The gate's interval, Rs 148,274.50 to Rs 212,850.50, covers both answers.

**D4 · report page 16, Figure 7.2 caption**
OLD: Figure 7.2: Who pays for the same treatment in an eligible room and in a more expensive room (policyholder share = billed − payable).
NEW: Figure 7.2: Who pays for the same treatment in an eligible room and in a more expensive room (policyholder share = billed − payable). The eligible-room bar keeps every associated charge as billed in the expensive room. If the hospital also bills doctor, operation theatre, investigation and nursing charges at the room ratio of 0.5, the eligible-room bill is Rs 169,250, the insurer pays Rs 148,275 in both rooms, and the policyholder pays Rs 20,975 in the eligible room.

**D5 · report page 11, section 4.3**
OLD: The reference tables cover the 18 IRDAI standard exclusions, 145 non-payable items and 46 definitions, plus the CGHS 2020 rate list and the PMJAY HBP 2.0 package master. A check against the IRDAI circular matched all 18 exclusion codes and 145 of 146 annexure items; one item (ambulance) is missing from our table.
NEW: The reference tables cover the 18 IRDAI standard exclusions, 145 of the 146 items in IRDAI's Annexure I and 46 definitions, plus the CGHS 2020 rate list and the PMJAY HBP 2.0 package master. Annexure I has four lists: optional items that an insurer may cover (List I, 68 items) and items subsumed into room, procedure or treatment charges (Lists II to IV, 78 items). A check against the circular matched all 18 exclusion codes and 145 of the 146 items. The missing item, ambulance (List I, item 67), is applied by a separate rule that pays an ambulance line only up to the policy's own ambulance benefit.

**D5 · report page 10, Table 4.1, row "Reference tables"**
OLD: 18 exclusions, 145 non-payable items, 46 definitions
NEW: 18 exclusions, 145 of 146 IRDAI annexure items, 46 definitions

**D5 · report page 13, Table 5.2, row 2 (and Figure 5.2, box 2: "(145)" → "(Annexure I)")**
OLD: Removes bill lines on IRDAI's list of 145 items an insurer may not pay
NEW: Removes bill lines on IRDAI's Annexure I: optional items the policy does not cover (List I) and items subsumed into room, procedure or treatment charges (Lists II to IV); ambulance beyond the policy's own benefit

**D1, D5 · report page 21, section 9, Limitation 3**
OLD: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review.
NEW: 3. Interactions among proportionate deductions, co-payments, deductibles, sub-limits and sum-insured caps remain unspecified when a policy is silent; such cases must be surfaced for review. The stage order is a modelling choice, and the engine follows the wordings' deductible-first order only for products typed as top-ups. The engine has no input for a cover of List I items (a consumables or "claim shield" cover, offered in 24 of the 110 standalone products' texts), so with such a cover it under-pays by the value of those lines.

## New evidence

| Result | Path | Provenance | Cost |
|---|---|---|---|
| Examiner's case, assessment-order clauses, top-up products, B3/B7 order sensitivity, wording carve-outs, demo claim under each billing answer and with diagnostics spared, Fig 7.2 variants, annexure counts, consumables covers | `results/review_rd.json` (commit `572fbe0`) | `scripts/review_rd_evidence.py` at `f8cd9b0`, clean tree, 2026-11-28T02:07Z; no seed (deterministic); input sha256 prefixes in `_provenance` (e.g. `spec_product_lines.json` 57b585e8, `health_clauses.jsonl` a313b604, `scenarios.json` 06e15ab7; the B3/B7 sets are the hash-locked files, unchanged) | 0 |
| Top-up products typed from their own text | `data/reference/cover_types.csv` | 8 rows, each with page and verbatim quote; checked by `tests/test_cover_types_reference.py` | 0 |

Regulatory text found (quoted from the PDFs held; page = PDF page):

- **Standardization MC 2020** (IRDAI/HLT/REG/CIR/193/07/2020), Section 1, definition 39, p. 11: "Room Rent means the amount charged by a Hospital towards Room and Boarding expenses and shall include the associated medical expenses."
- Same, standard product (Arogya Sanjeevani), clause 4.1, Note 2, p. 121: "In case of admission to a room/ICU/ICCU at rates exceeding the aforesaid limits, the reimbursement/payment of all other expenses incurred at the Hospital, with the exception of cost of medicines, shall be effected in the same proportion as the admissible rate per day bears to the actual rate per day of Room Rent/ICU/ICCU charges."
- Same, standard product CIS, loss sharing, p. 143: "In case Room/ICU/ICCU rent exceeds the limits specified the claim shall be subject to the proportionate deduction."
- Same, Annexure I, p. 26: "LIST – I: Items that may be offered as optional items – Items specified in the list are the Optional Items to which Insurers may offer coverage." p. 28: "Where the costs are to be subsumed into the room charges specified in List – II or procedure charges specified in List III or costs of treatment (including costs of diagnostics) specified in List IV, all claims shall be settled in accordance to the terms and conditions of the policy contract."
- **Health MC 2024** (IRDAI/HLT/CIR/PRO/84/5/2024), English body (17 pp.) and bilingual body (30 pp.): no "associate(d) medical expenses", "differential billing", "pharmacy", "consumables", "implants" or "proportionate deduction"; "proportionate" only in "refund proportionate premium". Hindi annexure volume, Annexure-6 (pp. 43-44) lists as superseded: 193/07/2020 (item 1), 194/07/2020 (item 2), 151/06/2020 of 11.06.2020 (item 19, product filing) and 152/06/2020 of 11.06.2020 (item 20).
- **PPI MC 2024** (IRDAI/PP&GR/CIR/MISC/117/9/2024), p. 190, clause ix: the policy must state "The sub-limits, Proportionate Deductions and the existence of Package rates if any, with cross reference to the concerned policy section".
- **TPA MC 2020** (IRDAI/TPA/REG/CIR/130/06/2020), Annexure 22, Schedule A, clause 12, p. 53: the provider takes the insured's written consent "as regard to owing the responsibility of such expenses by the insured including the proportionate expenses which have a direct bearing due to upgradation of room accommodation/facility". (Relevant to D4: the regulator assumes associated expenses rise with the room.)
- **PFG 2020** (194/07/2020) and the 2016 guideline: "proportionate" does not occur.
- Exact searches across all 13 PDFs: "associate medical expenses" 0; "differential billing" 0; "proportionate deduction" 1 (p. 143 above); "pharmacy", "consumables", "implants" only in the TPA MC's billing formats and the PFG's "consumable health boosters"; "diagnostics" in the Annexure I heading and the standard product's cover clause (p. 121, "costs towards diagnostics").
- **Policy wordings** (not regulation; they bind their own claims): the differential-billing clause in 19 documents (17 standalone; Care 13, Aditya Birla 4, Oriental 1, Star 1), e.g. Oriental ART & Surrogacy Policy, clause 5.13, p. 16: "Proportionate deduction shall not be applied in respect of the hospitals which do not follow differential billing or for those expenses in respect of which differential billing is not adopted based on the room category." The associated-medical-expenses definition that leaves out pharmacy, consumables, implants and diagnostics in 19 documents (17 standalone), e.g. Aditya Birla Group Activ Health, p. 10: "'Associated Medical Expenses' does not include cost of pharmacy and consumables, cost of implants and medical devices and cost of diagnostics."
- **Assessment order in wordings**, e.g. Niva Bupa Health Recharge (super top-up), p. 21: "All admissible claims under this Policy shall be assessed by Us in the following progressive order:- i. ... pro-rated ... ii. The Deductible (if applicable) shall be applied to the aggregate of all claims ... Our liability to make payment shall commence only once the aggregate amount of all eligible claims ... exceeds the Deductible limit within the same Policy Year." Care Ultimate Care, p. 73: (i) pro-rate, (ii) deductible, (iii) co-payment, (iv) sub-limits, then "deducted from ... (i) Sum Insured".

## Viva answers

**(4) Where does the stage order come from, and does it break on super top-ups?** It is a modelling choice: none of the 13 IRDAI documents we hold prescribes an order of settlement steps, and the report now says so instead of attributing it to third-party administrators. The policy wordings themselves disagree with one step: all 30 readable "progressive order" clauses (Care and Niva Bupa) take the deductible, and 28 the co-payment, before the claim is deducted from the sum insured (`results/review_rd.json`, `d1_assessment_orders`). It did break on super top-ups: the examiner's case (sum insured Rs 10 lakh, deductible Rs 5 lakh, bill Rs 12 lakh) gave Rs 500,000 where the product pays Rs 700,000. The engine now applies the deductible and co-pay first for products typed as top-ups, with an aggregate deductible for super top-ups. The 8 top-up specifications in the library are typed from their own text, and other policies get a warning with the alternative figure. The benchmark keys did not move; had every benchmark policy used the wording order, 18 of 300 test answers would be higher.

**Is the Rs 71,750 in the demo claim right?** Only if the hospital bills associated services by room category. The engine now asks: with "no", the claim pays Rs 212,850; with "unknown", it keeps Rs 148,275 and states the Rs 71,750 at stake. The gate's interval already spans both (D3).

**Why does the engine not apply IRDAI's list of spared heads?** The circular is not held and is listed as superseded in 2024. The 2024 texts we hold do not restate it, and the 2020 standard product spares medicines only. What binds a claim is the policy's wording, and 30 of the 110 standalone products' wordings name the spared heads. The gap is in our parser, which reads none of them; the engine warns and states the amount at stake (D2).

**Is Figure 7.2 fair?** It overstates the difference. If the cheaper room also brings cheaper associated charges at the room ratio, the insurer pays Rs 148,275 in both rooms, and the policyholder's whole extra cost (Rs 91,750: Rs 20,000 room and Rs 71,750 associated) falls on the policyholder (D4).

## Terminology

| Old | New | Reason |
|---|---|---|
| the order a third-party administrator uses | a fixed order (a modelling choice) | No source found |
| IRDAI's list of 145 items an insurer may not pay | IRDAI's Annexure I (146 items: optional List I, subsumed Lists II-IV) | Count and characterisation |
| 145 non-payable items | 145 of 146 IRDAI annexure items | Count |

## Records

HEADLINE_NUMBERS (add beside E2/E3; E2 and E3 unchanged):
- `| E2a | Room-upgrade example with differential billing "no": payable **Rs 212,850** (no proportionate deduction); "yes"/"unknown": Rs 148,275 | 1 scenario | — | current | results/review_rd.json (d2_d3_d4_demo_claim) | python scripts/review_rd_evidence.py |`
- `| E2b | Room-upgrade example, eligible room with associated charges at the room ratio 0.5: bill Rs 169,250, insurer Rs 148,275, policyholder Rs 20,975 (Fig 7.2 as printed: Rs 212,850 / Rs 28,150) | 1 scenario | — | current | results/review_rd.json (fig_7_2) | as E2a |`
- `| N-RD-1 | Examiner's top-up case (SI 10L, deductible 5L, bill 12L): engine Rs 500,000 untyped (old order), Rs 700,000 typed top-up/super top-up | 1 case | — | current | results/review_rd.json (d1_examiner_case) | as E2a |`
- `| N-RD-2 | Assessment-order clauses in parsed wordings: 32 documents (Care 13, Niva Bupa 19); 30 readable; deductible before the sum insured in 30/30, co-payment before it in 28/30 | 130 specs | — | current | results/review_rd.json (d1_assessment_orders) | as E2a |`
- `| N-RD-3 | Wording order applied to all benchmark policies (not adopted): keys higher in B3 test 18/300, dev 5/60, hard 20/100, B7 5/200; all stored keys reproduced by the changed engine | 660 claims | — | sensitivity | results/review_rd.json (d1_order_sensitivity_b3_b7) | as E2a |`
- `| W8 | (mark superseded for the paper) 38/93 imposing, 9 naming heads: not re-measured (LIMITATIONS P6); replaced in the paper by N-RD-4 |`
- `| N-RD-4 | Standalone products whose wording carries the 2020 associated-medical-expenses definition or the differential-billing clause: 30 of 110 (28 products); spared heads recorded by the parser for 0 | 110 | — | current | results/review_rd.json (d2_d3_policy_wording_carve_outs) | as E2a |`
- `| N-RD-5 | Annexure I items: 146 in the circular (68/37/23/18), 145 in the table (ambulance via the ambulance rule); List I covers offered in 28 parsed documents (24 standalone, 4 add-ons); engine has no input | — | — | current | results/review_rd.json (d5_*) | as E2a |`

PAPER_FACTS: the paper-edit numbers above (Rs 212,850 with differential billing "no"; Rs 169,250 / Rs 148,275 / Rs 20,975; 30 of 32 order clauses; 18 of 300; 146 = 68 + 37 + 23 + 18; 24 of 110 consumables covers; 8 top-up specs), each citing `results/review_rd.json`.

LIMITATIONS (Track A, claims engine):
- "The stage order is a modelling choice. Typed top-ups take the deductible and co-pay before the cap; other policies keep cap-first and are warned. 30 of 30 readable wording order clauses are deductible-first, so cap-first may under-pay ordinary policies whose cap binds (18 of 300 B3 test claims would move)."
- "Differential billing is a claim input (default unknown: deduction kept, amount stated)."
- "No input for a consumables / claim-shield cover (List I, or I-IV): the engine deducts those lines regardless; 28 parsed documents offer such a cover."
- "Parser: spared heads not read for any of the 30 standalone products whose wording defines associated medical expenses; two deductible misreads (Care Supreme Enhance wording, Care CIS overseas note)."
- L9 / item 5: add "The June 2020 circular's own text (151/06/2020) is still not on disk; the 2024 bodies held do not restate it (28 Nov search: no 'associate(d) medical expenses', 'differential billing' or 'proportionate deduction')."

PROGRESS: "28 Nov (RD): D1-D5 answered. Engine: top-up/super top-up deductible-first (typed from text, 8 specs), order warning for ordinary policies, differential-billing input. No key or headline moved. results/review_rd.json."

TASKS: "Owner: decide whether the wording order (deductible and co-pay before the cap) should become the default for all policies; if yes, B3/B7 keys_v3 (18/300 test keys move)." "Parser: read spared heads from the associated-medical-expenses definition (30 products)." "Optional: consumables-cover input."

REPORT_FOR_REVIEW: the D1-D5 rows of the response log above.

## Blocked

1. **The June 2020 circular itself** (strengthens D2/D3 most): "Modified Guidelines on Product filing in Health Insurance Business – Norms on Proportionate Deductions", IRDAI/HLT/REG/CIR/151/06/2020, 11 June 2020. The owner downloads it by hand in his browser (the link is in `src/bima/claims/writer.py`, `SOURCES["proportionate_deduction"]["url"]`) and saves it as `data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf` in `Minor Project_DakshAmey` (and the repo), with a line in `SOURCES.txt`. Then the differential-billing and associated-medical-expenses quotes can cite IRDAI's clause and page instead of the wordings. About 5 minutes.
2. **To test "carried into the 2024 Master Circular"**: the IRDAI (Insurance Products) Regulations, 2024 (not held) and the English annexure volume of the Health MC 2024 (only the Hindi volume is held). Save both under the same folder. About 10 minutes.
3. **Owner decision**: make the wording order (deductible and co-pay before the cap) the default for all policies? It would need `keys_v3` for B3/B7 (B3 test: 18 of 300 keys move).
