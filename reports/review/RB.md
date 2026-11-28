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

**Second pass (28 Nov, lead's owner items).** (1) The zero-payout defect (P2)
is fixed in the product gate (`b91aec1`); every committed v1 number is
unchanged and the 300-claim false alarms go from 24 to 0. (2) A tighter gate
v2 exists as `gate(..., version=2)`; it is not switched on. On these synthetic
policies v2's interval collapses to the engine's payout, so it catches every
error type and is, in effect, a recomputation of the engine. The paper edits
below already include fix (1); v2 has its own subsection with a recommendation
and text for both choices. New files: `results/gate_error_types_v1fix.json`,
`results/gate_error_types_v2.json`, `results/gate_v2_comparison.json`.

**Third pass (owner decisions, 28 Nov).** Option A is decided: v1 stays in the
product and the paper, and v2 is described as a recomputation check for
someone else's payout. The v1 ICU-excess defect (P2b) is fixed (`eadfcf4`
test, then the fix); the re-runs are in new `*_v1icu.json` files beside the
old ones. Numbers that moved are listed under New evidence. Paper text below
uses the fixed v1.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| B1 | RUN + DEFEND + CHANGE | Recomputed the 7.4 claims with today's code: all eight caught counts match `gate_study.json`. On all 176 payable claims the correct payout is within Rs 0.39 to 0.66 of the lower end B − D_hi (Rs 0.50 is the gate's rounding allowance), so B − D_hi is the engine's answer on this template. −1%: 176/176 caught (71/71 on wide intervals). +1%: 0/71 caught on wide intervals (miss 100% [94.9, 100]); 71/72 missed on room-breach claims (98.6% [92.5, 99.8]), the report's figure. Demo claim: interval [Rs 148,274.50, Rs 212,850.50], width Rs 64,576 (24.7% of the Rs 261,000 bill), payout Rs 148,275 at the lower edge; −1% (Rs 1,482.75) flagged, +1% and +10% not. On the 300 varied test policies the picture differs: payout − (B − D_hi) median 37.9% of the bill, within Rs 1 on 38/246, −1% flagged on 39/246. The asymmetry is stated in 5.4 and 7.4 and framed as intended for a policyholder tool, with the varied-policy result beside it. | `results/gate_interval_position.json` (summary, demo_scenarios); `results/gate_error_types.json` (scalar_perturbations, interval) | done |
| B2 | CHANGE | Read `deduction_interval()`: neither bound is a sum. Both walk the engine's stage order (caps, then deductible, then co-pay). D_lo omits proportionate deduction and sub-limits and uses the co-pay only if its condition holds; D_hi takes proportionate deduction at its maximum on all non-exempt associated heads (assumed to apply unless the policy says it does not), the smallest sub-limit in the policy whatever the diagnosis, and the co-pay rate whatever its condition; each end is widened by Rs 0.50. Eq. 3 is right as an inequality; its description is wrong. Exact replacement given (Eq. 3a, 3b). | `src/bima/eval/gate.py` `deduction_interval`, lines 167 to 246 | done |
| B3 | RUN + DEFEND + CHANGE | Controls come from `scripts/gate_soundness_sweep.py`: first generator, one policy template (`scripts/demo_synthetic_bills.spec_for`), seeds 11, 404, 77, 1 to 4 × 80 = 560 and seeds 1000 to 1019 × 200 = 4,000. Not dev/test/stress. All 4,000 claims are distinct (claim fingerprints, claim id excluded), as are the 560; the two sweeps share none (4,560 distinct; Wilson upper 0.084% at 0 alarms). So the Wilson bounds 0.68% and 0.096% stand at claim level. They describe one policy template with 5 sums insured and 5 engine stage patterns (1,944 non-payable + co-pay only; 1,601 with room cap and proportionate deduction; 377 repudiated; 62 and 16 with the sum-insured cap). 80 of the 560 are also in the 200-claim gate study. On the 300 varied test policies the gate falsely flagged 24 correct payouts (8.0% [5.4, 11.6]); all 24 are admissible claims whose payout is 0 because the deductible exceeds the balance (known defect, `docs/LIMITATIONS.md` P2); 0/276 on the rest (upper 1.37%). The examiner is right that the controls test only that the bound never contradicts the engine on the same policy record; the 24 show that this can fail. | `results/gate_interval_position.json` → controls; `results/gate_error_types.json` → controls | done |
| B4 | RUN + CHANGE | Design committed first (`ac95fd5`), then 20 structural error types applied to the 300 B3 test claims by mutating the engine's own inputs or its stage order (seed 20261128 for the two line-choice types), each wrong payout checked by the committed gate against the original policy and claim, reference = current engine (medical disease matching, ambulance rule; equals the frozen v1 key on 261/300). Stage-order re-implementation reproduces the engine on 270/270 admissible claims. Caught: paid repudiated claims 25/25, wrongful repudiations 246/246, prior SI use ignored 14/14. Missed: missed sub-limit 54/54, missed proportionate deduction 60/60, co-pay age condition ignored 17/17, co-pay before deductible 48/56, line missed 159/182. Full table under New evidence. Paper: new paragraph and appendix table in 7.4, a limitation. | `results/gate_error_types.json`; `scripts/gate_error_types.py`; `reports/review/RB_gate_error_types_design.md`; tests `tests/test_gate_error_types.py` (7 pass) | done |
| E6 | DEFEND + CHANGE | The 176 are not from the 300: they are the payable claims of the 200-claim gate-study set; the other 24 are repudiated under the pre-existing-disease waiting period (Excl01) and have payout 0, which a percentage change cannot alter. The 300 test claims (current engine): 30 repudiated (Excl01 11, Excl02 10, Excl18 4, Excl04 2, two codes 3), 24 admissible with payout 0 (deductible ≥ balance), 246 payable. Frozen v1 keys: 49 at 0, 251 payable; v2_wait keys: 54 at 0, the same as today's engine; the 5 that moved (00059, 00093, 00097, 00365, 00597) are the claims the medical waiting-period reading re-keys. Gate on repudiation: exact check, `check_admissibility` must return no grounds or the payout must be 0, and the interval is not used; T03 25/25 and T04 246/246 caught. Text now says which claims were used. | `results/gate_interval_position.json` (summary.payable_0 = 24); `results/gate_error_types.json` (admissible 270, repudiated 30, payable_gt_0 246) | done |
| X1 | CHANGE | Confirmed: +50% 161/176, +100% 171/176 (`gate_study.json`, reproduced today). The text "all at +50% and above" and the "≥ +50%" bar at 176/176 are wrong. Fixed text; Figure 7.5 spec below. | `results/gate_study.json` → perturbation; `results/gate_interval_position.json` → summary.caught | done (figure needs regenerating by whoever holds its source; not in repo) |
| P2 fix (owner item 1) | CHANGE + RUN | Tests first (`bc1f8a6`), then the fix (`b91aec1`): the zero-payout check now accepts 0 when the policy has a deductible and the smallest payout any reading of the policy allows is at most Rs 0.02. `deduction_interval` (v1) is not touched. Re-runs: `scripts/run_gate_study.py --claims 200` gives the same n, false alarms, interval width and all eight perturbation rows as the committed `gate_study.json` (its metamorphic block differs only because 13 relations run since A0, against 9 in the file; not gate-related); `scripts/gate_soundness_sweep.py` gives an identical file apart from provenance (0/560, 0/4,000). Both committed files were restored, not overwritten. B4 stored drafts re-checked by the fixed gate: the same flag on 100/100 drafts for each generator, so B4-1 (38/53, 42/48) and B4-2 (0/47, 0/52) do not move. B3 test: false alarms 24 → **0/300** [0, 1.26%]; B3 dev, test, hard and B7 together 0/660 [0, 0.58%] (was 40/660). The 20 error types and the scalar block are identical to the pre-fix run, row for row. | `results/gate_error_types_v1fix.json`; `results/gate_v2_comparison.json` → controls, b4_stored_drafts; tests `tests/test_gate_v2.py` | done |
| Gate v2 (owner item 2) | RUN + recommendation | Design amendment committed before the code and runs (`2c959d6`); tests first (`bc1f8a6`); `gate(..., version=2)` with `deduction_interval_v2` (`b91aec1`); v1 stays the default. v2 applies matched sub-limits (engine's medical matcher), a proportionate deduction the policy fixes, and a co-payment the claim decides, in **both** bounds (the lead's brief named D_hi for sub-limits; a missed sub-limit is an overpayment, so the matched cap must also be in D_lo to catch it). Result: interval within Rs 1 on 176/176 October claims and 246/246 payable test claims; missed sub-limit **54/54** caught (v1 0/54), missed proportionate deduction **60/60** (v1 0/60), all 20 error types 100%; B4 drafts 53/53 and 48/48 with 0/99 false flags; **0 false alarms on 7,220 controls** (v1: 1). Not switched. Owner decision: Option A (v1 in product and paper; v2 described as a recomputation check). The Option B text (switching the paper to v2: new Eq. 3a/3b, 7.4, Figure 7.5 all 176/176, 7.5 gate rows 53/53 and 48/48) is withdrawn from the paper edits; it remains in commit `d854beb` of this file for reference. | `results/gate_v2_comparison.json`; `results/gate_error_types_v2.json`; `reports/review/RB_gate_v2_design.md` | done |
| P2b fix (owner decision 2) | CHANGE + RUN | Found while building v2: v1 counted room excess on the room head only, so on an ICU stay without proportionate deduction its lower end missed the ICU excess and flagged the engine's correct payout (1 of the 2,000 fresh varied cases, B3-20261129-01479; 0 of 660 benchmark cases). Known-answer test first (`eadfcf4`, claim B3-77-00010: payable Rs 314,885.00, ICU excess Rs 45,000, interval pinned), then the fix (`742a22d`): excess on the ICU head for ICU stays, ICU lines out of the proportionate base (no double count). Re-runs: G1 to G5 (`run_gate_study.py`) and the 560/4,000 sweeps identical to the committed files (restored, not overwritten); interval position, demo intervals and B4 flags identical; 7,220-control false alarms 1 → **0**; on the 300 test claims false alarms stay 0, −1% catch stays 39/246, median width 52.7% → 51.6%, and seven error types and four scalar rows catch more (listed under New evidence). | `results/gate_error_types_v1icu.json`, `results/gate_interval_position_v1icu.json`, `results/gate_v2_comparison_v1icu.json` | done |
| H6 | CHANGE | Cut both diary sentences (5.4, 7.4); folded into the B2 and 7.4 edits. | edits below | done |
| H10 | CHANGE | Kept the line-item withdrawal once, in Table 7.4 (withdrawn findings); cut the sentence from 7.5. | edit below | done |

