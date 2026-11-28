# RB: gate evaluation (B1 to B4), E6, X1, H6, H10, viva question 3

Agent RB, branch `lead/rb`. No API calls, no GPU; cost $0. Every number below
is from `results/gate_interval_position.json`, `results/gate_error_types.json`,
`results/gate_study.json` or `results/gate_soundness.json`, or from
`src/bima/eval/gate.py` as committed (sha256 prefix `930d96c923e40eaf`).

Two things the examiner's premises get wrong, both now stated in the edits:
the 176 claims of section 7.4 are **not** drawn from the 300 test claims (they
are the payable claims of a separate 200-claim set from the first generator,
one policy template), and the 4,000 controls are **not** drawn from
dev/test/stress (they are 20 more seeds of that generator). The main point of
B1 is correct, and the error-type run (B4) shows that the 704/704 result does
not carry over to varied policies.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| B1 | RUN + DEFEND + CHANGE | Recomputed the 7.4 claims with today's code: all eight caught counts match `gate_study.json`. On all 176 payable claims the correct payout is within Rs 0.39 to 0.66 of the lower end B − D_hi (Rs 0.50 is the gate's rounding allowance), so B − D_hi is the engine's answer on this template. −1%: 176/176 caught (71/71 on wide intervals). +1%: 0/71 caught on wide intervals (miss 100% [94.9, 100]); 71/72 missed on room-breach claims (98.6% [92.5, 99.8]), the report's figure. Demo claim: interval [Rs 148,274.50, Rs 212,850.50], width Rs 64,576 (24.7% of the Rs 261,000 bill), payout Rs 148,275 at the lower edge; −1% (Rs 1,482.75) flagged, +1% and +10% not. On the 300 varied test policies the picture differs: payout − (B − D_hi) median 37.9% of the bill, within Rs 1 on 38/246, −1% flagged on 39/246. The asymmetry is stated in 5.4 and 7.4 and framed as intended for a policyholder tool, with the varied-policy result beside it. | `results/gate_interval_position.json` (summary, demo_scenarios); `results/gate_error_types.json` (scalar_perturbations, interval) | done |
| B2 | CHANGE | Read `deduction_interval()`: neither bound is a sum. Both walk the engine's stage order (caps, then deductible, then co-pay). D_lo omits proportionate deduction and sub-limits and uses the co-pay only if its condition holds; D_hi takes proportionate deduction at its maximum on all non-exempt associated heads (assumed to apply unless the policy says it does not), the smallest sub-limit in the policy whatever the diagnosis, and the co-pay rate whatever its condition; each end is widened by Rs 0.50. Eq. 3 is right as an inequality; its description is wrong. Exact replacement given (Eq. 3a, 3b). | `src/bima/eval/gate.py` `deduction_interval`, lines 167 to 246 | done |
| B3 | RUN + DEFEND + CHANGE | Controls come from `scripts/gate_soundness_sweep.py`: first generator, one policy template (`scripts/demo_synthetic_bills.spec_for`), seeds 11, 404, 77, 1 to 4 × 80 = 560 and seeds 1000 to 1019 × 200 = 4,000. Not dev/test/stress. All 4,000 claims are distinct (claim fingerprints, claim id excluded), as are the 560; the two sweeps share none (4,560 distinct; Wilson upper 0.084% at 0 alarms). So the Wilson bounds 0.68% and 0.096% stand at claim level. They describe one policy template with 5 sums insured and 5 engine stage patterns (1,944 non-payable + co-pay only; 1,601 with room cap and proportionate deduction; 377 repudiated; 62 and 16 with the sum-insured cap). 80 of the 560 are also in the 200-claim gate study. On the 300 varied test policies the gate falsely flagged 24 correct payouts (8.0% [5.4, 11.6]); all 24 are admissible claims whose payout is 0 because the deductible exceeds the balance (known defect, `docs/LIMITATIONS.md` P2); 0/276 on the rest (upper 1.37%). The examiner is right that the controls test only that the bound never contradicts the engine on the same policy record; the 24 show that this can fail. | `results/gate_interval_position.json` → controls; `results/gate_error_types.json` → controls | done |
| B4 | RUN + CHANGE | Design committed first (`ac95fd5`), then 20 structural error types applied to the 300 B3 test claims by mutating the engine's own inputs or its stage order (seed 20261128 for the two line-choice types), each wrong payout checked by the committed gate against the original policy and claim, reference = current engine (medical disease matching, ambulance rule; equals the frozen v1 key on 261/300). Stage-order re-implementation reproduces the engine on 270/270 admissible claims. Caught: paid repudiated claims 25/25, wrongful repudiations 246/246, prior SI use ignored 14/14. Missed: missed sub-limit 54/54, missed proportionate deduction 60/60, co-pay age condition ignored 17/17, co-pay before deductible 48/56, line missed 159/182. Full table under New evidence. Paper: new paragraph and appendix table in 7.4, a limitation. | `results/gate_error_types.json`; `scripts/gate_error_types.py`; `reports/review/RB_gate_error_types_design.md`; tests `tests/test_gate_error_types.py` (7 pass) | done |
| E6 | DEFEND + CHANGE | The 176 are not from the 300: they are the payable claims of the 200-claim gate-study set; the other 24 are repudiated under the pre-existing-disease waiting period (Excl01) and have payout 0, which a percentage change cannot alter. The 300 test claims (current engine): 30 repudiated (Excl01 11, Excl02 10, Excl18 4, Excl04 2, two codes 3), 24 admissible with payout 0 (deductible ≥ balance), 246 payable. Frozen v1 keys: 49 at 0, 251 payable; v2_wait keys: 54 at 0, the same as today's engine; the 5 that moved (00059, 00093, 00097, 00365, 00597) are the claims the medical waiting-period reading re-keys. Gate on repudiation: exact check, `check_admissibility` must return no grounds or the payout must be 0, and the interval is not used; T03 25/25 and T04 246/246 caught. Text now says which claims were used. | `results/gate_interval_position.json` (summary.payable_0 = 24); `results/gate_error_types.json` (admissible 270, repudiated 30, payable_gt_0 246) | done |
| X1 | CHANGE | Confirmed: +50% 161/176, +100% 171/176 (`gate_study.json`, reproduced today). The text "all at +50% and above" and the "≥ +50%" bar at 176/176 are wrong. Fixed text; Figure 7.5 spec below. | `results/gate_study.json` → perturbation; `results/gate_interval_position.json` → summary.caught | done (figure needs regenerating by whoever holds its source; not in repo) |
| H6 | CHANGE | Cut both diary sentences (5.4, 7.4); folded into the B2 and 7.4 edits. | edits below | done |
| H10 | CHANGE | Kept the line-item withdrawal once, in Table 7.4 (withdrawn findings); cut the sentence from 7.5. | edit below | done |

