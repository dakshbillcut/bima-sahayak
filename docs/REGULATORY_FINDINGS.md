# Regulatory findings for the engine (lead prompt L8(b) to (e), L9, mixed ICU stays)

Checked 27 November 2026, on the lead/engine branch. Every source below was read from the PDF's own
text layer (`pdftotext -layout`, or PyMuPDF for the Hindi annexure volume), from the owner's
downloads of 15 November 2026 in `data/manual/irdai/regulations/` (URLs in that folder's
`SOURCES.txt`). Nothing was fetched from irdai.gov.in. Page numbers are the documents' own
"Page n of N" where printed, otherwise the PDF page. Where a document is not held, this note says
so and does not guess at its content.

| Short name | Document | Reference, date | SHA-256 (first 16) |
|---|---|---|---|
| Health MC 2024 | Master Circular on Health Insurance Business (English, 17 pp.) | IRDAI/HLT/CIR/PRO/84/5/2024, 29 May 2024 | `fdc70264ce307e0c` |
| Health MC 2024, annexures | Annexure to the same (Hindi only, 46 PDF pp.) | same | `efe35dd6339a3ebb` |
| Standardization MC 2020 | Master Circular on Standardization of Health Insurance Products (155 pp.) | IRDAI/HLT/REG/CIR/193/07/2020, 22 Jul 2020 | `cdde737a8f562db8` |
| TPA MC 2020 | Master Circular under the IRDAI (TPA - Health Services) Regulations, 2016 (97 pp.) | IRDAI/TPA/REG/CIR/130/06/2020, 3 Jun 2020 | `77ea90ca0fe5040a` |
| PPI MC 2024 | Master Circular on Protection of Policyholders' Interests (203 pp.) | IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 Sep 2024 | `2356489207c4959e` |
| PPI Regulations 2024 | IRDAI (Protection of Policyholders' Interests, Operations and Allied Matters of Insurers) Regulations, 2024 (Gazette, 32 pp.) | 22 Mar 2024 | `9223b941381edb53` |
| "Product filing" file | `Guidelines_on_Product_Filing_in_Health_Insurance_Business.pdf` (110 pp.) | IRDA/HLT/REG/CIR/150/07/2016, 29 Jul 2016 | `f6c9745657f3901d` |
| June 2020 norms (added 28 Nov 2026, review AREG) | "Modified Guidelines on Product filing in Health Insurance Business- Norms on Proportionate Deductions" (2 pp., 665,134 bytes), `Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf`, downloaded by the owner through his browser from the URL in `src/bima/claims/writer.py` | IRDAI/HLT/REG/CIR/151/06/2020, 11 Jun 2020 | `8b786b22ae9d0526` |
| IRDAI (Insurance Products) Regulations, 2024 | **not checked (not supplied)** | — | — |
| Health MC 2024, English annexure volume | **not checked (not supplied)**; only the Hindi volume above is held | — | — |

## 1. Where the non-payable list lives now (L8(d))

* **The 2024 text does not carry the list.** The Health MC 2024 has six annexures: Annexure 1, the
  Customer Information Sheet format (para 4, p. 5); Annexures 2 to 5, product filing and
  withdrawal formats (Chapter II-D, pp. 15-16); Annexure-6, the circulars it supersedes ("This
  Circular supersedes all the Guidelines/Circulars listed in Annexure-6", p. 17). None is a list of
  non-payable items, and the 17-page body never mentions one (searched for "payable", "optional",
  "consumable", "subsum").
* **What the 2024 text does say about the 2020 list:** Annexure-6, item 1 (annexure volume, PDF
  p. 43) lists IRDAI/HLT/REG/CIR/193/07/2020 of 22.07.2020, the Standardization MC, as superseded.
* **The list itself** is in the Standardization MC 2020, Section 1, Annexure I, "Items for which
  optional cover may be offered by Insurers", Lists I to IV, pp. 26-30 of 155 (List I, "Items that
  may be offered as optional items", 68 items; the same lists are repeated as Annexure-A of the
  standard product, pp. 136-139).
* **What the engine now cites:** `IRDAI/HLT/REG/CIR/193/07/2020 Annexure I (2020; superseded 2024,
  no list in the 2024 circular)`, with the details in `bima.engine.claims.NON_PAYABLE_SOURCE`. Not
  held, so not checked: the IRDAI (Insurance Products) Regulations 2024, and any circular after
  January 2025 that might reissue the list. What binds a given claim is the policy's own wording;
  many wordings reprint these lists as an annexure.

## 2. Ambulance (L8(b))

* Standardization MC 2020, Section 1, Annexure I, List I - Optional Items: "Items specified in the
  list are the Optional Items to which Insurers may offer coverage" (p. 26); item 67, "AMBULANCE"
  (p. 28). "Ambulance collar" (item 49) and "Ambulance equipment" (item 50) are separate items
  (p. 27).
* The standard product in the same circular shows the two halves together: its Annexure-A List I
  has the same item 67 (p. 137), and its own wording pays "Expenses incurred on road Ambulance
  subject to a maximum of Rs.2000/- per hospitalisation" (Section 3, Annexure 1, clause 4.1.1 v,
  p. 121).