## Paper edits

**B2 + H6 + B1 · report page 13 to 14, section 5.4**

OLD:
> and otherwise flags it for review (Figure 5.3). D_lo is the sum of deductions the policy makes unavoidable and D_hi the sum of all deductions it could apply, each at its maximum, so the bound needs no model call. The first version checked only the upper bound and therefore caught no underpayment; the revised gate bounds the deduction from both sides.

NEW:
> and otherwise flags it for review (Figure 5.3). The deductions do not commute, so both bounds follow the engine's stage order. Let N be the non-payable items, E the room-rent excess (on the ICU charge for an ICU stay), A the sum insured still available, d the deductible, c the co-payment rate that applies to the claim and c_max the policy's co-payment rate whatever its condition. The upper end applies only the deductions the policy makes certain:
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
> Scalar perturbations do not resemble real errors, so we also applied 20 structural errors to the 300 test claims, whose policies vary (Appendix Table X; analysis plan committed before the run). Each error was applied to the engine's inputs or stage order, and the resulting payout was checked by the gate against the original policy and claim. The gate flagged every paid repudiated claim (25 of 25), every wrongful repudiation (246 of 246) and every payout that ignored earlier use of the sum insured (14 of 14). It flagged none of the 54 missed sub-limits, none of the 60 missed proportionate deductions and 8 of 56 payouts that applied the co-payment before the deductible. On these policies the median interval is 52% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims. It flagged none of the 300 correct payouts. The gate is therefore a consistency check that is tight only where the policy fixes every deduction.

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

