# A0 — engine fixes

Track A, 11 November 2026. Branch `slice/A0-engine-fixes`.
Code: `src/bima/engine/exclusions.py` (new), `src/bima/engine/claims.py`,
`src/bima/schemas/claim.py`, `src/bima/eval/metamorphic.py`.
Tests: `tests/test_engine_exclusions.py` (44), `tests/test_engine_icu.py` (7),
`tests/test_metamorphic.py` (16, was 11).

Reproduce everything below:

```
python -m pytest tests/test_engine_exclusions.py tests/test_engine_icu.py tests/test_metamorphic.py -v
python scripts/verify_silent_bugs.py
```

**No existing headline number moved.** Measured, not assumed; see section 4.
One number *would* move if the owner says yes; see section 5.

---

## 1. The engine now reads `PolicySpec.exclusions`

Stage 1 checked waiting periods only. A policy that excludes maternity paid a
maternity claim in full, and the module's own docstring said otherwise.

An exclusion now repudiates a claim when **both** hold:

1. the policy lists it, and
2. the claim's facts trigger it: a whole-word phrase in the diagnosis, or a
   fact stated in the new `ClaimInput.asserted_exclusions`.

The ground cites the clause and page the parser recorded, in the same
`ExclNN: ...` form the waiting-period grounds already used.

| Codes | How they are decided |
|---|---|
| Excl01, Excl02, Excl03 | Waiting periods. `waiting_periods` decides them, as before. The parser marks all 1,638 parsed exclusions `permanent=True`, including these three, so the engine uses the reference table's `kind` and ignores that flag for standard codes. Trusting it would bar a pre-existing condition for ever |
| Excl05, 06, 07, 08, 12, 13, 15, 17, 18 | A phrase in the diagnosis (for example "bariatric", "ivf", "caesarean") |
| Excl04, 09, 10, 11, 16 | A stated fact only. Whether an admission was *primarily* for evaluation, or the insured a *professional* in a sport, is not something a diagnosis string establishes |
| Excl14 (dietary supplements) | Removes a line at stage 2, not the claim. A non-payable line whose reason names `Excl14` gets its own step citing the policy's clause |
| Product-specific exclusions | The exclusion's own title in the diagnosis. A time-bound one is **not** applied, with a warning: the schema has no duration for it |

Three decisions inside this, each with a test:

- **An exclusion the policy does not contain cannot repudiate.** Asserting
  Excl09 against a policy that does not list it pays the claim and warns.
  That is the insurer's commonest overreach and the product must not copy it.
- **Conditional exclusions say what lifts them.** Excl06 (BMI criteria),
  Excl08 (reconstruction after accident, burns or cancer), Excl15 (7.5
  dioptres or more) and Excl18 (a maternity benefit on the schedule). The
  engine cannot see a BMI, so it applies the exclusion, prints the carve-out,
  and `ClaimInput.exclusion_exceptions` lifts it. Excl08 is also lifted by
  `is_accident`.
- **Excl18 gives way to a maternity waiting period.** A waiting period means
  the product covers maternity once it is served. Ectopic pregnancy never
  triggers Excl18; the standard wording carves it out by name.

Known answers: 44 tests, at least one for each of the 18 codes, all of which
appear in the parsed specs (81 to 97 of 133 specs per code).

**What this does not do.** The phrase lists are narrow on purpose. A missed
exclusion over-states the payout; a false one tells someone their claim is
not covered when it is. Bare "obesity" is not a trigger, because it appears as
a comorbidity on claims that have nothing to do with weight-loss surgery.
Assumed, not measured: the lists have not been scored against real claim
diagnoses, because the project has none.

## 2. Four metamorphic relations: MR4, MR5, MR9, MR13

The plan named thirteen; the code had nine. All four are true for a correct
engine in the form below, so none needed a "false for a correct engine" note.
Two had to be stated more narrowly than their names suggest, and the reason is
in each docstring.