## Paper edits

**B2 + H6 + B1 · report page 13 to 14, section 5.4**

OLD:
> and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and D_hi the sum of all deductions it could apply, each at its maximum, so the bound needs no model call. The first version checked only the upper bound and therefore caught no underpayment; the revised gate bounds the deduction from both sides.

NEW:
> and otherwise flags it for review (Figure 5.3). The deductions do not commute, so both bounds follow the engine's stage order. Let N be the non-payable items, E the room-rent excess, A the sum insured still available, d the deductible, c the co-payment rate that applies to the claim and c_max the policy's co-payment rate whatever its condition. The upper end applies only the deductions the policy makes certain:
> B − D_lo = (1 − c) · max(min(B − N − E, A) − d, 0). (3a)
> The lower end sets each uncertain deduction to its largest effect. The proportionate deduction R is taken on every associated charge the policy does not exempt, and is assumed to apply unless the policy says it does not; the smallest sub-limit in the policy, S_min, is assumed to bind whatever the diagnosis; and a conditional co-payment is assumed to apply:
> B − D_hi = (1 − c_max) · max(min(B − N − E − R, S_min, A) − d, 0). (3b)
> Each end is widened by Rs 0.50 for rounding, and no model call is needed. When the policy fixes all of these choices, B − D_hi equals the engine's payout, so any underpayment is flagged while an overpayment is flagged only above B − D_lo. This asymmetry is intended: for a policyholder, underpayment is the error that matters.

**B1 + B3 + B4 + E6 + X1 + H6 · report page 18, section 7.4**

OLD:
> The perturbation experiment changed 176 correct payouts by −100%, −50%, −10% and −1%, giving 704 underpayment perturbations. The first, one-sided gate caught none; the two-sided version caught all 704. On the overpayment side it caught 105 of 176 perturbations at +1%, 109 at +10% and all at +50% and above (Figure 7.5). No false alarms occurred among 560 correct claims in one control and among 4,000 correct-claim checks in a larger one (upper bounds 0.68% and 0.096%); these are notes on synthetic controls, not deployment guarantees.

