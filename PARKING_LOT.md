# Parking lot

Things worth fixing that are outside the current slice. Each track writes under
its own heading; the owning track decides.

---

## Track A

1. **Engine: a stay with both ward and ICU days is treated as all ICU.**
   `ClaimInput` has one `room_rate_charged` and the engine picks one limit per
   claim. Pinned by `tests/test_engine_icu.py::test_a_mixed_stay_is_treated_as_all_icu__known_limitation`
   (under-deducts ₹9,000 in that example). A split calculation needs the rule
   for which ratio scales the associated charges on a mixed stay, from the
   primary source (IRDAI's standardisation guidelines on proportionate
   deduction), with URL and date. A4 needs this: real bills mix ward and ICU.
   **Looked for, 27 Nov 2026 (lead/engine): no primary-source rule found.**
   The 2020 standard product scales by the ratio of "Room Rent/ICU/ICCU"
   without saying how two ratios combine (193/07/2020 Section 3, Annexure 1,
   clause 4.1 Note 2, p. 121); the June 2020 norm barring proportionate
   deduction on ICU is superseded. Kept as a limitation, behaviour unchanged
   (`docs/REGULATORY_FINDINGS.md` section 6).
   **Status (28 Nov 2026, lead/paper):** kept as a limitation: `docs/LIMITATIONS.md` My policy item 5, My claim item 6(a) and Track B item 11. No primary-source rule found.
2. **V1 coverage score ignores exclusions** because `api/adjudication.build_policy`
   passes an empty list. Applying them moves 24 of 35 scores by 4.00 to 8.33
   points (all through the maternity claim). Waiting for the owner's answer
   (`REPORT_FOR_REVIEW.md`, Track A, question 1).
   **Status (28 Nov 2026, lead/paper):** **fixed** in `a8a7546` (owner's decision, 16 Nov: V1 coverage applies each policy's own exclusions; `reports/V1_exclusions_amendment.md`).
3. **A policy that lists Excl01 but has no PED waiting period parsed** pays a
   pre-existing claim. The engine could warn when a waiting-period code is
   listed and its months are missing.
   **Status (28 Nov 2026, lead/paper):** partly fixed: the personal estimate warns "A waiting period for ... was not read" when Excl01-Excl03 is listed without its months (`82d6c05`, `bima.personal.estimate`); the engine itself still pays. Kept as a limitation: `docs/LIMITATIONS.md` My policy item 3.
6. **Engine default exempt heads omit investigations.**
   `ChargeHead.default_proportionate_exempt()` is pharmacy, consumables,
   implant, ambulance. IRDAI/HLT/REG/CIR/151/06/2020 clause 4 also kept
   "cost of diagnostics" out of associated medical expenses, and clause 7
   barred a proportionate deduction on ICU charges (the engine already leaves
   ICU out). Adding `investigation` to the default is settlement logic:
   waiting for the owner (`REPORT_FOR_REVIEW.md`, Track A, question 5). The
   circular is listed as superseded in the 2024 Master Circular's Annexure-6
   and no replacement text was found, so its present force is unverified.
   **Checked 27 Nov 2026 (lead/engine, L9): not settled; default unchanged,
   the audit keeps stating the range.** The file supplied as the 2020
   product-filing guideline is the 2016 one (IRDA/HLT/REG/CIR/150/07/2016);
   the 2020 one (194/07/2020) is itself superseded (2024 MC Annexure-6 item
   2); the 2020 standard product spares only medicines (193/07/2020 p. 121).
   `docs/REGULATORY_FINDINGS.md` section 5.
   **Status (28 Nov 2026, lead/paper):** kept as a limitation: `docs/LIMITATIONS.md` My claim item 5 (the range is stated). Not settled by L9.
