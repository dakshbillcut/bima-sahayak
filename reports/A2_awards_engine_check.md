# A2: the settlement engine on real health Ombudsman awards

Examiner finding A2 and viva question 2 ("Why weren't the health awards used to test the engine?").
Agent RAW, branch `lead/rawards`, 28 Nov 2026. Cost USD 0 (no API call, no model, no GPU).

- Design, committed before any sampled award was read: `reports/review/A2_design.md` (commit `6797435`).
- Sample: `results/a2_award_sample.json` (`scripts/a2_draw_award_sample.py`, seed 20261128; S1 and S2 at `b917c9a`,
  S3 at `40236ae`).
- Reading of every award, each value with a verbatim quote: `data/manual/a2_awards/extraction.json` (384 quotes,
  all found in the award text by the script).
- Engine runs and statistics: `results/a2_awards_engine_check.json` (`scripts/a2_awards_engine_check.py`, run at
  `8ef3516`; inputs hashed: awards.jsonl `ec1a909cc828aad9`, awards_recent.jsonl `a305f9ac4b954fda`, sample
  `cbc0ca0765c48c3f`, reading `b948566b18544fe0`, FHO spec `4fb61cd017c6b668`). Tests:
  `tests/test_a2_awards_engine_check.py` (3 pass).

Real award figures throughout; no synthetic bill is used here.

## Sample

| Stratum | Frame | n | Draw |
|---|---|---|---|
| S1 corpus-wide | all 3,254 health awards | 30 | `Random(20261128)` |
| S2 deduction-mention | 581 health awards whose text matches the deduction regex | 20 | `Random(20261129)` |
| S3 extension | same frame, minus S1 and S2 | 30 | `Random(20261130)`; drawn because S1 + S2 gave 7 awards in class a or b, under the design's 10 |

## What the awards state

| Class | S1 (30) | S2 + S3 (50) | All (80) |
|---|---|---|---|
| a: inputs sufficient for the disputed deduction | 0 | 4 | 4 |
| b: one deduction isolable | 1 | 6 | 7 |
| b_gate: waiting-period gate runnable from stated dates and periods | 2 | 0 | 2 |
| c1: question of fact or medical judgement | 13 | 4 | 17 |
| c2: procedural (late filing, documents, network hospital) | 3 | 2 | 5 |
| c3a: amounts stated, rule not encoded in the engine (reasonable and customary, package rate, minimum stay, cash payment) | 0 | 13 | 13 |
| c3b: amounts stated, rule, rates or bill heads not stated | 5 | 14 | 19 |
| c4: settled by mediation or no figures | 2 | 2 | 4 |
| c5: group scheme closed without a quantitative award | 1 | 0 | 1 |
| c6: several awards merged in one corpus record | 3 | 5 | 8 |

- Reconstructible (a or b): **1 of 30 corpus-wide (3.3% [0.6, 16.7])**, 3 of 30 counting the two gates
  (10.0% [3.5, 25.6]); **10 of 50 in the deduction-mention frame (20.0% [11.2, 33.0])**; 11 of 80 overall.
  Wilson 95% intervals.
- Six near misses (c3b) state the rule and the SI but lack one figure: the claimed amount, the room rate or the
  days, or the amount of a second deduction.
- No award states a UIN (regex `[A-Z]{7}\d{5}V\d{6}`: 0 of 80). 67 of 80 concern the four public-sector insurers;
  75 of 80 come from the 2005 to 2014 Mediclaim award books. 14 are against an insurer with any spec in the
  130-spec library; one names a library product (Star Family Health Optima), and the library holds a later
  version (SHAHLIP26046V092526) than the 2020-21 policy in the award.
- Side finding on the corpus: 8 of 80 sampled records (3 of 30 corpus-wide, 10.0% [3.5, 25.6]) hold several
  awards in one record (one holds 104). The K0 count of 3,254 health awards counts records, not awards.

## Engine runs (11 money runs, 2 gate runs)

