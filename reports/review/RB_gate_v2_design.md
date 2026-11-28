# Gate zero-floor fix and gate v2: design amendment (fixed before running)

Amends `reports/review/RB_gate_error_types_design.md` (commit `ac95fd5`).
Lead's request of 28 Nov 2026 after the RB review. No API calls, no GPU, $0.
Written and committed before the code change and before any v2 run.

## 1. Zero-floor fix (gate v1, the product gate)

Defect (`docs/LIMITATIONS.md` P2): the gate's zero-payout check flags a payout
of 0 on an admissible claim with a covered head, even when the deductible
absorbs the whole balance, so the engine's correct 0 is flagged (24 of the
300 B3 test claims).

Fix: a payout of 0 is accepted when the policy has a deductible and the
smallest payout any reading of the policy allows (the lower end of the
interval before the rounding allowance, computed as in section 2 below) is at
most Rs 0.02. Nothing else in v1 changes: `deduction_interval` and the bound
checks are untouched.

Re-runs that must show **no change** (claims have no deductible): the gate
study (G1, G2, G4, G5), the two control sweeps (G3), and B4-1/B4-2 (the
stored B4 drafts re-checked with the fixed gate; the stored flags are the
baseline). Expected change: B3 test false alarms 24 → 0. The 20 error types
are re-run with the fixed v1 (T04 and T13 can move, because they were caught
by the zero check).

## 2. Gate v2 (a separate mode; v1 stays the default and reproducible)

`gate(..., version=2)` and `deduction_interval_v2`. v1 result files are not
overwritten. The changes, each sound relative to the engine:

* **Sub-limits:** only those whose condition matches the claim's diagnosis
  under the engine's matcher (`bima.engine.disease_synonyms.condition_match`,
  kind "sub_limit"), applied in policy order to the running balance, **in both
  bounds**. (Lead's request named D_hi; a matched sub-limit is certain to
  apply, so it also belongs in D_lo, and without it a missed sub-limit, an
  overpayment, cannot be caught.)
* **Proportionate deduction:** when the policy states that it applies and
  states the exempt heads, it is fixed: the same amount, computed as the
  engine does (ratio rounded to 6 places, room and ICU heads excluded, the
  policy's exempt heads excluded), enters both D_lo and D_hi. When the policy
  states it does not apply: 0 in both. When either fact is missing: 0 in D_lo,
  and in D_hi the largest amount (applied to every associated head except
  those the policy exempts).
* **Co-payment:** when its condition can be decided from the claim (always;
  age threshold with the age known; zone rule with both zones known), the
  rate that applies enters both bounds. Otherwise 0 in D_lo and the full rate
  in D_hi.
* **Room excess:** taken on the room head for a ward stay and on the ICU head
  for an ICU stay (v1 counts only the room head).
* Deductible, sum-insured cap, non-payable items, ambulance and the Rs 0.50
  rounding allowance as in v1. Same zero check (with the fix) and the same
  exact repudiation rule.

v2 uses the engine's matcher and its order of operations, so it shares more
with the engine than v1 does. This is reported with the results.

## 3. Runs (v1 fixed and v2, side by side)

On the October generator corpus (seed 11, 200 claims, 176 payable):
G1 (underpayment −100/−50/−10/−1%), G2 (overpayment +1/+10/+50/+100%), G4
(pinned within Rs 1), G5 (width), G8 (position of the payout in the
interval), and a G7 equivalent: the six payout mutations of
`tests/test_metamorphic.py` (MR6, MR7, MR12, MR1, MR3, MR10), applied to the
engine's payout, counted as flagged or not.

Controls (false alarms on the engine's own answer): the two sweeps of
`scripts/gate_soundness_sweep.py` (560 and 4,000); the B3 dev, test and hard
sets and the B7 cases; and a fresh pool of 2,000 varied cases from
`bima.synth.cases.generate_cases(2000, seed=20261129)` (never used before,
built only for this check).

B3 test set (300): the scalar perturbations, interval width, and the 20 error
types of the original design, same mutations, same seed 20261128.

B4: the stored drafts of `runs/b4_scaled/results.json` (both generators,
100 claims each) re-checked by v1-fixed and v2: detection of wrong drafts and
false flags on right drafts (within Rs 1 of the stored truth), Wilson 95%.

Outputs: `results/gate_v2_comparison.json` (October corpus, controls, B4) and
`results/gate_error_types_v1fix.json`, `results/gate_error_types_v2.json`
(same script, `--gate` option). `results/gate_error_types.json` (pre-fix v1)
stays as committed. No hypothesis tests; Wilson intervals throughout. The
product keeps v1.