NEW:
> The perturbation experiment used 200 synthetic claims from the first claim generator (seed 11), which pairs every bill with one policy template: a 10% co-payment, a room cap of 1% of the sum insured, proportionate deduction with stated exempt heads, and no sub-limit or deductible. These are separate from the 300 test claims of Section 7.2. Of the 200 claims, 24 are repudiated under the pre-existing-disease waiting period. Their payout is 0, which a percentage change cannot alter, and the gate checks them exactly: a repudiated claim must pay 0. The remaining 176 correct payouts were changed by −100%, −50%, −10% and −1%, giving 704 underpayments, and the gate flagged all 704. Overpayments were flagged on 105 of 176 claims at +1%, 109 at +10%, 161 at +50% and 171 at +100% (Figure 7.5). On this template the policy fixes every deduction that Eq. 3b treats as uncertain, so the lower end of the interval lies within Rs 0.66 of the correct payout on all 176 claims. The demo claim uses the same policy terms and behaves the same way: its interval is Rs 148,274.50 to Rs 212,850.50 and its correct payout is Rs 148,275. The gate raised no false alarm on the correct payouts of 560 and 4,000 further claims from the same generator and template (seven and twenty seeds, all claims distinct; Wilson 95% upper bounds 0.68% and 0.096%). These controls cover one policy template and five combinations of engine stages.
>
> Scalar perturbations do not resemble real errors, so we also applied 20 structural errors to the 300 test claims, whose policies vary (Appendix Table X; analysis plan committed before the run). Each error was applied to the engine's inputs or stage order, and the resulting payout was checked by the gate against the original policy and claim. The gate flagged every paid repudiated claim (25 of 25), every wrongful repudiation (246 of 246) and every payout that ignored earlier use of the sum insured (14 of 14). It flagged none of the 54 missed sub-limits, none of the 60 missed proportionate deductions and 8 of 56 payouts that applied the co-payment before the deductible. On these policies the median interval is 53% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims. The gate also flagged 24 of the 300 correct payouts (8.0%): in each, the deductible exceeds the balance, so the correct payout is 0, and the gate's zero-payout check does not yet allow for the deductible. It flagged none of the other 276. The gate is therefore a consistency check that is tight only where the policy fixes every deduction.

**X1 · report page 19, Figure 7.5** (figure source is not in the repository; regenerate from `results/gate_interval_position.json` → `summary.caught.<pct>.all`)

OLD: seven bars, the last labelled "≥ +50%" at 176/176 (100%).

NEW: eight bars: −100%, −50%, −10%, −1% each 176/176 (100%); +1% 105/176 (59.7%); +10% 109/176 (61.9%); +50% 161/176 (91.5%); +100% 171/176 (97.2%). Optional second series (room-cap breach claims, n = 72): 72, 72, 72, 72, 1, 5, 57, 67. Caption NEW: "Figure 7.5: Share of perturbed payouts flagged by the two-sided gate (176 payable claims, one policy template)."

**X1 + J · report page 19, paragraph after Figure 7.5**

OLD:
> On 105 of the 176 payable claims the interval collapses to a single payout within a few paise. Where a claim breaches the room-rent cap, the median interval is 15.3% of the bill wide, and small overpayments slip through (98.6% of +1% overpayments are missed on those claims). This is the central trade-off: wider bounds lower false alarms but also reduce sensitivity to modest mismatches.

NEW:
> On 105 of the 176 payable claims the interval is no wider than the Rs 1 rounding allowance. On the 72 claims that breach the room-rent cap, the median interval is 15.3% of the bill wide, and 71 of 72 overpayments of +1% (98.6%) are not flagged. A wider interval lowers the false-alarm rate and also lowers sensitivity to small overpayments.

**H10 · report page 19, section 7.5** (the withdrawal stays in Table 7.4)

OLD:
> This agrees with documented position, verbosity and self-preference effects in LLM judges [9, 10]. A line-item gate variant that appeared to add 48 points was withdrawn because it falsely flagged 98% to 100% of correct drafts.

NEW:
> This agrees with documented position, verbosity and self-preference effects in LLM judges [9, 10].

