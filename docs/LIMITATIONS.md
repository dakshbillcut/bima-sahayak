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

### To be added with A1 (the advisor)

A public launch of a feature that helps choose a policy needs legal review or
a licensed partner. The advisor will say on screen that it is decision
support, not a recommendation by a licensed adviser (November plan, section
1.2 rule 3). Recorded here now so it is not forgotten; the full entry is
written when A1 is built.

---

## Track B

_Track B writes here._
