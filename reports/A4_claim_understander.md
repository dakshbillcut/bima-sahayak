# A4 — claim understander and claim writer, from the hospital bill

Track A, 11 November 2026. Branch `slice/A4-claim-understander`.

| | |
|---|---|
| Code | `src/bima/bills/` (`lines.py`, `reader.py`), `src/bima/claims/` (`settlement.py`, `audit.py`, `writer.py`), `src/bima/api/claim.py`; engine: `ClaimInput.room_days` |
| Screen | `web/src/features/claim/` ("My claim") |
| Routes | `/api/claim/bill`, `/settlement`, `/audit`, `/pack` |
| Tests | `test_bill_lines.py` (49), `test_bill_reader.py` (10), `test_claim_audit.py` (34), `test_api_claim.py` (10), `test_claim_writer.py` (13), `test_eval_a4.py` (8), `test_demo_claim.py` (7), five contract tests, two in `test_engine_icu.py` |
| Evaluation | `scripts/eval_a4_claims.py` → `results/a4_claims_eval.json`; the untuned first run is kept as `results/a4_claims_eval_v0_untuned.json` |

Reproduce:

```
python -m pytest tests/test_bill_lines.py tests/test_bill_reader.py tests/test_claim_audit.py tests/test_api_claim.py tests/test_claim_writer.py tests/test_eval_a4.py tests/test_demo_claim.py -v
python scripts/eval_a4_claims.py                 # text reading, seconds
python scripts/eval_a4_claims.py --images        # plus 60 images; needs RapidOCR (BIMA_OCR_VENDOR)
python prototype/app.py                          # http://127.0.0.1:8000/#myclaim, "Load the worked example"
```

**Every bill, person and insurer's letter in this report is synthetic.** The
bills come from the project's generator (`bima.synth.bills`), the letters were
written for this evaluation, and the policies are the real parsed wordings.
The project holds no real hospital bill and no real settlement letter, so
nothing here says how the product does on one.

---

## 1. What it does

After discharge the user gives the final bill (pasted text, a PDF, or a photo),
optionally the insurer's settlement letter, and gets:

1. **The bill as lines to confirm**, with a check that they add up to the
   printed total. A mismatch is shown with its size and never repaired.
2. **What the policy should pay**, from the engine on their own
   `PersonalPolicy` (A2). Each line carries only the deductions that belong to
   it: a non-payable item, the room excess, the proportionate cut on that
   line. Deductions on the claim as a whole (sub-limit, sum insured,
   deductible, co-pay) are listed separately and are not spread over the
   lines to fill a table.
3. **Each insurer deduction as one of three verdicts**: consistent with the
   policy (with the clause), not supported by the policy (the difference and
   why), or unclear (with the document that would settle it).
4. **The amount that may be owed**: engine payable less what the insurer
   paid, with the gate's interval around it.
5. **The claim pack**: IRDAI's Claim Form Part A filled only from known data,
   the form's own check list, and a cover letter. No model writes any of it.
6. **Disputed items for the appeal writer** (A5): the "not supported" rows.

Confirmation is enforced by the API, not left to the screen: `/api/claim/audit`
and `/pack` return `400` for a bill or a settlement not marked `confirmed`.

## 2. Decisions worth knowing