| | Relation | The mutant it kills |
|---|---|---|
| MR4 | Deleting a payable line of amount *a* lowers the payable by 0 to *a* | A fee of ₹500 per bill line. Passes MR1 and MR7: neither changes the line count |
| MR5 | With every cap lifted, the payable is the sum of each billing head's own payable | A 2% cut when more than two heads are billed together |
| MR9 | A deductible *D* lowers the payable by *D* × (1 − co-pay), never more | The deductible taken after the co-pay: costs exactly *D*, inside every bound |
| MR13 | A bill split into two claims never draws more than the sum insured, never less than the unsplit claim, and the same when the sum insured is ample | An engine that ignores `sum_insured_already_used` |

**MR13 does not claim equality under a scarce sum insured**, and a correct
engine would fail it if it did. Utilisation counts what the insurer paid,
which is net of co-pay. An unsplit claim that hits the ceiling gets ceiling ×
(1 − co-pay); a split one can lawfully draw the rest. MR5 and MR13 lift the
room cap, deductible and sub-limits because those act per claim.

Pass counts on the engine (measured; `python -m pytest tests/test_metamorphic.py`
and the loop in section 4):

| Corpus | MR4 | MR5 | MR9 | MR13 | The other nine |
|---|---|---|---|---|---|
| 200 claims, seed 11 | 200/200 | 200/200 | 200/200 | 200/200 | unchanged: all pass; MR8 41/41 (159 skipped), MR10 176/176, MR11 81/81 |
| 300 claims, seed 7 | 300/300 | 300/300 | 300/300 | 300/300 | all pass; MR8 53/53, MR10 273/273, MR11 150/150 |

The new relations are appended to `RELATIONS`, so the first nine keep their
order and their draws from the shared random stream.

One existing test asserted exactly nine relation ids. It was corrected in its
own commit, as the plan requires.

## 3. The ICU path is under test

Track B's finding 9: the synthetic generator never sets `icu_days`, so the
ICU branch ran in one unit test across the whole project. Seven tests now,
six hand-computed: a percent-of-sum-insured ICU cap, excess plus proportionate
scaling (₹1,35,000 billed → ₹1,00,000.02), the ward cap not applied to ICU,
co-pay order, the gate accepting the engine, and all thirteen relations on 16
ICU claims.

**A limitation, pinned by the seventh test.** The engine has one room rate
and one limit per claim. A stay with both ward and ICU days is treated as all
ICU. In the test's example that under-deducts by ₹9,000. A split calculation
needs the rule for which ratio scales the associated charges on a mixed stay,
and that has to come from the primary source (BUILD_PLAN rule 6), not from
memory. It is in `PARKING_LOT.md`; A4 will need it, because real bills mix
ward and ICU days.

## 4. Did any number move?

Checked three ways.

| Check | Result |
|---|---|
| Every experiment spec (`spec_for`, the API's `build_policy`, the demo) has an empty exclusion list | By construction nothing can fire; `test_an_empty_exclusion_list_changes_nothing` |
| `scripts/make_fixtures.py` re-run, then `git diff` on `web/fixtures/` | No content change beyond the provenance stamp |
| `scripts/run_policy_scores.py` re-run, coverage compared policy by policy | **133 of 133 identical** |
| Full suite | 957 passed, 14 skipped (was 901 before A0; the skips are data not present in this clone) |
| `scripts/verify_silent_bugs.py` | **22 of 22** reverts caught, including the new one for exclusions |

## 5. A number that would move, and has not been moved

The V1 coverage score builds its policies through `build_policy`, which passes
an empty exclusion list, so the scores still pay the basket's maternity claim
on policies that exclude maternity. `docs/SCORES.md` calls that claim
"maternity cover, usually excluded".

Measured (not applied): if the score used each policy's own exclusions,
**24 of the 35 coverage-scored policies would change**, every one through the
maternity claim (Excl18), each falling by **4.00 to 8.33 points**.

This is a change to a published number, so it is a question for the owner in
`REPORT_FOR_REVIEW.md`, with a recommendation to apply it.