Agreement is within Rs 1 for money and the same outcome for gates. Library spec when the product matched (one
award); otherwise an award-stated spec holding only the terms the award quotes.

| Award | Quantity | Engine | Insurer | Ombudsman | Agrees with |
|---|---|---|---|---|---|
| 982f48a4dfe25371 | payable, two cataract surgeries, cap Rs 24,000 each | 48,000 | 48,000 | 48,000 | both |
| ba79110f577f472d | payable after SI cap (old SI 90,000 + 5% bonus) | 94,500 | 94,500 | 94,500 | both |
| 45c35870c9f023d5 | payable after SI cap (50,000 + 20% bonus) | 60,000 | 65,000 | 65,000 | neither |
| 1516747a96ffe2cf | room-rent excess (1% of SI, 2 days) | 15,000 | 15,000 | 0 | insurer |
| 5b115be5965d65ec | hospital service-charge line | 0 | 10,346 | 0 | Ombudsman |
| 41bf1168506165bf | room-rent excess, library spec (primary) | 0 | 99,000 | 99,000 | neither |
| 41bf1168506165bf | same, award-stated Rs 5,000 a day (secondary) | 99,000 | 99,000 | 99,000 | both |
| 6db76f579430a29c | deducted for 7 listed items and ambulance | 3,600 | 31,390 | 4,990 | neither |
| 7150f5a70a55b5f8 | payable after the cancer cap | 249,568 | 200,000 | 249,568 | Ombudsman |
| 7e38e771d28518f4 | hospitalisation part under the hysterectomy cap (20% of SI) | 20,000 | 20,000 | 30,000 | insurer |
| 27b33bcdf3568718 | payable after the 10% co-pay | 24,000.30 | 24,000 | 40,000 | insurer |
| 2f1890ab7b7e8cf0 | payable after deductions and the 20% co-pay | 35,880.80 | 32,501 | 35,881 | Ombudsman |
| 1ef5f2dbe7fb7cce | gate: 30-day initial waiting period | payable | repudiated | repudiated | neither |
| 2745df10d85b1808 | gate: pre-existing-disease exclusion, 4 years | payable | repudiated | payable | Ombudsman |

- Money runs (primary, n = 11): engine = insurer **5 of 11 (45.5% [21.3, 72.0])**; engine = Ombudsman **5 of 11
  (45.5% [21.3, 72.0])**; insurer = Ombudsman 4 of 11 (36.4% [15.2, 64.6]).
- Gates (n = 2): engine = insurer 0 of 2; engine = Ombudsman 1 of 2.
- ICICI Lombard items (6db76f579430a29c, 8 items): engine = insurer 2 of 8, engine = Ombudsman 5 of 8.

Agreement is weak evidence even where it occurs. In six of the agreeing runs the engine applies one stated cap
or percentage to stated figures (982f48a4dfe25371, ba79110f577f472d, 1516747a96ffe2cf, 7e38e771d28518f4,
27b33bcdf3568718, 2f1890ab7b7e8cf0). In two it pays because no rule matched (5b115be5965d65ec, 7150f5a70a55b5f8).
In two the input that decided the case was a reading the award supplied: the old SI (ba79110f577f472d) and the
Ombudsman's 4-year reading of clause 4.1 (2745df10d85b1808).

## Every disagreement, with the award's words and the driver