**"Unclear" is a verdict, and a common one.** A "reasonable and customary"
cut, a missing-document cut, an item "not related to the ailment" all turn on
something outside the wording. A non-payable deduction on a line the IRDAI
list matcher did not flag is "not supported" only when the line is plainly a
charge for the treatment itself (a surgeon's fee, a theatre charge); on a
consumable it is "unclear", because the matcher is lexical and can miss.

**The amount owed is not the sum of the "not supported" rows.** The rows are
compared kind by kind. An insurer that over-deducts early takes a smaller
co-pay later, on its own smaller balance, and that co-pay is then
"consistent". The headline figure is engine payable less paid; the screen
shows both and says why they differ.

**A deduction's category comes from its words, not from the request.** A
caller cannot relabel a co-pay as "documents" and have it waved through.

**The insurer's whole-claim rejection is compared too.** Consistent when the
engine also repudiates; not supported when the reason is a waiting period the
dates do not bear out; unclear, naming the proposal form, for non-disclosure.

## 3. Sources, retrieved 11 November 2026

Details, URLs and cautions are in `src/bima/claims/writer.py` (`SOURCES`) and
travel in the API responses.

| Used for | Document | Status |
|---|---|---|
| Claim form Part A | Annexure 30 of the TPA Master Circular, IRDAI/TPA/REG/CIR/130/06/2020 (3 June 2020); first issued in IRDA/TPA/REG/CIR/059/03/2016 | Latest document found that carries the form. The 2024 health Master Circular does not list it as superseded. **Whether anything after 2020 amended the form was not checked.** Field labels were transcribed from scanned pages |
| 15-day settlement sentence in the cover letter | Master Circular on Protection of Policyholders' Interests, 2024, IRDAI/PP&GR/CIR/MISC/117/9/2024 (5 Sept 2024) | Read from the OCR layer of a scan; amendments after January 2025 not checked |
| Note shown beside a proportionate deduction | IRDAI/HLT/REG/CIR/151/06/2020 (11 June 2020), clauses 4 and 7 | **Listed as superseded** in Annexure-6 of the 2024 Master Circular on Health Insurance Business; no replacement text found. Shown as the regulator's norm when policies were filed, with that status, and never used to decide a verdict |

**The plan placed the claim form in "IRDAI's standard health claim form".**
It is not in the 2016 standardisation guidelines or the 2024 Master Circular,
which only point to it; it is in the TPA circulars. Key quotes were
spot-checked by me against the downloaded PDFs' text layers (reference
numbers, "Claims Form Part - A", the clause 4 and clause 7 wording, the
15-day sentence); the form's field list itself was read from page images by a
research sub-agent and not re-read by me label by label.

## 4. A finding about the engine

Where a wording has a proportionate clause and does not list the exempt
heads, the engine's default exempts pharmacy, consumables, implants and
ambulance, and so **scales investigation charges**. Clause 4 of the 2020 norm
above did not allow the cost of diagnostics to be scaled. In the worked
example that is ₹1,600 against the patient.

The default is settlement logic, so it is unchanged, and it is a question for
the owner (`REPORT_FOR_REVIEW.md`). Meanwhile the audit states the rupees at
stake and cites the norm with its status.

## 5. Evaluation

`scripts/eval_a4_claims.py`, seed 20261112 (used by no other experiment). 200
claims. For each: a generated bill, a parsed wording (three strata as in A2)
with personal values, the true settlement from a second calculator that
shares no code with the product, and a synthetic settlement letter built from
the true deductions with faults injected:

- **wrongful** (the policy does not support it), seven kinds: a
  proportionate deduction with no basis, or stretched over exempt heads; a
  room excess with no basis, or overstated; a co-pay at the wrong rate; a
  deductible with no basis; a "non-payable" cut on a medical line;
- **unverifiable**: a "reasonable and customary" or "documents" cut.

**Dev and test.** Cases 1 to 60 are a development set; 61 to 200 the test
set. The insurer phrase bank was written before any run and not edited.

**The confirmation step is not simulated.** Lines go through as read. The
image results are therefore the product with its main safeguard removed.

### 5.1 The first, untuned run (text reading)

Reported because it is the honest picture of first contact with bills the
reader's author had not seen (the generator is Track B's).