7. **`NON_PAYABLE_AUTHORITY` cites IRDAI/HLT/REG/CIR/193/07/2020**, which the
   2024 Master Circular on Health Insurance Business supersedes (its
   Annexure-6, item 1, per the retrieval of 11 Nov 2026). Find where the
   non-payable lists now live and update the citation every deduction trail
   prints. **Done 27 Nov 2026 (lead/engine, L8(d)):** the 2024 Master Circular
   carries no list, so the trail cites the 2020 Annexure I marked "(2020;
   superseded 2024, no list in the 2024 circular)"; details in
   `bima.engine.claims.NON_PAYABLE_SOURCE`.
   **Status (28 Nov 2026, lead/paper):** **fixed** in `3c1feb5` (L8(d)); the remaining caveat is `docs/LIMITATIONS.md` My claim item 11.
9. **The settlement reader splits a deduction from its reason at the first
   " - "**, which cuts a bill line's own name when that name has a dash
   ("Dengue - conservative management - surgeon fees - non medical
   expenses"). It cost the one miss on A4's test set (C152). Split at the
   last dash, or match the whole text against the bill lines first. Do not
   re-score on A4's test set after fixing.
   **Status (28 Nov 2026, lead/paper):** not fixed (`_split_reason` still splits at the first separator, checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` My claim item 12.
8. **Room lines at more than one rate** (a mid-stay room change) use the
   highest rate for all room days in A4. The engine needs per-segment rooms
   to do better.
   **Status (28 Nov 2026, lead/paper):** kept as a limitation: `docs/LIMITATIONS.md` My claim item 6(c) (as rewritten on lead/product, 27 Nov; item 6 on this branch).
5. **`PolicySpec.cumulative_bonus_pct` means two things.** The wording parser
   fills it with the *accrual rate* ("5% of sum insured per claim-free year",
   45 of 133 specs); the engine adds it to the sum insured as bonus *already
   earned*. Any caller that runs a parsed spec straight through the engine
   credits one year's bonus nobody has. The personal estimate (A2) clears it
   unless the schedule states an accrued bonus. The schema wants two fields:
   a rate and cap on the product, an accrued amount on the customer.
   **Status (28 Nov 2026, lead/paper):** **fixed** in `1e122f9` (16 Nov): `PolicySpec.cumulative_bonus_rate_pct` holds the rate and is never added to the sum insured; `cumulative_bonus_pct` is bonus earned, from a schedule only (45 specs changed; `results/spec_change_16nov_bonus.json`).
4. **Exclusion phrase lists are unscored.** No real claim diagnoses exist to
   measure false positives against. If Track B's award corpus yields
   diagnosis strings with the repudiation ground, score the lists on them.
   **Status (28 Nov 2026, lead/paper):** kept as a limitation: `docs/LIMITATIONS.md` My policy item 6.
9. **MR2, MR8 and MR11 have no planted-mutant test.** The other ten relations
   each kill one in `tests/test_metamorphic.py`. A relation never shown to fail
   could be vacuous. Add one mutant each (found by another session's read of
   the tests, 18 Nov 2026).
   **Status (28 Nov 2026, lead/paper):** not fixed (no MR2, MR8 or MR11 mutant in `tests/test_metamorphic.py`, checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` P1.
10. **The A2 and A4 evals redraw their cases whenever the library changes.**
    `scripts/eval_a2_personal.py` and `scripts/eval_a4_claims.py` pick each
    case's policy with a seeded `random.choice` over the live library, so
    removing three travel specs (a91c075) redrew 6 of 30 A2 users and 56 of
    200 A4 cases, and `random.choice`'s rejection sampling also shifted the
    personal values of A4's C022 to C037. A re-run then mixes data changes
    with rule changes. Pin the drawn `doc_id`s (and personal values) in a
    committed case file and re-draw only on purpose (found by lead/engine,
    27 Nov 2026; `reports/A0b_engine_rules.md` section 1).
    **Status (28 Nov 2026, lead/paper):** not fixed (both scripts still draw with `random`, checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` My claim item 13.
11. **The gate's non-zero floor ignores the deductible.** `gate()` step 4
    flags a payable of 0 on an admissible claim that still has a covered
    head, but a deductible larger than the balance legitimately takes the
    payable to 0. On the frozen benchmark cases this is a false alarm on the
    engine's own answer in **40 of 660** (B3 dev, test, hard and B7; e.g.
    B3-20261112-00017: Excl14 2,500, non-payables 4,350, deductible 66,660,
    payable 0). The count is the same before and after the ambulance rule;
    the synthetic soundness sweep never hits it, so G3 stands. `_has_live_covered_head`
    should return False when the deductible can absorb the whole admissible
    balance (lead/engine, 27 Nov 2026).
    **Status (28 Nov 2026, lead/paper):** not fixed (`_has_live_covered_head` has no deductible test, checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` P2.
12. **The estimate path drops ICU lines from a hospital's written estimate.**
    `bima.personal.estimate._bill_lines` skips every `room` and `icu` line
    ("the room is priced per option"), so an ICU line in a confirmed
    estimate leaves the bill, the payout and "you pay". The claim audit now
    prices ICU-only bills (`tests/test_claim_audit_icu.py`); the estimate,
    the pre-auth pack and the A2 screen do not. Keeping the ICU line as
    billed, and an ICU option against the ICU limit, needs a decision on
    how ICU days appear on the room-options table (lead/product, 27 Nov 2026).
13. **`bima.personal.estimate.inr` truncates paise** (`int(x)`): Rs 19,999.98
    shows as 19,999, not 20,000. Every figure it formats is display text in
    notes and flags, not a number the engine uses; the ICU notes use their
    own formatter with paise (lead/product, 27 Nov 2026).
14. **The Care Supreme spec is read from its Customer Information Sheet**
    (`data/raw/health_wordings/...care-supreme---customer-information-sheet.pdf`),
    not its policy wording: the library has no Care Supreme wording PDF. The
    CIS states the co-pay "as opted" (p. 12) and a 10% co-pay only when
    treatment is taken without first consulting the empanelled practitioners
    (p. 6). Fetch the wording when B4 next collects (lead/product, 27 Nov 2026).

---

## Track B

Items for **Track A** (files Track A owns):

1. **Gate: tighten D_lo when proportionate deduction is determined.** When the
   policy states both that proportionate deduction applies and which heads are
   exempt, the deduction is fixed by the contract, so D_lo could include it.
   That would shrink the 72 room-breach claims' intervals (median width 0.15)
   to near zero and catch over-payment on them. Check soundness with
   `scripts/gate_soundness_sweep.py` before and after. (`src/bima/eval/gate.py`)
   **Status (28 Nov 2026, lead/paper):** not done (`D_lo` still leaves proportionate deduction out, checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` P3.
2. **Engine never reads `spec.exclusions`.** Stage 1 checks waiting periods
   only; the module docstring says it applies exclusions. Either implement or
   correct the docstring. (`src/bima/engine/claims.py`)
   **Status (28 Nov 2026, lead/paper):** **fixed** in `14225bb` (A0.1: the engine reads `PolicySpec.exclusions` at the admissibility stage).
3. **`tests/test_demo_smoke.py` fails when `web/dist/` is not built** (any
   fresh clone or second worktree): `71,750 is not on the rendered page`. It
   passes once `web/dist` exists. Skip with a reason, or build first.
   **Status (28 Nov 2026, lead/paper):** **fixed** in `62ab939` (the rendered-page check skips with a reason when `web/dist` is absent).

Items for **Track B** (later):

4. `scripts/run_b4_scaled.py` keeps only the first three gate violations per
   claim, which made two `reports/05` figures irreproducible. Keep them all on
   any re-run.
   **Status (28 Nov 2026, lead/paper):** not fixed (`reasons[i][:3]` still in `scripts/run_b4_scaled.py`); B4 has not been re-run. Kept as a limitation: `docs/LIMITATIONS.md` P4.
5. `scripts/analyse_a3_life.py` pools three seeds as n = 1,245 in McNemar and
   resamples examples rather than awards; report per-seed or seed-averaged
   tests clustered by award.
   **Status (28 Nov 2026, lead/paper):** not fixed (still pooled McNemar plus a per-seed breakdown, no award clustering). Kept as a limitation: `docs/LIMITATIONS.md` P5.
6. `docs/MODELS.md` is stale on B1 (says BGE-M3 is pending); the B1 module
   docstring says relevance uses outcome at ~9% density (code ignores outcome;
   41.2%).
   **Status (28 Nov 2026, lead/paper):** assigned to the B10 records refresh (the lead's rewrite of the records and the working paper after all merges); still stale on this branch (`docs/MODELS.md` line 279, `bima.models.retrieval` docstring).
   **Status (28 Nov 2026, lead/records, B10):** **fixed**: `docs/MODELS.md` B1 states the BGE-M3 and RRF results (B1-1 to B1-4), and the `bima.models.retrieval` docstring says relevance is graded on grounds only, outcome ignored, density 41.2% (docstring only; no code changed).
7. `scripts/build_award_db.py` parses `cio_books/` and `cio_awards/`, which
   share 70 files; deduplicate by sha256 before parsing (pending the owner's
   answer on deduplication).
   **Status (28 Nov 2026, lead/paper):** **fixed downstream** in `953ee9f` (14 Oct, owner's decision): `scripts/dedupe_awards.py` keeps one record per normalised text, so the shared files' copies are dropped (15,305 distinct awards; HEADLINE `K0`). `build_award_db.py` itself still parses both folders.
8. The synthetic generator's prices are uncited constants while CGHS/PMJAY
   tables sit unused in `data/reference/`; V0 could use them.
   **Status (28 Nov 2026, lead/paper):** the pre-admission estimate (V0) uses the PMJAY HBP 2.0 and CGHS 2020 tables since `01dcfc8`. The generator's prices are still uncited: kept as a limitation, `docs/LIMITATIONS.md` Track B item 9.
9. **V1 step 1 extractor, errors left from sample 3** (`reports/V1_step1_parse.md`):
   "aged 61 years or above" → threshold 61 (should be 60); a list of heads
   proportionate deduction *applies* to read as exempt heads; an "additional
   co-payment" tied to one benefit read as unconditional; "Upto 4 Lakhs Sum
   Insured" sub-limits not recognised as band-dependent. Fix with a regression
   test each, then measure on a fresh sample.
   **Status (28 Nov 2026, lead/paper):** partly fixed: the "additional co-payment" error in `4623d52` (27 Nov). "Aged 61 years or above" (threshold 61) and "Upto 4 Lakhs Sum Insured" still reproduce on this branch; the applies-to list is unconfirmed. Kept as a limitation: `docs/LIMITATIONS.md` P7 (and My policy items 2, 3). The fresh field-precision sample is lead/data's (pre-registered in `6103314`).
10. `wording_parser.EXEMPTION_CUE` misses "shall not be applied"; the published
    "9 of 38 wordings name exempt heads" (`docs/MODELS.md`,
    `data/reference/proportionate_deduction_exemptions.csv`) should be
    re-measured with the corrected cue before it is quoted again.
    **Status (28 Nov 2026, lead/paper):** not fixed (`EXEMPTION_CUE` still misses "shall not be applied", checked 28 Nov). Kept as a limitation: `docs/LIMITATIONS.md` P6 (do not quote 9 of 38).
11. **Engine/schema (Track A):** `Limit` holds one basis, so "2% of SI subject
    to a maximum of ₹5,000" and conditional co-pays (reimbursement only,
    outside network) cannot be represented; the extractor leaves them absent
    with a reason. A `max_amount` on `Limit` would recover the commonest case.
    **Status (28 Nov 2026, lead/paper):** not done (`Limit` has no `max_amount`). Kept as a limitation: `docs/LIMITATIONS.md` My policy item 3 (double caps and conditional co-pays are left absent, with a flag).
