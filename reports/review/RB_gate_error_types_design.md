# Gate on realistic error types: design (fixed before running)

Examiner finding B4 (28 Nov 2026 review). Agent RB. Written and committed
before the script is run. No API calls, no GPU, cost $0.

## Question

The reported gate test (`results/gate_study.json`, report section 7.4)
perturbs a correct payout by a scalar (plus or minus x%). Real drafting
errors are structural: a wrong room limit, a missed exclusion, a wrong
stage order, a missed sub-limit. How often does the gate flag a payout
produced by each such error, and how often does it flag a correct payout?

## Claims and reference

* The 300 claims of the locked B3 test set (`data/benchmarks/b3/test.json`,
  sha256 locked in `results/b3_sets.json`). Synthetic bills, varied synthetic
  policies.
* Reference payout P = the **current** engine (`bima.engine.claims.adjudicate`,
  with the medical disease matching and the ambulance rule) on the stored
  policy and claim. It differs from the frozen v1 key on some claims; the
  script reports how many. The frozen keys are not changed.
* The gate is `bima.eval.gate.gate` as committed, called with the **original**
  policy and claim and the wrong payout, and no line items (as in section 7.4
  and in the demo). "Caught" means `gate(...).flagged`.

## Error types

Each type makes a wrong payout W by running the engine on a mutated input
(or, for stage order, by recomputing stages 5 to 8 in another order). A claim
counts for a type only if the mutation applies and |W - P| > Rs 1; the rest
are reported as "no change". Types are reported one by one, never pooled
into a single detection rate.

| ID | Error | How W is made | Expected direction |
|---|---|---|---|
| T01 | Wrong room category: treated as within entitlement | ward and ICU limits set to no limit | over |
| T02 | Wrong room category: ICU limit used for a ward stay or the ward limit for an ICU stay | ward and ICU limits swapped | either |
| T03 | Missed exclusion or waiting period | waiting periods and listed exclusions removed, asserted exclusions cleared (claims the engine repudiates) | over |
| T04 | Wrongful repudiation | W = 0 on an admissible claim with P > 0 | under |
| T05 | Missed line-level policy exclusion (Excl14 supplements paid) | those lines made payable | over |
| T06 | Non-payable items paid | IRDAI-list lines made payable | over |
| T07 | Missed proportionate deduction | proportionate deduction set to not apply | over |
| T08 | Proportionate deduction applied to exempt heads | exempt-head list emptied | under |
| T09 | Missed sub-limit | sub-limits removed | over |
| T10 | Missed co-payment | co-payment removed | over |
| T11 | Co-payment condition ignored (age-conditional co-pay applied to everyone) | applies_when set to always | under |
| T12 | Missed deductible | deductible removed | over |
| T13 | Deductible applied twice | deductible doubled (the same as deducting min(d, balance) twice) | under |
| T14 | Prior use of the sum insured ignored | sum insured already used set to 0 | over |
| T15 | Cumulative bonus ignored | bonus removed | under |
| T16 | Stage order: co-payment before deductible | stages 5, 6, 8, 7 | either |
| T17 | Stage order: co-payment before sum-insured cap | stages 5, 8, 6, 7 | either |
| T18 | Stage order: deductible before sub-limit and sum-insured cap | stages 7, 5, 6, 8 | either |
| T19 | One payable bill line missed (seeded choice) | one non-room payable line removed | under |
| T20 | One payable bill line counted twice (seeded choice) | one non-room payable line duplicated | over |

Stage-order types use a re-implementation of stages 5 to 8 that starts from
the engine's balance after stage 4. Before use it must reproduce the engine
on every payable claim in the canonical order 5, 6, 7, 8; the script records
the count, and stage-order rows are reported only if it does so on all of them.

Seed for T19 and T20: 20261128 (one `random.Random` per claim, seeded with
the seed and the claim index). All other types are deterministic.

## Outputs

`results/gate_error_types.json`, written with `bima.runprov.write_json`:

* per type: claims where it applies, claims where W changed, caught, missed,
  miss rate with a Wilson 95% interval, over/under counts, median |W - P| as a
  share of P, and which gate check fired (bound, repudiation, zero floor);
* **controls**: false alarms of the gate on the 300 unmutated engine answers,
  with a Wilson interval and the violation that fired;
* **scalar block**: the section 7.4 perturbations (-100, -50, -10, -1, +1,
  +10, +50, +100%) on the same 300 claims, so the scalar and the structural
  results sit on the same claims;
* interval width (share of the bill) and the position of P inside the
  interval on these claims.

No hypothesis test is planned. The numbers describe the committed gate on
one synthetic generator; they are not deployment estimates.