**Gate v2: recommendation and text for both choices**

*Decided (owner, 28 Nov): Option A. Keep v1 as the product gate and as the gate the paper reports; add the v2 result as one paragraph that describes it as a recomputation check.* Reasons, from the data: (a) on every claim here the policy fixes each reading, so v2's interval is the engine's payout within Rs 0.50 (176/176 and 246/246); its 100% detection then measures agreement with the engine's own rules, the same circularity as A1, and makes viva question (3) true by construction; (b) v2 shares the engine's disease matcher, stage order and policy record, so it cannot catch an error in any of them; (c) v1's numbers are the ones the examiner has read, and with the P2 fix they stand with no false alarm on the 660 benchmark cases. v2 is the right tool for one job: comparing a third party's payout (an LLM draft or an insurer's letter) with the engine's under the readings the system adopts. If it is used, it should be labelled as a recomputation check, with v1's interval shown as the range the open policy readings allow.

*Option A: v1 stays; add after the B4 paragraph of 7.4 (report page 18)*

NEW (insert):
> A tighter variant of the gate takes every deduction that the policy and the claim fix exactly as the engine does: sub-limits whose condition matches the diagnosis, proportionate deduction when the policy names its exempt heads, and a co-payment whose condition the claim decides. On these synthetic policies every such choice is fixed, so its interval reduces to the engine's payout, within the Rs 0.50 rounding allowance, on all 176 study claims and all 246 payable test claims. It then flags all 20 structural error types, including 54 of 54 missed sub-limits and 60 of 60 missed proportionate deductions, and 53 of 53 and 48 of 48 wrong drafts in Section 7.5, with no false alarm on 7,220 correct payouts. It achieves this by recomputing the engine's rules from the same policy record with the same disease matcher, so it cannot detect an error in those shared rules. We therefore report the interval gate as the design and treat the tighter variant as a recomputation check.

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
> 4. The consistency gate's interval is tight only when the policy fixes every deduction. On the 300 varied test policies its median width is 52% of the bill and it missed most structural errors.

(Renumber the following items.)

## New evidence

| Path | Provenance | Cost |
|---|---|---|
| `results/gate_error_types.json` (v1 before the P2 fix; kept) | `scripts/gate_error_types.py`, commit `94abde38a4e2` (clean), seed 20261128, utc 2026-11-28T01:43:23Z; inputs `data/benchmarks/b3/test.json` 9208db34f26c436e, design 6d05c2a546001537, `gate.py` 930d96c923e40eaf, `claims.py` ad1aae4b072317e3, `disease_synonyms.py` 284293a57c3e9743 | $0 |
| `results/gate_interval_position.json` | `scripts/gate_interval_position.py`, commit `510f78bf4202` (dirty only by this output file, which was untracked when written), seed 11; inputs `gate.py` 930d96c923e40eaf, `claims.py` ad1aae4b072317e3, `gate_study.json` 15236b9e7af44128, `gate_soundness.json` a6c3318c87cf4766, `prototype/scenarios.json` 06e15ab7783fc227 | $0 |
| `reports/review/RB_gate_error_types_design.md` | committed `ac95fd5`, before the script existed | $0 |
| `results/gate_error_types_v1fix.json` | same script `--version 1 --out …`, commit `356fed54f857` (clean), seed 20261128 | $0 |
| `results/gate_error_types_v2.json` | same script `--version 2 --out …`, commit `356fed54f857` (clean), seed 20261128 | $0 |
| `results/gate_v2_comparison.json` | `scripts/gate_v2_comparison.py`, commit `b663574845bc` (clean), seed 11 (fresh pool seed 20261129); inputs: design amendment, `gate.py`, `claims.py`, `disease_synonyms.py`, `runs/b4_scaled/results.json` (data checkout), the four benchmark sets | $0 |
| `reports/review/RB_gate_v2_design.md` | committed `2c959d6`, before the code change and runs | $0 |

**v1 (with the zero-payout fix) against v2, side by side** (Wilson 95%):

| Measure | Claims | v1 | v2 |
|---|---|---|---|
| G1 underpayment −100/−50/−10/−1% | 176 × 4 | 704/704 | 704/704 |
| G2 overpayment +1/+10/+50/+100% | 176 each | 105, 109, 161, 171 | 176, 176, 176, 176 ([97.9, 100] each) |
| G3 false alarms, sweep A / sweep B | 560 / 4,000 | 0 / 0 | 0 / 0 |
| G4 interval within Rs 1 | 176 | 105 | 176 |
| G5 width, share of bill: median / max / room-breach median | 176 | 0.0000118 / 0.4281 / 0.1525 | 0.0000069 / 0.0000 / 0.0000 |
| G7 equivalent: metamorphic payout mutants flagged (MR6, MR7, MR12, MR1, MR3, MR10) | 150 or 176 | 87/150, 105/176, 176/176, 161/176, 105/176, 176/176 | all |
| G8 payout − lower end; upper end − payout (max, Rs) | 176 | 0.66; 209,722.13 | 0.51; 0.51 |
| G9 false alarms, B3 test | 300 | 0 [0, 1.26%] (pre-fix 24) | 0 [0, 1.26%] |
| G9 −1% flagged; median width, B3 test | 246 | 39/246; 51.6% (52.7% before P2b) | 246/246 [98.5, 100]; 0.0% |
| G10 missed sub-limit (T09) caught | 54 | 0 (miss 100% [93.4, 100]) | 54 (miss 0% [0, 6.6]) |
| G10 missed proportionate deduction (T07) caught | 60 | 0 (miss 100% [94.0, 100]) | 60 (miss 0% [0, 6.0]) |
| G10 all other 18 types | per type | as in the table below (fixed v1) | every claim caught (miss upper bounds 1.5% to 24.3%) |
| False alarms, B3 dev / hard / B7 | 60 / 100 / 200 | 0 / 0 / 0 | 0 / 0 / 0 |
| False alarms, fresh varied pool (seed 20261129) | 2,000 | 0 [0, 0.19%] (1 before P2b) | 0 [0, 0.19%] |
| False alarms, all controls | 7,220 | 0 [0, 0.05%] (1 before P2b) | 0 [0, 0.05%] |
| B4-1 detection, Anthropic / Google drafts | 53 / 48 | 38 [58.4, 82.0] / 42 [75.3, 94.1] | 53 [93.2, 100] / 48 [92.6, 100] |
| B4-2 false flags, Anthropic / Google drafts | 47 / 52 | 0 [0, 7.6] / 0 [0, 6.9] | 0 [0, 7.6] / 0 [0, 6.9] |

v1 re-checking the stored B4 drafts gives the same flag as stored on 100/100 drafts per generator; v2 differs on 15 (Anthropic) and 6 (Google), all of them wrong drafts v1 missed. G7 note: `reports/03` §4.2 (HEADLINE G7) says each of the six mutants "passes the gate's bound checks"; on the 176 study claims v1 flags MR12 and MR10 payouts on 176/176 and MR1 on 161/176, so that wording does not hold on this corpus (the original measurement's claims were not recorded; not rechecked further).

**Error types on the 300 test claims (v1 as fixed for P2 and P2b; `results/gate_error_types_v1icu.json`)** (miss rate with Wilson 95%; "n" = claims where the error moved the payout by more than Rs 1):

| ID | Error | n | Flagged | Miss rate | Direction |
|---|---|---|---|---|---|
| T01 | Room limit ignored (treated as within entitlement) | 105 | 100 | 4.8% [2.1, 10.7] | over |
| T02 | Ward and ICU limits swapped | 112 | 72 | 35.7% [27.5, 44.9] | 74 over, 38 under |
| T03 | Missed exclusion or waiting period | 25 | 25 | 0.0% [0.0, 13.3] | over |
| T04 | Wrongful repudiation | 246 | 246 | 0.0% [0.0, 1.5] | under |
| T05 | Excl14 supplements paid | 67 | 51 | 23.9% [15.3, 35.3] | over |
| T06 | IRDAI non-payable items paid | 184 | 127 | 31.0% [24.7, 38.0] | over |
| T07 | Missed proportionate deduction | 60 | 0 | 100.0% [94.0, 100.0] | over |
| T08 | Proportionate deduction on exempt heads | 47 | 11 | 76.6% [62.8, 86.4] | under |
| T09 | Missed sub-limit | 54 | 0 | 100.0% [93.4, 100.0] | over |
| T10 | Missed co-payment | 125 | 74 | 40.8% [32.6, 49.6] | over |
| T11 | Co-payment age condition ignored | 17 | 0 | 100.0% [81.6, 100.0] | under |
| T12 | Missed deductible | 135 | 96 | 28.9% [21.9, 37.0] | over |
| T13 | Deductible applied twice | 111 | 37 | 66.7% [57.5, 74.8] | under |
| T14 | Prior use of the sum insured ignored | 14 | 14 | 0.0% [0.0, 21.5] | over |
| T15 | Cumulative bonus ignored | 12 | 2 | 83.3% [55.2, 95.3] | under |
| T16 | Co-payment before deductible | 56 | 8 | 85.7% [74.3, 92.6] | under |
| T17 | Co-payment before sum-insured cap | 66 | 21 | 68.2% [56.2, 78.1] | 13 over, 53 under |
| T18 | Deductible before sub-limit and sum-insured cap | 37 | 9 | 75.7% [59.9, 86.6] | over |
| T19 | One payable line missed (seeded) | 182 | 23 | 87.4% [81.8, 91.4] | under |
| T20 | One payable line counted twice (seeded) | 181 | 126 | 30.4% [24.2, 37.4] | over |

Controls (unmutated engine answers, same 300): 0 false alarms [0, 1.26%] (24 before the P2 fix, all deductible-zero). Scalar perturbations on the same 246 payable claims: −100% 246, −50% 80, −10% 39, −1% 39, +1% 146, +10% 149, +50% 174, +100% 199 flagged. Interval: median width 51.6% of the bill; 13/246 pinned within Rs 1.

**Numbers that moved with the P2b fix (v1, old → new; nothing else moved):**

| Measure | Old (`gate_error_types_v1fix.json` / `gate_v2_comparison.json`) | New (`*_v1icu.json`) |
|---|---|---|
| T01 room limit ignored, flagged | 71/105 (miss 32.4%) | 100/105 (miss 4.8% [2.1, 10.7]) |
| T02 ward and ICU limits swapped | 64/112 (42.9%) | 72/112 (35.7% [27.5, 44.9]) |
| T05 Excl14 supplements paid | 46/67 (31.3%) | 51/67 (23.9% [15.3, 35.3]) |
| T06 non-payable items paid | 113/184 (38.6%) | 127/184 (31.0% [24.7, 38.0]) |
| T10 missed co-payment | 63/125 (49.6%) | 74/125 (40.8% [32.6, 49.6]) |
| T12 missed deductible | 92/135 (31.9%) | 96/135 (28.9% [21.9, 37.0]) |
| T20 line counted twice | 113/181 (37.6%) | 126/181 (30.4% [24.2, 37.4]) |
| Scalar +1 / +10 / +50 / +100% on 246 test claims | 132 / 135 / 170 / 197 | 146 / 149 / 174 / 199 |
| Median interval width, 300 test claims | 52.7% of bill | 51.6% |
| v1 false alarms, fresh 2,000 / all 7,220 controls | 1 / 1 | 0 / 0 |

Unchanged (checked): G1 to G5 and G8 on the 176 study claims; G3 (0/560, 0/4,000); the demo intervals; B4-1/B4-2 flags on all 200 stored drafts; false alarms on the 300 test claims (0); −1% catch on the test claims (39/246); the other 13 error types (all T03, T04, T07, T08, T09, T11, T13 to T19 rows identical). The ICU excess is certain once the stay is ICU, so it now sits in D_lo, which tightens the upper end and catches more overpayments.

Note on T04 and T13: the zero-payout check that catches these is the same check that raises the 24 false alarms.

## Viva answers

**(3) Isn't the gate's lower bound just the engine's answer?** On the claims of Section 7.4, yes: the lower end was within Rs 0.39 to 0.66 of the engine's payout on all 176 claims, because that single policy template fixes every deduction the gate treats as uncertain (`results/gate_interval_position.json`). That is why every −1% underpayment was flagged and 71 of 72 room-cap claims let a +1% overpayment through, and the revised 5.4 and 7.4 now say so and explain it as intended, since underpayment is the policyholder's risk. It is not true in general: on the 300 varied test policies the engine's payout sits a median 38% of the bill above the lower end, and a −1% underpayment is flagged on only 39 of 246 claims (`results/gate_error_types.json`). The gate also shares the engine's admissibility and ambulance rules and the same policy record, so it is a consistency check, not an independent verifier.

**Why were repudiated claims left out of the perturbation test? (E6)** A percentage change of a zero payout is still zero, so the 24 repudiated claims of the 200 could not be perturbed. The gate handles them with an exact rule: if the policy repudiates the claim, any non-zero payout is flagged. In the structural-error run it flagged all 25 paid repudiations and all 246 wrongful repudiations; its known defect is the reverse case, 24 correct zero payouts caused by a deductible.

**Are the 4,000 controls independent? (B3)** They are 4,000 distinct claims (no repeats; 20 seeds × 200 from the first generator), so the 0.096% Wilson bound is correct for claims. They all use one policy template and exercise five combinations of engine stages, so the bound says nothing about other policies. On the 300 varied test policies the gate first flagged 24 correct payouts, all from one defect (a deductible that takes the payout to 0); that defect is now fixed and the count is 0/300. A second v1 defect (ICU excess when proportionate deduction does not apply) gave 1 false alarm in 2,000 fresh varied claims; it is also fixed, and v1 now has no false alarm on 7,220 correct payouts.

**How does the gate do on realistic errors? (B4)** We applied 20 structural errors to the 300 test claims under a plan committed before the run. It catches errors that cross a hard rule (repudiation, sum-insured exhaustion) and misses errors inside the policy's uncertain band: every missed sub-limit (54/54) and missed proportionate deduction (60/60), and most stage-order errors. This is why the engine computes the payout and the gate only checks consistency.

**Why not tighten the gate until it catches everything? (B4, gate v2)** We built that variant: it takes every deduction the policy fixes exactly as the engine does. On our synthetic policies its interval collapses to the engine's payout, it catches all 20 error types and every wrong LLM draft, and it raised no false alarm on 7,220 correct payouts (`results/gate_v2_comparison.json`). But at that point it is a second computation of the engine's rules from the same policy record and disease matcher, so its 100% says nothing beyond the engine's own correctness. We keep the interval gate as the reported design and use the tight variant only to compare someone else's payout with ours.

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

* G9: mark "24/300" superseded by the P2 fix (`b91aec1`): **0/300** [0, 1.26%] (`results/gate_error_types_v1fix.json`); keep the pre-fix row with the reason.
* New G11 | Gate v2 (not the product gate), `gate(..., version=2)`: interval within Rs 1 on 176/176 study and 246/246 payable test claims; all 20 error types caught (T09 54/54, T07 60/60); scalar 704/704 and 176/176 at every overpayment; B4 drafts 53/53, 48/48, false flags 0/99; false alarms 0/7,220 | as stated | Wilson in RB.md | current | `results/gate_v2_comparison.json`, `results/gate_error_types_v2.json` | `python scripts/gate_v2_comparison.py`; `python scripts/gate_error_types.py --version 2 --out results/gate_error_types_v2.json`
* New G12 | v1 false alarms on 7,220 controls (560 + 4,000 sweeps, B3 dev/test/hard, B7, fresh 2,000 varied): **0** [0, 0.05%] after the P2 and P2b fixes (1 after P2 only, the ICU defect; superseded) | 7,220 | Wilson | current | `results/gate_v2_comparison_v1icu.json` → controls | `python scripts/gate_v2_comparison.py --out results/gate_v2_comparison_v1icu.json`
* G9 and G10 (v1 on the 300 test claims): replace with the fixed-v1 values (`results/gate_error_types_v1icu.json`): false alarms 0/300; −1% 39/246; median width 51.6%; error-type rows as in the table above (T01 100/105, T02 72/112, T05 51/67, T06 127/184, T10 74/125, T12 96/135, T20 126/181; others unchanged). Keep the pre-fix rows as superseded with the reason (P2, P2b).
* B4-1/B4-2: add "Re-checked 28 Nov with the P2-fixed gate: same flag on 200/200 stored drafts (`results/gate_v2_comparison.json`)."
* G7: add "On the 176 study claims v1 flags MR12 and MR10 payout mutants 176/176 and MR1 161/176 (`results/gate_v2_comparison.json`), so 'passes the gate's bound checks' does not hold there."

LIMITATIONS P2: replace with "**Fixed 28 Nov (`b91aec1`).** The zero-payout check now accepts 0 when the deductible absorbs the smallest possible balance: 0 of 660 benchmark cases flagged (was 40 of 660; 24 of 300 on B3 test)." New P2b: "**Fixed 28 Nov (`742a22d`). v1 missed the ICU excess when proportionate deduction does not apply** (`_room_excess` counted the room head only), so it could flag a correct ICU payout: 1 of 2,000 fresh varied cases, 0 of 660 benchmark cases, none possible on the October corpus. Now 0 of 7,220 controls; known-answer test `test_v1_counts_the_icu_excess_without_proportionate_deduction`." P3: add "Gate v2 (not the product gate) removes this looseness; see G11." New P3b: "On varied policies the gate misses structural errors inside the uncertain band: missed sub-limit 54/54, missed proportionate deduction 60/60, co-pay before deductible 48/56 (G10). D_hi takes the smallest sub-limit in the policy whatever the diagnosis, so the lower end is loose whenever a policy has sub-limits."

REPORT_FOR_REVIEW: "B1 to B4, E6, X1, H6, H10 answered in `reports/review/RB.md`; new runs `results/gate_error_types.json`, `results/gate_interval_position.json` (no API, $0). The 704/704 underpayment result holds only on the one-template corpus; Figure 7.5's ≥ +50% bar must become +50% 161/176 and +100% 171/176."

PROGRESS: "28 Nov, RB: gate review evidence (B1 to B4, E6, X1): structural-error run on the 300 test claims under a committed design; 4,000 controls shown distinct but one template."

## Blocked

(Done since the first pass: the P2 zero-payout fix, `b91aec1`; gate v2 as a separate mode; Option A decided; the P2b ICU fix, `742a22d`.)
1. **Figure 7.5 source.** The end-semester figure is not generated by any script in the repository (`scripts/make_paper_figures.py` writes the HTML paper's CSVs, not this figure). Whoever holds the figure file must redraw it with the eight bars above.
2. Edits overlapping other owners (Abstract with H4; Discussion with H15; Conclusion; Limitations numbering with H16/A3/X3; 7.5 with C2/X14): the lead should merge them in one pass.