* So the owner's rule has a primary-source basis: ambulance is not payable as a bill line unless
  the policy offers it, and then up to the policy's cap. Implemented in `bima.engine.ambulance`
  (see `reports/A0b_engine_rules.md`).
* `bima.reference.non_payable` still holds 67 List I items, not 68: item 67 is applied on the
  ambulance billing head instead, because the synthetic bill generator samples from that table
  and adding an item would change every generated bill.

## 3. Is Annexure 30 still the claim form in force? (L8(e))

* **What prescribes it.** TPA MC 2020, clause 4, "Standard Pre-Authorization and Claims Forms"
  (p. 4 of 97): "The Insurers, TPAs and Network Providers, as the case may be shall use the
  following forms specified at Annexure - 30, while rendering health services": 4.1 Claim Form
  Part A (insured), 4.2 Part B (hospital), 4.3 Part C (cashless request), 4.4 Part D (cashless
  authorisation letter). Annexure 30 runs from p. 83 ("As per Regulations 20 (5) of IRDAI (TPA -
  Health Services) Regulations, 2016"): Part A with guidance pp. 84-85, Part B pp. 86-87, the 2019
  Part C/D circular's text p. 88, revised Part C pp. 89-94, Part D pp. 95-97.
* **Superseded by nothing held.**
  * Health MC 2024, Annexure-6 (annexure volume PDF pp. 43-46) lists 55 superseded circulars. No
    TPA circular is among them, and IRDAI/TPA/REG/CIR/130/06/2020 is not.
  * PPI MC 2024, Chapter IX, clause 31.1 (pp. 150-151) lists 30 superseded circulars. None is a TPA
    circular.
  * PPI Regulations 2024, regulation 58(1) (p. 32) repeals eight regulations; the IRDAI (TPA -
    Health Services) Regulations 2016, under which Annexure 30 is made, are not among them.
* **What the 2024 texts say instead.** Neither 2024 master circular prescribes a claim form. Both
  say the insurer and TPA "shall collect the required documents from the Hospitals. Policyholder
  shall not be required to submit the documents" (Health MC 2024, Chapter I para 17(c), p. 9; PPI
  MC 2024, Chapter V, 3(iii) item 3, p. 121).
* **One pointer did lapse.** The Standardization MC 2020, Section 1, Chapter IV, clause 1(h)
  (p. 24) told providers to adhere to "the standard claim form ... under Annexure 30 of Master
  Circular Ref. IRDAI/TPA/REG/CIR/130/06/2020 ... as amended from time to time". That circular is
  superseded (above); the TPA MC's own clause 4 is not.
* **The 2019 pre-authorisation circular** cited by `bima.api.preauth`
  (IRDA/HLT/REG/CIR/86/05/2019) is superseded by TPA MC 2020 clause 5.3 (p. 4), which carries its
  revised Part C and Part D in Annexure 30.
* **Conclusion:** Annexure 30 of IRDAI/TPA/REG/CIR/130/06/2020 is the latest prescribed standard
  claim form found, and no document held supersedes or amends it. Not held, so not checked: the
  IRDAI (Insurance Products) Regulations 2024, any TPA master circular after 2020, and circulars
  after January 2025. Recorded in `bima.claims.writer` (docstring and the `SOURCES` caution that
  travels in every claim-pack response) and in `bima.api.preauth`.

## 4. Three insurers' own claim forms against Annexure 30 Part A (L8(c))

Fetched 27 Nov 2026 by `scripts/fetch_claim_forms.py` through the project's polite crawler:
robots.txt read first (all three allowed the path), honest User-Agent, a 2-second gap, every
request logged in `data/manifests/claim_forms_log.csv` (6 requests: 3 robots.txt, 3 PDFs, no
blocks), summary with SHA-256 in `results/claim_forms_fetch.json`. The addresses had been found on
the insurers' own pages by earlier crawls (`data/manifests/insurer_docs_all.csv`); nothing was
searched for. No aggregator was used. PDFs are in `data/raw/claim_forms/` (gitignored).