| Award | Against | Award quote | Driver |
|---|---|---|---|
| 45c35870c9f023d5 | both | "S.I at the time of hospitalization, 50,000/-+ 20% C.B is eligible"; paid "Rs.65,000/-" | missing input: the stated rule gives 60,000, not the 65,000 paid and upheld; the bonus basis that would give 65,000 is not stated |
| 1516747a96ffe2cf | Ombudsman | "complainant had paid room rent less than 1% of the sum insured because of allowance of subsidy on the room rent by the hospital entire claim amount is payable" | fact finding: with the Ombudsman's fact as input the engine pays the full 55,303, as the Forum did |
| 5b115be5965d65ec | insurer | "being the 15% Service Charges levied by the Hospital" | regulatory version and missing input: the 2007 award predates the IRDAI list; List I covers "service charges where nursing charge also charged" and the award does not say whether nursing was billed. The engine pays the line because its matcher finds no item, not because it tested the condition |
| 41bf1168506165bf | both (library spec) | "a limit of INR 5,000 per day towards room rent, boarding and nursing expenses" | policy version: the library's current CIS states no room-rent limit. Food (Rs 5,000) is also paid by the engine; the insurer and Forum treated it as boarding inside the room cap |
| 6db76f579430a29c | insurer | "As per COVID Package rates of the General Insurance (GI) Council applied" | insurer practice the engine does not encode (infection control 4,000, DMO 17,500, PPE per-day rate 4,900), which the Forum reversed |
| 6db76f579430a29c | Ombudsman | "the RI has rightly disallowed an amount of INR 1,490 towards non-payable items" | input classification: the lexical matcher misses MRD charges, N-95 mask and Respirometer (List I "Medical records", "Mask", "Spirometre"), Rs 1,390. With those three marked by reading List I the engine deducts 4,990, the Forum's figure |
| 7150f5a70a55b5f8 | insurer | "the treatment was restricted to Radiotherapy and Chemotherapy and no surgery was involved" | engine rule difference: the cap's scope turned on the treatment, which the claim input does not carry; with the sub-limit named "cancer" rather than "cancer surgery" the engine pays 200,000 |
| 7e38e771d28518f4 | Ombudsman | "an ex-gratia amount of Rs.10,000/- over and above the amount already settled" | Ombudsman discretion (ex gratia) |
| 27b33bcdf3568718 | Ombudsman | "they have suggested maximum Rs40000/-" | Ombudsman discretion and regulatory guidance: the Forum set aside the reasonable-and-customary cut and used a Rs 40,000 ceiling from IRDAI guidance. Entered as a sub-limit, the engine gives 36,000, because it caps before the co-pay and the Forum applied the co-pay first |
| 2f1890ab7b7e8cf0 | insurer | "the company had paid only sum of Rs. 32501" | missing input: the insurer's computation is not in the award |
| 1ef5f2dbe7fb7cce | both | "insured first consulted Dr. Mukund B. Jani of Shriji Hospital on 03-09-2009" | engine rule difference: the engine tests the admission date (50 days after cover); the clause as applied tests when the illness was contracted (20 days after cover) |
| 2745df10d85b1808 | insurer | "The claim was rejected under 4.1 clause of the policy." | policy interpretation: the insurer read the exclusion of a disclosed condition as permanent |

Drivers over the 12 disagreement rows: missing input 2, regulatory version with missing input 1, Ombudsman
discretion 2, engine rule difference 2, policy version 1, fact finding 1, insurer practice not encoded 1,
non-payable matcher vocabulary 1, policy interpretation 1.

## Why the awards cannot serve as a reference set

1. They rarely state the inputs. The engine needs the bill by head, the room rate and days, and the policy's
   terms. Most awards are one-paragraph digests that give the claimed and paid amounts and a clause number
   ("as per clause 3.13") without the rule or the heads (c3b, 19 of 80).
2. Most disputes are not computations: fact or medical judgement (c1, 17), procedure (c2, 5), or rules the
   engine does not encode, chiefly reasonable-and-customary charges (c3a, 13).
3. The policies are not in the library. No award states a UIN; 67 of 80 concern public-sector Mediclaim versions
   from 2005 to 2014; the one library match is a later version, and with it the engine disagrees.
4. Where a figure can be recomputed, the Ombudsman often departs from the policy arithmetic on purpose (ex gratia,
   a tariff or guideline ceiling, a fact finding), so the awarded figure is not a policy-arithmetic reference.

The awards are useful as stress cases: they show four classes of rule the engine lacks (waiting periods on an
enhanced SI, onset-date waiting periods, treatment-scoped sub-limits, reasonable-and-customary limits), one
stage-order question (cap before or after co-pay), and three vocabulary gaps in the non-payable matcher.
