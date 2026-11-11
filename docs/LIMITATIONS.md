# Limitations

What the product does not do, or does only under conditions a user should
know. Each track adds under its own heading. A limitation leaves this file
only when a test shows it is gone.

---

## Track A

### The personalised estimate ("My policy", A2)

1. **It is an estimate of how the policy's clauses apply to an expected
   bill.** The hospital's final bill and the insurer's assessment decide the
   real figure. Every response says so.
2. **The policy rules come from a wording parsed by rules, not read by a
   person.** Field precision on a sample of 50 was 0.92 [0.81, 0.97]
   (`reports/V1_step1_parse.md`). A misread rule gives a wrong estimate with a
   real clause cited next to it.
3. **Parts of real wordings are not in the parsed form at all**, and the
   estimate does not apply what it cannot read. It says so with a flag where
   it can tell:
   - the list of conditions under a specified-disease waiting period (empty in
     all 74 parsed wordings that have one);
   - waiting-period lengths in wordings where only the exclusion code was
     found;
   - a co-pay that applies only outside the network, or only on reimbursement;
   - "2% of sum insured subject to a maximum of ₹5,000" style double caps;
   - disease-wise sub-limits that vary by sum-insured band.
4. **The schedule reader has never seen a real customer schedule.** It was
   written against three layouts invented for the evaluation. It shows the
   page and line for every value so the user can check, and a value read two
   different ways is not used until the user chooses.
5. **A stay with both ward and ICU days is priced as all ICU.** See
   `PARKING_LOT.md`, Track A, item 1.
6. **Exclusions are matched by narrow phrase lists**, never scored on real
   claim diagnoses (the project has none). A missed exclusion over-states the
   payout.
7. **The library is the 133 wordings parsed so far**, not the market. A policy
   that is not in it cannot be estimated unless its wording is uploaded, which
   needs a package the laptop demo does not install.
8. **Uploaded documents are read in memory and not stored.** There is no
   opt-in to store them yet, so nothing persists between visits: the browser
   holds the state for the session.

### The claim understander and writer ("My claim", A4)

1. **It has never read a real hospital bill or a real insurer's letter.**
   Every measurement is on synthetic bills from the project's own generator
   and synthetic letters written for the evaluation. Real bills have layouts,
   stamps, handwriting and abbreviations it has not seen. The user confirms
   every line before anything is computed, and that step is the safeguard;
   the API refuses unconfirmed input.
2. **"Not supported by the policy" means not supported by the policy as
   parsed.** If the parser missed a co-pay or a sub-limit, a deduction the
   insurer made correctly will be called unsupported. The result is a basis
   for a question to the insurer, and the screen says so.
3. **Many deductions come out "unclear" by design**: reasonable-and-customary
   cuts, missing documents, items "not related to the ailment", and
   non-payable deductions on consumables the IRDAI list matcher did not flag.
   The product names the document that would settle each; it does not judge
   them.
4. **Billing heads and insurer wording are recognised by keyword lists.** The
   lists were extended on a development set drawn from the same generator as
   the test set, so the test result shows they fit that generator's
   vocabulary, not that they generalise. An unrecognised line is "other"; an
   unrecognised deduction is "unclear".
5. **The engine's default for a proportionate deduction scales investigation
   charges** when the wording does not list exempt heads. IRDAI's 2020 norm
   (IRDAI/HLT/REG/CIR/151/06/2020, listed as superseded in 2024, replacement
   not found) kept diagnostics out. The audit states the rupees at stake; the
   default itself is unchanged pending the owner's decision.
6. **ICU charges are paid as billed.** ICU days are not checked against the
   ICU limit, and a bill with room lines at more than one rate uses the
   highest for every room day.
7. **Scanned bills need an OCR engine the laptop demo does not install.**
   Without it the product says so and takes a text PDF, pasted text or typed
   lines. Which OCR reader is best is Track B's B7; RapidOCR is used
   meanwhile.
8. **The claim form's field labels were transcribed from scanned pages** of
   IRDAI's circular, and whether a circular after 2020 amended the form was
   not checked. Part B (the hospital's part) is not produced. The cautions
   are shown with the form.
9. **The cover letter is a fixed template.** It quotes the 15-day settlement
   sentence from the 2024 Policyholders' Interests Master Circular, read from
   the OCR layer of a scan; amendments after January 2025 were not checked.

### To be added with A1 (the advisor)

A public launch of a feature that helps choose a policy needs legal review or
a licensed partner. The advisor will say on screen that it is decision
support, not a recommendation by a licensed adviser (November plan, section
1.2 rule 3). Recorded here now so it is not forgotten; the full entry is
written when A1 is built.

---

## Track B

_Track B writes here._