| Measure, test set (n = 140) | Untuned |
|---|---|
| Lines found (exact amount, description similarity ≥ 0.8) | 3,381 / 3,508 = 0.964 [0.957, 0.970] |
| Billing head right, on payable lines found | 2,475 / 2,882 = 0.859 [0.846, 0.871] |
| Bills that reconciled | **0 / 140** |
| Policy-should-pay exactly right | **26 / 140 = 0.19 [0.13, 0.26]** |
| Wrongful deductions found | 97 / 124 = 0.78 [0.70, 0.85] |
| Of deductions flagged, truly wrongful | 97 / 98 = 0.99 |
| Amount owed exactly right | 14 / 128; median error ₹1,12,780 |

Zero reconciliation is the reassuring part of a bad table: every one of those
bills would have stopped at the confirmation screen with a mismatch.

### 5.2 What was wrong, found on the 60 dev cases only

Each has a regression test in `tests/test_bill_lines.py` or
`tests/test_claim_audit.py`.

| Fault | Effect |
|---|---|
| "GROSS TOTAL" not recognised as a total | counted as a charge: every bill doubled and none reconciled |
| A line beginning "Total knee replacement - surgeon fees" taken for the total | the largest line on the bill vanished |
| "Discharge: 2024-06-03" read as a charge of ₹3 | bills off by the day of the month |
| Serial numbers ("12  2D Echocardiography") kept in descriptions | non-payable matching and line matching degraded |
| "Bed pan" dropped as if a PAN number | a line lost |
| Generator item names under the wrong head (dressing packs, cannulae, CBC, HbA1c as "other"; "…(mesh) - surgeon fees" as implant) | wrong lines scaled by the proportionate deduction |
| "Policy excess" not recognised as a deductible | wrongful deductibles came out "unclear" |
| "non payable" losing to a room word inside an item's own name | a correct deduction flagged |

Two faults were on the evaluation's side, also found on dev and fixed there:
my text rendering glued the longest item names to their amounts, and the
generator bills "Oxygen mask adult" as payable though "Oxygen mask" is on the
IRDAI list (line 63 of `data/reference/irdai_non_payable_items.csv`). The
product was right about the mask; the truth is corrected by name and the
generator is Track B's to fix.

### 5.3 After those fixes (text reading)

| Measure | Dev (n = 60) | Test (n = 140) |
|---|---|---|
| Lines found | 1,509 / 1,509 | 3,508 / 3,508 [0.999, 1.00] |
| Billing head right | 1,250 / 1,250 | 2,885 / 2,885 [0.999, 1.00] |
| Bills that reconciled | 60 / 60 | 140 / 140 [0.97, 1.00] |
| Policy-should-pay exactly right | 60 / 60 | **140 / 140 [0.97, 1.00]** |
| Wrongful deductions found (recall) | 42 / 42 | **122 / 123 = 0.992 [0.955, 0.999]** |
| Of deductions flagged, truly wrongful (precision) | 42 / 42 | **122 / 122 [0.970, 1.00]** |
| Correct deductions flagged | 0 / 200 | 0 / 451 [0, 0.008] |
| Unverifiable cuts called "unclear" | 12 / 12 | 36 / 36 [0.90, 1.00] |
| Amount owed exactly right | 51 / 51 | 128 / 128 |
| Claims the truth repudiates (all matched) | 9 | 12 |

**How to read 140 / 140.**

1. **The test set was scored twice**, before and after the fixes. The fixes
   came from dev rows only, but the second score is not a first look.
2. **Dev and test come from the same generator and the same phrase bank.**
   The result shows the keyword lists now fit that vocabulary. It does not
   show they generalise; section 5.1 is the better guide to an unseen
   vocabulary.
3. **"Expected" is a second calculator, not a hand check.** One worked case
   is in `tests/test_demo_claim.py`, by hand.
4. Counts differ slightly between 5.1 and 5.3 (124 and 123 wrongful items)
   because correcting the oxygen-mask truth changed some letters.

**The one miss (C152), left unfixed.** The letter line was "Dengue -
conservative management - surgeon fees - non medical expenses". The reader
splits a deduction from its reason at the first " - ", which here cut the bill
line's own name in two, so the deduction was not matched to the surgeon's
line. It was found on the test set, so fixing it and re-scoring would be
tuning on test; it is in `PARKING_LOT.md`.