**B4 · new appendix table (cited as Appendix Table X in 7.4)**

NEW: the table under "New evidence" below, columns: error, claims where the payout changed, flagged, miss rate [Wilson 95%]. Caption: "Gate detection of structural errors on the 300 test claims (synthetic bills, varied synthetic policies). Reference: current engine. A claim counts for an error only if the error changes its payout by more than Rs 1."

**B1 + B4 · report page 7, Abstract** (gate sentence only; the H4 owner edits the rest of the sentence)

OLD:
> The gate flagged all 704 injected underpayment perturbations and raised no false alarm on 4,000 correct-claim controls,

NEW:
> On claims sharing one policy template, the gate flagged all 704 injected underpayments and no correct payout among 4,000 further claims. On 300 claims with varied policies, its detection of 20 structural error types ranged from 0% to 100%,

**B4 · report page 21, Section 8 Discussion** (H15 owner may merge)

OLD:
> The gate caught every underpayment in the reported test, but this does not mean it catches every incorrect settlement. A wrong policy field can change engine and gate together, and a modest deviation can sit inside a broad interval.

NEW:
> The gate flagged every scalar underpayment on claims from one policy template. On varied policies it missed most structural errors, such as a missed sub-limit or a wrong stage order. A wrong policy field can also change the engine and the gate together.

**B4 · report page 22, Section 11 Conclusion**

OLD:
> and the gate detected every named underpayment perturbation while LLM judges failed as checkers.

NEW:
> and the gate detected every scalar underpayment on one policy template, while on varied policies it missed most structural errors. LLM judges performed worse as checkers.

**B3 + B4 · report page 21, Section 9 Limitations, new item after item 3**

NEW:
> 4. The consistency gate's interval is tight only when the policy fixes every deduction. On the 300 varied test policies its median width is 53% of the bill, it missed most structural errors, and it flagged 24 correct payouts of 0 where the deductible exceeds the balance.

(Renumber the following items.)

## New evidence

| Path | Provenance | Cost |
|---|---|---|
| `results/gate_error_types.json` | `scripts/gate_error_types.py`, commit `94abde38a4e2` (clean), seed 20261128, utc 2026-11-28T01:43:23Z; inputs `data/benchmarks/b3/test.json` 9208db34f26c436e, design 6d05c2a546001537, `gate.py` 930d96c923e40eaf, `claims.py` ad1aae4b072317e3, `disease_synonyms.py` 284293a57c3e9743 | $0 |
| `results/gate_interval_position.json` | `scripts/gate_interval_position.py`, commit `510f78bf4202` (dirty only by this output file, which was untracked when written), seed 11; inputs `gate.py` 930d96c923e40eaf, `claims.py` ad1aae4b072317e3, `gate_study.json` 15236b9e7af44128, `gate_soundness.json` a6c3318c87cf4766, `prototype/scenarios.json` 06e15ab7783fc227 | $0 |
| `reports/review/RB_gate_error_types_design.md` | committed `ac95fd5`, before the script existed | $0 |

**Error types on the 300 test claims** (miss rate with Wilson 95%; "n" = claims where the error moved the payout by more than Rs 1):

| ID | Error | n | Flagged | Miss rate | Direction |
|---|---|---|---|---|---|
| T01 | Room limit ignored (treated as within entitlement) | 105 | 71 | 32.4% [24.2, 41.8] | over |
| T02 | Ward and ICU limits swapped | 112 | 64 | 42.9% [34.1, 52.1] | 74 over, 38 under |
| T03 | Missed exclusion or waiting period | 25 | 25 | 0.0% [0.0, 13.3] | over |
| T04 | Wrongful repudiation | 246 | 246 | 0.0% [0.0, 1.5] | under |
| T05 | Excl14 supplements paid | 67 | 46 | 31.3% [21.5, 43.2] | over |
| T06 | IRDAI non-payable items paid | 184 | 113 | 38.6% [31.9, 45.8] | over |
| T07 | Missed proportionate deduction | 60 | 0 | 100.0% [94.0, 100.0] | over |
| T08 | Proportionate deduction on exempt heads | 47 | 11 | 76.6% [62.8, 86.4] | under |
| T09 | Missed sub-limit | 54 | 0 | 100.0% [93.4, 100.0] | over |
| T10 | Missed co-payment | 125 | 63 | 49.6% [41.0, 58.2] | over |
| T11 | Co-payment age condition ignored | 17 | 0 | 100.0% [81.6, 100.0] | under |
| T12 | Missed deductible | 135 | 92 | 31.9% [24.6, 40.1] | over |
| T13 | Deductible applied twice | 111 | 37 | 66.7% [57.5, 74.8] | under |
| T14 | Prior use of the sum insured ignored | 14 | 14 | 0.0% [0.0, 21.5] | over |
| T15 | Cumulative bonus ignored | 12 | 2 | 83.3% [55.2, 95.3] | under |
| T16 | Co-payment before deductible | 56 | 8 | 85.7% [74.3, 92.6] | under |
| T17 | Co-payment before sum-insured cap | 66 | 21 | 68.2% [56.2, 78.1] | 13 over, 53 under |
| T18 | Deductible before sub-limit and sum-insured cap | 37 | 9 | 75.7% [59.9, 86.6] | over |
| T19 | One payable line missed (seeded) | 182 | 23 | 87.4% [81.8, 91.4] | under |
| T20 | One payable line counted twice (seeded) | 181 | 113 | 37.6% [30.8, 44.8] | over |