| Insurer | URL (insurer's own host) | What the file is |
|---|---|---|
| National Insurance | nationalinsurance.nic.co.in/sites/default/files/2026-04/NMP%20Claim%20Form.pdf | For one product (National Mediclaim Policy, UIN NICHLIP25036V082425): a cashless request, then Part A with guidance (6 pp.) |
| Bajaj General (formerly Bajaj Allianz) | bajajgeneralinsurance.com/download-documents/claim/ReimbursementFormA+B2013-editable.pdf | Part A, KYC declarations, Part B with guidance (6 pp.; page 2 is an image, read by eye) |
| Aditya Birla Health | adityabirlacapital.com/healthinsurance/assets/pdf/Claim-Form-Part-A.pdf | Part A with guidance (4 pp.) |

Field by field, Part A (Annexure 30, pp. 84-85, sections A to H). "Same" means the same fields
in substance; lettering and order may differ.

| Section of Annexure 30 | National Insurance (NMP) | Bajaj General | Aditya Birla Health |
|---|---|---|---|
| A. Primary insured: policy no., Sl./certificate no., company/TPA ID, name, address, phone, e-mail | No Sl./certificate no. field; rest same | Adds customer ID, company name, employee no. | Same |
| B. Insurance history: other cover now, first inception without break, other insurer / policy / SI, hospitalised in last 4 years (date, diagnosis), previously covered, company | Same | Same | Adds the other insurer's e-mail and phone |
| C. Insured person hospitalised: name, gender, age, DOB, relationship, occupation, address, phone, e-mail | No age field; adds basic sum insured and cumulative bonus | Adds health ID card no.; gender adds transgender / others | Same |
| D. Hospitalisation: hospital, room category (day care / single / twin / 3+), cause (injury / illness / maternity), date of injury / first detection / delivery, admission and discharge date and time, injury cause, medico-legal, police, MLC/FIR, system of medicine | Room categories suite / deluxe / single / twin / 3+ (no day care); cause injury / illness / accident (no maternity, no date of delivery); system of medicine as allopathy / AYUSH | Adds treating doctor's name and diagnosis; adds consent to contact by SMS / e-mail / WhatsApp | Adds hospital's e-mail |
| E. Claim: pre-, hospitalisation, post-, health check-up, ambulance, others (code), total; pre/post periods; domiciliary; lump-sum / cash benefits; document check list | Hospitalisation expenses split into room/ICU, practitioners' fees and other expenses; no "others (code)", no domiciliary question, no lump-sum block; adds 13 yes/no "details of treatment" (day care, organ donor, HIV/AIDS, mental illness, reinstated SI, cataract, dialysis, chemotherapy, radiotherapy, morbid obesity, refractive error, hazardous sport, modern treatment) | Same fields; check list asks for "original" documents and adds a cancelled cheque | No pre/post-hospitalisation period (days) fields found; check list much longer (KYC/CKYC, implant sticker, indoor case papers, legal heir papers, reason for delay beyond 30 days, all previous consultation papers) |
| F. Bills enclosed (10 rows) | Same, plus a "no. of bills" column and an "others" row | Same | Same |
| G. Bank account: PAN, account no., bank and branch, cheque/DD payee, IFSC | Same (bank and branch split) | Adds account holder, account type, MICR, CKYC no. | Same |
| H. Declaration, date, place, signature | Annexure 30 wording, unchanged | Annexure 30 wording with the company's name; adds CKYC consent declarations | Annexure 30 wording plus several paragraphs: no further consultation papers exist, consent to share with other insurers, and limits on the company's liability where another insurer is involved |

What this means for the claim pack (`bima.claims.writer`): every Annexure 30 Part A field the pack
lists is on all three insurers' forms, except "Sl. No / Certificate No" and "Age" (absent on
National's) and the pre/post-hospitalisation periods (not found on Aditya Birla's); National's
room categories and causes of admission also differ (no day care, no maternity). The insurers add fields; the pack leaves those to the user, which is the existing rule
("fill this in by hand"). The pack is not changed by this comparison. Limitation: three insurers,
one form each, read from text layers and one page image; a form a different product uses may
differ.

## 5. Are investigations spared from proportionate deduction? (L9)