**Can the evaluation fail?** `tests/test_eval_a4.py` breaks the product five
ways on the dev set and requires the matching measure to move: a line under
the wrong head, the total read as a charge, co-pay deductions unrecognised,
an audit that calls everything consistent, an audit that flags everything.

### 5.4 Reading images (OCR), three scan qualities

The first 20 test cases (C061 to C080), each rendered by R7's renderer in one
of its three layouts and four fonts and degraded to R7's three qualities: 60
images. OCR is RapidOCR 1.4.4 on CPU, rows grouped after deskewing. Not all
200 cases: OCR took about 37 seconds an image on this machine. **Nobody
confirms the lines**; they go to the engine as read. Nothing was tuned on
these images.

| Measure (n = 20 bills each) | Clean | Scan | Poor |
|---|---|---|---|
| Lines found | 490 / 490 | 487 / 490 = 0.994 | 479 / 490 = 0.978 |
| Billing head right, on payable lines found | 399 / 404 = 0.988 | 368 / 403 = 0.913 | 375 / 394 = 0.952 |
| Spurious lines | 14 | 18 | 17 |
| Bills that reconciled | 6 / 20 [0.15, 0.52] | 5 / 20 [0.11, 0.47] | 8 / 20 [0.22, 0.61] |
| Policy-should-pay exactly right | **5 / 20 [0.11, 0.47]** | **3 / 20 [0.05, 0.36]** | **4 / 20 [0.08, 0.42]** |
| Wrongful deductions found | 16 / 17 | 11 / 17 | 15 / 17 |
| Of deductions flagged, truly wrongful | 16 / 17 | 11 / 11 | 15 / 16 |
| Amount owed exactly right | 5 / 20 | 3 / 20 | 5 / 20 |
| Median error in amount owed | ₹97,987 | ₹1,07,436 | ₹2,176 |

**What this says.**

1. **From an image, without the confirmation step, the payout is right for
   about one bill in five.** The same 20 bills as text are 20 of 20. Nearly
   every line is found; a few spurious or altered rows per bill are enough to
   move the total.
2. **Even a clean render fails**, so this is not mainly about scan quality.
   The image layouts (R7's grouped layout with section headings and
   subtotals, and its dotted leaders) differ from the plain text table the
   reader was developed on. The cause was not investigated, because these are
   test cases.
3. **Reconciliation catches most of it, and not all.** Of the 60 images, 41
   failed to reconcile and would have stopped at the confirmation screen.
   But **10 reconciled and still gave the wrong payout** (clean 2, scan 3,
   poor 5): the amounts added up while a line sat under the wrong head or a
   non-payable item's name was misread. Reconciliation checks amounts only.
   This is the case the user's line-by-line check exists for, and the reason
   the product must not be used on a photographed bill without it.
4. The intervals are wide: 20 bills per quality.

Whether the user's confirmation step repairs these in practice was not
measured; it needs people.

## 6. Not done

| | |
|---|---|
| All 200 cases as images | 60 images only: OCR took about 37 s an image here |
| Track B's B7 reader benchmark | Not ready. RapidOCR (R7's engine) is used meanwhile; `NEEDS-B` |
| Settlement letters as images | Letters were evaluated as text only |
| Real bills and real letters | None exist in the project |
| The appeal writer taking the disputed items (plan step 6, last sentence) | A4 produces `disputed_items` and `offer_appeal`. Wiring them into the fact sheet is in A5, which a second Track A session is doing |
| DOCX or PDF of the claim form | The form is returned as fields for the screen; export comes with A5's export library |
| ICU days against the ICU limit; room lines at two rates | Paid as billed, with a note. Engine limitation |
| Category subtotals checked against their lines | Subtotals are read and kept apart; only the grand total is reconciled |
| Fixing the C152 splitter fault | Found on test; left for a later change that is not scored on this set |