Controls (unmutated engine answers, same 300): 24 false alarms (8.0% [5.4, 11.6]), all from the zero-payout check on deductible-zero claims; 0/276 otherwise ([0, 1.37%]). Scalar perturbations on the same 246 payable claims: −100% 246, −50% 80, −10% 39, −1% 39, +1% 132, +10% 135, +50% 170, +100% 197 flagged. Interval: median width 52.7% of the bill; 13/246 pinned within Rs 1.

Note on T04 and T13: the zero-payout check that catches these is the same check that raises the 24 false alarms.

## Viva answers

**(3) Isn't the gate's lower bound just the engine's answer?** On the claims of Section 7.4, yes: the lower end was within Rs 0.39 to 0.66 of the engine's payout on all 176 claims, because that single policy template fixes every deduction the gate treats as uncertain (`results/gate_interval_position.json`). That is why every −1% underpayment was flagged and 71 of 72 room-cap claims let a +1% overpayment through, and the revised 5.4 and 7.4 now say so and explain it as intended, since underpayment is the policyholder's risk. It is not true in general: on the 300 varied test policies the engine's payout sits a median 38% of the bill above the lower end, and a −1% underpayment is flagged on only 39 of 246 claims (`results/gate_error_types.json`). The gate also shares the engine's admissibility and ambulance rules and the same policy record, so it is a consistency check, not an independent verifier.

**Why were repudiated claims left out of the perturbation test? (E6)** A percentage change of a zero payout is still zero, so the 24 repudiated claims of the 200 could not be perturbed. The gate handles them with an exact rule: if the policy repudiates the claim, any non-zero payout is flagged. In the structural-error run it flagged all 25 paid repudiations and all 246 wrongful repudiations; its known defect is the reverse case, 24 correct zero payouts caused by a deductible.

**Are the 4,000 controls independent? (B3)** They are 4,000 distinct claims (no repeats; 20 seeds × 200 from the first generator), so the 0.096% Wilson bound is correct for claims. They all use one policy template and exercise five combinations of engine stages, so the bound says nothing about other policies. On the 300 varied test policies the gate flagged 24 correct payouts, all one defect (deductible-zero), and none of the other 276.

**How does the gate do on realistic errors? (B4)** We applied 20 structural errors to the 300 test claims under a plan committed before the run. It catches errors that cross a hard rule (repudiation, sum-insured exhaustion) and misses errors inside the policy's uncertain band: every missed sub-limit (54/54) and missed proportionate deduction (60/60), and most stage-order errors. This is why the engine computes the payout and the gate only checks consistency.

## Terminology

| Old | New | Reason |
|---|---|---|
| "The first, one-sided gate caught none" / "The first version checked only the upper bound…" | cut | H6, development diary |
| "the sum of all deductions it could apply, each at its maximum" | Eq. 3a/3b, stage-ordered | B2, did not match the code |
| "correct-claim controls" / "correct-claim checks" | "correct payouts of … further claims from the same generator and template" | B3, says what they are |
| "collapses to a single payout within a few paise" | "no wider than the Rs 1 rounding allowance" | plain statement |
| "small overpayments slip through" | "are not flagged" | J, informal |
| "This is the central trade-off" | cut | J, self-conscious framing |
| "these are notes on synthetic controls, not deployment guarantees" | cut ("X, not Y"); scope now stated positively | J |