* **The older file on disk is the 2016 guideline.** `Guidelines_on_Product_Filing_in_Health_Insurance_Business.pdf`
  is IRDA/HLT/REG/CIR/150/07/2016 of 29 July 2016 (cover page and p. 2), not
  IRDAI/HLT/REG/CIR/194/07/2020 of 22 July 2020 (which is now on disk too; next bullet). It does not mention proportionate deduction; its
  only uses of "Room / ICU" and "ICU charges" are a CIS line about cost-sharing beyond room/ICU
  sub-limits (p. 35) and definition headings (pp. 97-98).
* **The 2020 guideline itself, now supplied (27 Nov 2026), does not settle it either.**
  `Consolidated_Guidelines_Product_Filing_Health_2020_IRDAI-HLT-REG-CIR-194-07-2020.pdf` (123 pp.,
  SHA-256 `0f6d30de...cb0ee20`, SOURCES.txt; the owner's `PFG_2020_NOTE.md` beside it). A full-text
  search by the lead on 28 Nov (PyMuPDF, every page) finds no "proportionate" anywhere; "room rent"
  occurs only as definition no. 39 in the standard-definitions checklist (p. 107), and there is no
  list of heads spared from a proportionate deduction. A second search of the Health MC 2024
  (29 May 2024 text, 30 pp.) for "differential billing", "room category", "proportionate" and
  "associated medical expenses" finds only "refund proportionate premium" (p. 21).
* **The line on the 2020 guideline (re-checked 28 Nov, S1).** IRDAI/HLT/REG/CIR/194/07/2020 of
  22 July 2020 contains no rule on which heads a proportionate deduction may touch. The word
  "proportionate" does not occur in its 123 pages (PyMuPDF text of every page; "proportion" occurs
  twice, as "the bonus proportion would reduce by x%" in Schedule 2, CIS item 8, p. 45, and
  "Expected proportions of business to be procured by each channel" in Annexure 1, item 6.2,
  p. 58). The only room or ICU cost-sharing text is the CIS template, Schedule 2 ("Customer
  Information Sheet"), item 6 "LossSharing" (p. 44), three nested bullets: "In case of a claim,
  this policy requires you to share the following costs:" / "Expenses exceeding the following
  Sub-limits" / "Room / ICU charges beyond ----------". "Room rent" appears once, as item 39 of the standard-definitions checklist in
  Annexure 7 (FORM IRDAI-HLT-CLC), part VIII "Policy Document", B (i) "Whether Standard
  Definitions are provided as per the definitions provided in circular on Guidelines on
  Standardization in Health Insurance and other circulars issued from time to time" (pp. 105-107).
  "Pharmacy", "implant", "associated medical" and "same proportion" do not occur; "diagnostic" and
  "investigation" occur once each, in the CIS exclusion "Any hospital admission primarily for
  investigation diagnostic purpose" (Schedule 2, item 3, p. 43).
* **Even the 2020 guideline is superseded.** Health MC 2024, Annexure-6, item 2 (PDF p. 43) lists
  IRDAI/HLT/REG/CIR/194/07/2020 of 22.7.2020, the consolidated product-filing guidelines; item 19
  (p. 44) lists IRDAI/HLT/REG/CIR/151/06/2020 of 11.06.2020, the modified product-filing guidelines
  whose clause 4 (as quoted in `bima.claims.writer.SOURCES`, retrieved 11 Nov 2026; on disk since
  28 Nov, the quote matches the PDF word for word, §5a) kept "cost of diagnostics" out of
  associated medical expenses. The 2024 texts held set no rule on
  which heads a proportionate deduction may touch. The Health MC 2024 uses "proportionate" only for
  premium refunds. The PPI MC 2024 requires a health policy to state "The sub-limits, Proportionate
  Deductions and the existence of Package rates if any, with cross reference to the concerned
  policy section" (Schedule C, clause 3.1 (ix), p. 190), which leaves the heads to the wording.
* **The regulator's own 2020 texts point both ways.** The standard product in the Standardization
  MC 2020 spares only medicines: "the reimbursement/payment of all other expenses incurred at the
  Hospital, with the exception of cost of medicines, shall be effected in the same proportion"
  (Section 3, Annexure 1, clause 4.1, Note 2, p. 121), so its investigations are scaled. The
  June 2020 norm (151/06/2020 clause 4) spared pharmacy and consumables, implants and devices, and
  diagnostics.
* **Decision: not settled; the engine default is unchanged** (pharmacy, consumables, implants,
  ambulance), and the range stays: the A4 audit states the rupees the default puts on investigation
  charges and what the policy would pay if its definition follows the 2020 norm
  (`bima.claims.audit._diagnostics_note`). What binds a claim is the policy's own definition of
  associated medical expenses. *Updated 28 Nov (review AREG), §5a:* the engine's own warning now
  quotes clause 4 with its page and gives the payable with diagnostics spared as well, and the
  parser reads the spared heads from a wording that carries the 2020 definition.

## 5a. The June 2020 norms, now held (review AREG, 28 Nov 2026)

`data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf`,
2 pages, 665,134 bytes, SHA-256 `8b786b22ae9d0526a66a8748bb169240ad4eaf1dd6d7dd9279c146e0bbe938ec`
(checked 28 Nov; gitignored, with `SOURCES.txt` and `MANIFEST.sha256` lines). Read in full from the
text layer (PyMuPDF) and from the rendered pages. Ref. IRDAI/HLT/REG/CIR/151/06/2020, 11 June 2020,
to the CEOs of all general and standalone health insurers, signed by the General Manager (Health).
Clauses 1 and 2 add these norms to clause (4) of Chapter II of the 2016 product-filing guidelines
(IRDA/HLT/REG/CIR/150/07/2016). Verbatim (each checked against the text layer by
`scripts/review_areg_evidence.py`, `results/review_areg.json` → `circular`; quote marks as printed):

* **Clause 3 (p. 1):** "Where as part of product design insurers propose proportionate deduction
  of the 'associated medical expenses' when a policyholder chooses a higher room category than the
  category that is eligible as per terms and conditions of the policy, insurers shall define
  'associate medical expenses' in the terms and conditions of policy contract."
* **Clause 4 (p. 1):** "The following expenses are not allowed to be part of the definition of
  'associate medical expenses'. a. Cost of pharmacy and consumables; b. Cost of implants and
  medical devices c. Cost of diagnostics"
* **Clause 5 (p. 1):** "Insurers shall not recover any expenses towards proportionate deductions
  other than the defined 'associate medical expenses' while processing claims."
* **Clause 6 (p. 1):** "Insurers shall ensure that proportionate deductions are not applied in
  respect of the hospitals which do not follow differential billing or for those expenses in
  respect of which differential billing is not adopted based on the room category. This shall be
  clearly specified in the policy terms and conditions."
* **Clause 7 (p. 1):** "Insurers are not permitted to apply proportionate deduction for 'ICU
  charges' as different categories of ICU are not there."
* **Clause 8 (p. 2):** "The provisions of these guidelines shall be applicable to the Health
  Insurance products filed as per Guidelines on Product Filing in Health Insurance Business on or
  after 01st October, 2020. All policy contracts of the existing health insurance products that
  are not in compliance with these guidelines shall be modified as and when they are due for
  renewal from 01st April, 2021 onwards." (The text layer reads "01st" as "O 1st".)
* **Clause 9 (p. 2):** "Insurer shall modify the policy wordings of the existing health insurance
  products without any change in UIN to comply with these guidelines."

**Status.** Health MC 2024, Annexure-6, item 19 (Hindi annexure volume, p. 44) lists the circular
as superseded; the Health MC 2024 body held (English 17 pp., bilingual 30 pp.) does not restate it
(RD's search, `reports/review/RD.md`: no "associate(d) medical expenses", "differential billing"
or "proportionate deduction"). Whether the 2024 framework carries the norms elsewhere is **not
checked**: the IRDAI (Insurance Products) Regulations, 2024 and the English annexure volume of the
Health MC 2024 were **not supplied**. A policy wording that carries the clauses binds its own
claims whatever the circular's status.

**What the engine does with each clause (commits 06bfd93, 820c5ef; tests
`tests/test_proportionate_norms_151.py`).**

* **Clause 4, D2.** Default unchanged: when the policy record does not name the spared heads, the
  engine spares pharmacy, consumables, implants and ambulance. The warning now quotes clause 4
  with its page, gives the payable with diagnostics spared as well (as applied, and under clause 4)
  and states clause 8 and the superseded listing. **Parser gap closed:** a wording that carries the
  2020 definition in its negative form ("'Associated Medical Expenses' does not include cost of
  pharmacy and consumables, cost of implants and medical devices and cost of diagnostics", or the
  circular's own "shall not be part of 'associate medical expenses': a. ... b. ... c. ...") now
  gives its spared heads, with page and quote: 20 of the 130 parsed documents (18 of the 110
  standalone hospitalisation products), all four clause 4 heads in all 20 (quotes on their page in
  20 / 20). Inclusive definitions ("shall include Room Rent, ... investigation and diagnostics ...")
  list what is scaled and are not read as spared. RD's "30 of the 110" counted 5 documents the
  parser does not read: three Niva Bupa wordings and Aditya Birla Diamond, whose definitions are
  inclusive and put diagnostics among the scaled heads (so they do not carry the 2020 form), and
  Oriental OSSSP, which spares the same four heads in other words ("this will not be applicable in
  respect of Medicines/Pharmacy/ Drugs, Consumables, Medical Devices/ implants and Cost of
  Diagnostics"), next to a "ratable proportion" clause that the parser's proportionate rule does
  not match (a remaining gap). Standalone products whose wording carries the 2020 definition
  (read), the ICU carve-out or the differential-billing clause: **25 of 110**; with OSSSP, 26
  (`results/review_areg.json` → `wordings`). Of the 18 with spared heads read, 7 also have
  `proportionate_deduction_applies` read as true; for the other 11 the parser does not find the
  proportionate clause itself (six Care wordings and the five Aditya Birla Activ One wordings;
  the reason was not investigated here), so the engine applies
  no proportionate deduction for them at all (a remaining parser gap, generous to the
  policyholder). The heads read are the four the wording names; ambulance, which the default
  spares, is then scaled if billed (the wording's list is taken as complete).
* **Clause 5.** No separate rule: the engine scales only heads outside the spared list, and a
  head named as spared is never scaled.
* **Clause 6, D3.** The claim input `hospital_differential_billing` (RD) is unchanged; the warning
  now quotes IRDAI's clause 6 with its page, then the wordings that carry it.
* **Clause 7.** The ICU charge itself is never scaled (it is capped at stage 3; engine, gate v1 and
  gate v2 all leave the ICU head out of the scaled base; pinned by
  `test_the_icu_charge_itself_is_never_scaled`). An ICU stay above the ICU cap does trigger the
  deduction of the associated heads, because the engine reads the ICU cap as the stay's room cap.
  New policy field `room_rent.proportionate_deduction_on_icu_stay`: False where the wording says
  "Proportionate deductions are not applicable for ICU charges" (parser; 5 of 130 documents, 4 of
  the 110), and then neither the engine nor gate v2 applies it to an ICU stay. When the record is
  silent the engine keeps the deduction, as the Standardization MC 2020 standard product says
  ("Room/ICU/ICCU", p. 121) and as every B3/B7 synthetic contract describes ("the ICU limit
  applies"), and warns with clause 7 and the payable without it. If clause 7 were the default,
  B3 test 16 / 300, dev 6 / 60, hard 8 / 100 and B7 12 / 200 keys would rise (identical in v1,
  v2_wait and v2_both); the keys are not changed.
* **Clause 8.** Every warning that quotes clauses 4, 6 or 7 states the filing and renewal dates
  and the superseded listing.

## 6. A stay with both ward and ICU days

* **No primary-source rule found for combining them.** The only text on the ratio is per room
  type: the standard product scales "in the same proportion as the admissible rate per day bears
  to the actual rate per day of Room Rent/ICU/ICCU charges" (Standardization MC 2020, Section 3,
  Annexure 1, clause 4.1, Note 2, p. 121), and its CIS says "In case Room/ICU/ICCU rent exceeds the
  limits specified the claim shall be subject to the proportionate deduction" (p. 142). Neither
  says which ratio applies, or how two ratios combine, when one stay has both. The June 2020 norm
  (151/06/2020 clause 7, p. 1, "Insurers are not permitted to apply proportionate deduction for
  'ICU charges' as different categories of ICU are not there"; on disk since 28 Nov, §5a; listed as
  superseded in 2024) would imply only the ward ratio scales, but it conflicts with the standard
  product text above. A wording that carries clause 7 is now applied as written (§5a).
* **Decision: limitation recorded, behaviour unchanged.** The engine has one room rate and one
  limit per claim; with `icu_days > 0` it applies the ICU limit to the stated rate
  (`tests/test_engine_icu.py::test_a_mixed_stay_is_treated_as_all_icu__known_limitation`). A4
  enters a mixed bill at the ward rate with `room_days` set to the ward days, which charges the
  ward excess on ward days only, and does not check ICU days against an ICU limit.
  *Since 27 Nov (lead/product):* an **ICU-only** bill is checked against the ICU limit (ICU days
  and rate read from the ICU lines); a mixed bill is still as described here, with a note on
  screen (`tests/test_claim_audit_icu.py`).