## Records

HEADLINE_NUMBERS, section "Engine and gate":
* G2: unchanged (105, 109, 161, 171 of 176); add to Reproduce: "also `python scripts/gate_interval_position.py` (reproduces all eight counts with today's code)".
* G3 add: "All 4,000 and 560 claims distinct, no overlap (4,560 distinct; Wilson upper 0.084%); one policy template, 5 sums insured, 5 engine stage patterns; 80 of the 560 are also in the 200-claim study. `results/gate_interval_position.json` → controls."
* New G8 | Lower end of the interval v. engine payout on the 176 study claims: payout − (B − D_hi) = Rs 0.39 to 0.66 on all 176; +1% flagged 0/71 on wide intervals, 1/72 on room-breach claims | 176 | miss 100% [94.9, 100]; 98.6% [92.5, 99.8] | current | `results/gate_interval_position.json` | `python scripts/gate_interval_position.py`
* New G9 | Gate on the 300 B3 test claims (varied policies), current engine: false alarms 24/300 (8.0% [5.4, 11.6]), all deductible-zero; 0/276 otherwise. −1% flagged 39/246; median interval width 52.7% of bill | 300 | as stated | current | `results/gate_error_types.json` | `python scripts/gate_error_types.py`
* New G10 | Structural errors on the 300 test claims, 20 types: table in `reports/review/RB.md` (e.g. missed sub-limit 0/54 flagged; missed proportionate deduction 0/60; paid repudiation 25/25; wrongful repudiation 246/246) | per type | Wilson | current | `results/gate_error_types.json` | as G9
* E3: add "payout Rs 148,275 sits at the lower edge; +1% and +10% not flagged, −1% flagged".

PAPER_FACTS item 12, append: "The 176 are the payable claims of the 200 seed-11 claims of the first generator (one policy template), not the 300 B3 test claims; the other 24 are Excl01 repudiations. On the B3 test claims the gate is much looser (G9, G10)." Item 12, false alarms: add "0 of 4,000 are distinct claims of one template; on B3 test 24/300 (P2)".

LIMITATIONS P2: add "On the B3 test set alone: 24 of 300 (`results/gate_error_types.json`)." New P3b: "On varied policies the gate misses structural errors inside the uncertain band: missed sub-limit 54/54, missed proportionate deduction 60/60, co-pay before deductible 48/56 (G10). D_hi takes the smallest sub-limit in the policy whatever the diagnosis, so the lower end is loose whenever a policy has sub-limits."

REPORT_FOR_REVIEW: "B1 to B4, E6, X1, H6, H10 answered in `reports/review/RB.md`; new runs `results/gate_error_types.json`, `results/gate_interval_position.json` (no API, $0). The 704/704 underpayment result holds only on the one-template corpus; Figure 7.5's ≥ +50% bar must become +50% 161/176 and +100% 171/176."

PROGRESS: "28 Nov, RB: gate review evidence (B1 to B4, E6, X1): structural-error run on the 300 test claims under a committed design; 4,000 controls shown distinct but one template."

## Blocked

1. **Owner decision: fix the gate's zero-payout check for deductibles (P2).** `_has_live_covered_head` should return False when the deductible absorbs the balance. It would remove the 24 false alarms on the test set; the October corpus has no deductible, so G1 to G4 and B4-1/B4-2 would not move. Not done here because the task did not ask for a gate change. About 30 minutes with a test.
2. **Owner decision: tighten D_hi and D_lo (P3).** Using only sub-limits that match the diagnosis (the engine's deterministic `condition_match`) and putting proportionate deduction in D_lo when the policy fixes it would narrow the varied-policy interval and should catch T07 and T09. This changes the gate's design and would need G1 to G10 re-run; say whether you want it before the viva or as future work.
3. **Figure 7.5 source.** The end-semester figure is not generated by any script in the repository (`scripts/make_paper_figures.py` writes the HTML paper's CSVs, not this figure). Whoever holds the figure file must redraw it with the eight bars above.
4. Edits overlapping other owners (Abstract with H4; Discussion with H15; Conclusion; Limitations numbering with H16/A3/X3; 7.5 with C2/X14): the lead should merge them in one pass.
