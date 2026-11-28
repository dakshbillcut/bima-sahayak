# AV3: the wording order as the default stage order, keys_v3, and every stored run re-scored

Agent AV3, branch `lead/av3` (from `b5de90f`, `lead/integ` merged at `93c8ca8`), 28 Nov 2026. Owner decision
(`OWNER_ANSWERS_28NOV.md` §5 item 1): "Every policy uses the insurers' wording order (deductible and co-payment on
the admissible amount, then the sum-insured cap). Make it keys_v3 beside v1 and v2 (all kept), re-score every
stored run on it at no cost, and use v3 for the paper's main numbers with v1 and v2 in the appendix." Cost:
**USD 0** (no API call, no GPU). Synthetic claims, bills and letters throughout. Paper text below uses the Indian
digit grouping (Rs 4,81,663.66), as the owner asked, which overrides the brief's house style.

## 0. Read this first: what v3 does to the language-model scores

Every stored B3 prompt carried the cap-first order in its system prompt (`SYSTEM` in
`src/bima/models/deduction_a1.py`: "5. cap at the balance sum insured / 6. subtract the deductible / 7. apply
co-pay to what remains"). The hand-calculation kit gave the same order (`scripts/build_handcalc_kit.py`, "Rule
order"). So on the claims whose key the order moves, the models and the two authors did what they were told, and
v3 marks them wrong:

- Of all 1,080 stored B3 answers on order-moved claims (every run, effort and set), **944 give the cap-first key,
  6 the wording key** (all 6 by Haiku 4.5 direct), 127 neither, 3 unparsed (`results/b3_rescore_v3.json` →
  `answers_on_order_moved_claims`).
- Every strong arm loses exactly the 18 order-moved test claims: Fable 5.2 direct 299 → 281 of 300; on the other
  282 claims v2_wait and v3 are identical for every arm (checked by the script).
- The authors' adjudicated figures differ from v3 on the 3 kit claims the order moves (37 of 40).

The paired tests do not move (the strong models fail the same 18 claims): the 50-pair family has 45 significant
pairs on v3 as on v2_wait, the 55-pair family 48, and the Fable 5.2 v. Opus 5.5 p-values are unchanged.

**Recommendation (owner to confirm, 2 minutes):** follow the decision, with v3 as the main key set, but state in
Section 7.2 that the prompts gave the cap-first order and report the 282 unmoved claims beside the 300. The edits
below do that. The alternative, keeping v2_wait as the main key set for the language-model comparison only
(Section 7.2), with v3 for the engine, gate, C3, A4 and Section 7.5, is listed in Blocked item 1.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| D1 (owner §5.1) | CHANGE | Engine: the wording order (deductible, co-pay, then the sum-insured cap) is the default for every policy; the old order stays reachable as `adjudicate(..., order="cap_first")` / `with stage_order("cap_first")`; each order's result states the other order's figure when they differ; typed top-ups keep the wording order in both modes. Gate v1/v2 intervals and MR9 follow the order. New prompt `SYSTEM_WORDING_ORDER` and `system_for()`; `SYSTEM` (what every stored run saw) unchanged; `describe_policy` unchanged (it carries no order text, so no new sheet version was needed). | `src/bima/engine/claims.py`, `src/bima/eval/gate.py`, `src/bima/eval/metamorphic.py`, `src/bima/models/deduction_a1.py`; tests `tests/test_engine_stage_order.py` (17) | Done |
| D1 keys | RUN | `keys_v3.json` for B3 and B7 beside v1 and v2 (locked sets and `keys_v2.json` untouched; v1, v2_wait, v2_both recomputed cap-first equal `keys_v2.json` on all 660 claims). Moved: **B3 test 18, dev 5, hard 20, B7 5**, the same claims and amounts as RD's sensitivity in every reading. The merge of `lead/integ` moved no v3 key (hashes identical before and after). | `data/benchmarks/b3/keys_v3.json`, `data/benchmarks/b7/keys_v3.json`, `results/b3_rekey_order.json`, `scripts/b3_rekey_order.py`, `tests/test_b3_rekey_order.py` | Done |
| D1 re-score | RUN | Every stored run re-scored on v3: B3 analysis (test, stress, pass^3, M2/M3, 50-pair McNemar + BH), review grid with the Fable 5.2 CoT arm (55-pair, PAL v. direct, Fable method pairs), the three review families, B7 (SHA256SUMS checked), C3, A4 (independent reference calculator, own wording-order code), gate studies, Section 7.5 drafts, cost table. In each, the old readings reproduce the committed file exactly, or the script stops. | Section "New evidence" | Done |
| Found | CHANGE | Gate defect exposed by the wording order: an ICU stay billed on the room head got no room excess in the gate, so gate v1 flagged the engine's own payout on the demo claim `icu_high_value` (cap first hid it). Fixed (tests first); every committed gate file still reproduces in the cap-first order; silent-bug entry 31 added and caught on its own. | `src/bima/eval/gate.py`, `tests/test_gate_icu_on_room_head.py`, `scripts/verify_silent_bugs.py` | Done |

### Merge, file names, scripts not re-run

- `lead/integ` (`93c8ca8`, areg) merged into `lead/av3`; `claims.py` merged without conflict (areg's IRDAI 151
  constants and the stage-4 ICU field, with this stage-order change); fixtures re-recorded after the merge (only
  `adjudicate_icu_high_value.json` and `_PROVENANCE.json` differ from integ: the wording-order payout and
  warning). After the merge `keys_v3.json` hashes are identical (no v3 key moved), and every old reading
  reproduces its committed file again (B3, grid, review stats, C3, B7, gate studies, Section 7.5, A2, A6).
- Names for `scripts/make_report_figures.py --keys v3`: `results/b3_review_grid_v3.json` (key `grid.v3`),
  `results/b3_rescore_v3.json` (key `headline.v3.m3`), `results/gate_interval_position_v3.json`. Other v3 files:
  `results/gate_error_types_v3.json`, `results/gate_error_types_v2gate_v3.json`, `results/gate_v2_comparison_v3.json`,
  `results/b7_rescore_v3.json`, `results/b3_handcalc_v3.json`, `results/b4_rescore_v3.json`,
  `results/review_b3_stats_v3.json`, `results/cost_latency_per_claim_v3.json`,
  `results/a4_claims_eval_text_wording.json`, `results/a2_personal_eval_v3.json`, `results/a6_portfolio_eval_v3.json`.
- Pinned to `cap_first` because they define or describe the earlier keys: `scripts/b3_rekey_medical.py`,
  `scripts/rescore_b7_medical.py`, `scripts/review_rd_evidence.py`. Given `--order`/`--v3`: the gate scripts, the
  cost table, `review_b3_stats.py`. Checked in both orders with identical output: `scripts/a2_awards_engine_check.py`
  (the 80 awards). Not re-run, and would use the wording order if re-run now (pin with `stage_order("cap_first")`
  to reproduce their files): `scripts/demo_synthetic_bills.py`, `engine_rule_impact.py`, `measure_spec_change.py`,
  `medical_match_library_impact.py`, `make_paper_figures.py`, `run_gate_study.py`, `gate_soundness_sweep.py`, the
  A1 and holdout runners (`ground_truth()`), `eval_factlock.py`. `scripts/run_b3.py` and `run_b3_review.py` still
  send `SYSTEM` (cap first) and their `load()` already stops on a moved frozen key.

## Moved claims (v2_wait → v3; v3_both moves the same claims by the same amounts from v2_both)

All are higher in v3 (the wording order never pays less: min(A − d, S) ≥ min(A, S) − d). "Cause": which late stage
the order moves ahead of the cap (both = deductible and co-pay). Amounts in Rs.

**B3 test (18 of 300; 4 medium, 14 hard; 5 deductible, 10 co-pay, 3 both; +Rs 3,900 to +Rs 1,00,000, total
Rs 5,06,671.75):**

| Claim | Stratum | v2_wait | v3 | Change | Cause |
|---|---|---|---|---|---|
| `B3-20261111-00038` | medium | 1,83,000.00 | 1,99,330.00 | +16,330.00 | deductible |
| `B3-20261111-00231` | medium | 86,400.00 | 96,000.00 | +9,600.00 | co-pay |
| `B3-20261111-00285` | medium | 1,02,600.00 | 1,14,000.00 | +11,400.00 | co-pay |
| `B3-20261111-00315` | medium | 1,49,600.00 | 1,87,000.00 | +37,400.00 | co-pay |
| `B3-20261111-00180` | hard | 2,08,800.00 | 2,28,804.75 | +20,004.75 | co-pay |
| `B3-20261111-00212` | hard | 49,600.00 | 62,000.00 | +12,400.00 | co-pay |
| `B3-20261111-00318` | hard | 63,200.00 | 79,000.00 | +15,800.00 | co-pay |
| `B3-20261111-00322` | hard | 3,50,000.00 | 4,06,045.00 | +56,045.00 | deductible |
| `B3-20261111-00345` | hard | 4,27,500.00 | 4,45,689.00 | +18,189.00 | both (C3 kit) |
| `B3-20261111-00364` | hard | 2,93,000.00 | 3,43,000.00 | +50,000.00 | deductible |
| `B3-20261111-00440` | hard | 2,47,200.00 | 2,86,624.00 | +39,424.00 | co-pay |
| `B3-20261111-00532` | hard | 96,300.00 | 1,03,270.50 | +6,970.50 | co-pay |
| `B3-20261111-00670` | hard | 2,24,000.00 | 2,69,280.00 | +45,280.00 | both |
| `B3-20261111-00704` | hard | 51,000.00 | 76,000.00 | +25,000.00 | deductible |
| `B3-20261111-00740` | hard | 2,30,000.00 | 3,30,000.00 | +1,00,000.00 | deductible |
| `B3-20261111-00778` | hard | 35,100.00 | 39,000.00 | +3,900.00 | co-pay |
| `B3-20261111-00817` | hard | 4,27,500.00 | 4,55,728.50 | +28,228.50 | both (C3 kit) |
| `B3-20261111-00847` | hard | 96,300.00 | 1,07,000.00 | +10,700.00 | co-pay (C3 kit) |

**B3 dev (5 of 60; all hard stratum; +Rs 808.53 to +Rs 60,502.21):** `B3-20261112-00100` 96,300.00 → 97,108.53
(co-pay); `-00108` 2,67,200.00 → 3,27,702.21 (co-pay); `-00113` 1,92,800.00 → 2,41,000.00 (co-pay); `-00114`
4,000.00 → 51,228.00 (both); `-00137` 61,000.00 → 72,745.00 (deductible).

**B3 hard (20 of 100; 3 deductible, 5 co-pay, 12 both; +Rs 54 to +Rs 1,02,800):** `B3-20261113-00891` 31,200.00 →
39,000.00; `-01140` 3,75,300.00 → 3,75,354.00; `-01283` 25,200.00 → 1,28,000.00; `-01671` 2,20,000.00 →
2,95,935.00; `-01756` 53,600.00 → 76,544.02; `-01893` 2,78,000.00 → 3,28,000.00; `-02846` 1,30,500.00 →
1,45,000.00; `-03213` 34,000.00 → 1,34,000.00; `-03313` 4,05,000.00 → 4,53,987.00; `-03741` 34,200.00 →
63,000.00; `-03892` 81,000.00 → 1,02,996.00; `-04453` 60,300.00 → 81,139.50; `-04528` 2,47,500.00 →
3,00,000.00; `-04688` 3,60,000.00 → 3,84,152.00; `-04881` 36,000.00 → 65,000.00; `-04920` 4,13,100.00 →
4,50,000.00; `-05436` 29,700.00 → 90,000.00; `-05677` 2,44,800.00 → 3,06,000.00; `-06185` 2,70,000.00 →
3,00,000.00; `-06388` 2,52,900.00 → 3,47,449.50 (per-claim causes in `results/b3_rekey_order.json`).

**B7 (5 of 200; +Rs 729 to +Rs 60,000):** `B7-20261120-00020` 2,65,500.00 → 2,66,229.00 (co-pay); `-00124`
2,40,000.00 → 3,00,000.00 (co-pay); `-00151` 1,72,800.00 → 1,92,000.00 (co-pay); `-00158` 1,00,000.00 →
1,25,000.00 (deductible); `-00170` 0.00 → 16,396.00 (both: cap first, the deductible took the whole capped
balance).

**Comparison with RD's sensitivity (`results/review_rd.json`, `d1_order_sensitivity_b3_b7`):** identical claim
sets (18 / 5 / 20 / 5) and identical amounts, in all three readings. No difference to explain: RD typed every
policy as a top-up, which is the same arithmetic as the wording order for a per-claim deductible.

**Two notes.** (a) B7's reference is the engine on the audit's conversion of the true lines, not the key itself;
on `B7-20261120-00020` that conversion already differs from the key in every reading (Rs 2,63,556 against
Rs 2,65,500; the converted lines carry Rs 7,220 of non-payables, the key Rs 4,250), so the cap does not bind there
and the order does not move B7's reference on that case; it moves on the other 4. (b) Sub-limits: v3 follows the
v2 convention. `v3` = wording order + v2_wait match (sub-limits literal, as the models' sheets said); `v3_both` =
wording order + v2_both. Both readings are in every result file; v3 is the main one.

## Numbers: v1 / v2_wait → v3 (and v3_both where it differs)

**B3 test set, 300 claims, run 0, default effort (Table 7.1; `results/b3_review_grid_v3.json`):**

| Arm | v1 | v2_wait | v3 [95% CI] | v3 on the 282 unmoved claims | v3 catastrophic | v3 MAE Rs |
|---|---|---|---|---|---|---|
| Fable 5.2 direct | 296 (98.7%) | 299 (99.7%) | 281 (93.7%) [90.3, 95.9] | 281/282 (99.6%) | 10 | 2,195 |
| Fable 5.2 CoT | 295 (98.3%) | 298 (99.3%) | 280 (93.3%) [89.9, 95.6] | 280/282 | 11 | 2,249 |
| Fable 5.2 PAL | 297 (99.0%) | 298 (99.3%) | 280 (93.3%) [89.9, 95.6] | 280/282 | 11 | 2,594 |
| Opus 5.5 PAL | 295 (98.3%) | 294 (98.0%) | 276 (92.0%) [88.4, 94.6] | 276/282 | 12 | 3,578 |
| Opus 5.5 CoT | 291 | 292 | 274 (91.3%) [87.6, 94.0] | 274/282 | 12 | 3,458 |
| Opus 5.5 direct | 286 | 287 | 269 (89.7%) [85.7, 92.6] | 269/282 | 17 | 5,386 |
| Sonnet 5.5 direct | 292 | 293 | 275 (91.7%) [88.0, 94.3] | 275/282 | 14 | 3,074 |
| Haiku 5.5 structured | 230 | 225 | 208 (69.3%) [63.9, 74.3] | 208/282 | 50 | 13,504 |
| Haiku 4.5 direct | 24 | 24 | 24 (8.0%) [5.4, 11.6] | 23/282 | 194 | 62,104 |

All 24 rows (23 run, Fable 5.2 structured "not run") are in `reports/review/AV3_tables.md`. v3_both is 3 claims
lower than v3 for every strong arm (Fable 5.2 direct 278, Opus 5.5 PAL 273): the three sub-limit claims of the
v2_both caveat (00003, 00275, 00352), where the models followed their sheet's keyword sub-limit rule.

- McNemar + BH: 50-pair pre-specified family 43 (v1) / 45 (v2_wait) / **45 (v3)**; 55-pair family with the Fable
  5.2 CoT arm 46 / 48 / **48**; PAL v. direct within model 3 / 2 / **2**; Fable 5.2 method pairs 0 / 0 / **0**.
  Fable 5.2 v. Opus 5.5: PAL +1.3 points, p_BH 0.135 (v3, = v2_wait); CoT +2.0, p_BH 0.079; direct +4.0, p_BH
  0.00064. Opus 5.5 PAL v. direct p_BH 0.131 on v3 (0.098 v2_wait).
- Excluding the 36 ambulance-ambiguous claims (n 264): Fable 5.2 (all three methods) and Opus 5.5 PAL each
  246/264 = 93.2% [89.5, 95.6] on v3 (v2_wait 100.0%). Excluding ambulance and the 11 audit-flagged (n 259):
  241/259 = 93.1% [89.3, 95.6] each.
- pass^3, Opus 5.5 PAL, 100 hard test claims: 99 (v1) / 100 (v2_wait) / **86 [77.9, 91.5] (v3)**.
- Stress set (100 hard claims, 4+ interacting rules): highest 99 (v1, v2_wait; Sonnet 5.5 CoT) → **79 [70.0, 85.8]
  (v3; Sonnet 5.5 direct and CoT)**; Opus 5.5 PAL 95 → 75.
- Effort (direct; `results/review_b3_stats_v3.json`): Sonnet 5.5 default / low / medium 97.7 / 77.3 / 72.7%
  (v2_wait) → **91.7 / 71.3 / 66.7%** (v3); default v. low and v. medium p_BH < 1e-6; low v. medium 31 v. 17
  discordant, p_BH 0.106 (unchanged); Opus 5.5 default / low / high 89.7 / 91.3 / 91.0% on v3, all p_BH ≥ 0.317.
- PAL − direct (v3): Haiku 4.5 +56.0 points (v2_wait +62.0), Opus 5.5 +2.3, Fable 5.2 −0.3, Sonnet 5.5 −5.0,
  Sonnet 4.6 −4.7 (−5.7), Haiku 5.5 −3.0 (−3.3); cost multiple 1.5 to 6.1 (unchanged).
- Dev pilot and all labels: `results/b3_rescore_v3.json` → `pilot_dev`, `per_label`.

**Table 7.1b on v3 (`results/cost_latency_per_claim_v3.json`; gap to engine in points):** Fable 5.2 direct 93.7%,
gap 6.3, catastrophic 10, MAE 2,195; CoT 93.3%, 6.7, 11, 2,249; PAL 93.3%, 6.7, 11, 2,594; Opus 5.5 PAL 92.0%,
8.0, 12, 3,578; Sonnet 5.5 direct 91.7%, 8.3, 14, 3,074; Haiku 5.5 structured 69.3%, 30.7, 50, 13,504; Haiku 4.5
direct 8.0%, 92.0, 194, 62,104; Sonnet 5.5 low 71.3% (38, 6,965), medium 66.7% (49, 7,971). Cost per claim
unchanged (US$0.0003 to US$0.0395). Engine agreement with its own reference 300/300 in v1, v2_wait and v3. Engine
time in the v3 file: 0.10 ms per claim, 0.27 ms with parsing and the gate (median of 10 passes on the shared
machine); the paper can keep the committed 0.08 ms / 0.25 ms (`results/cost_latency_per_claim.json`), since the
stage order does not change the work done and both are under 1 ms.

**A2 personal estimate (E6) and A6 portfolio, on v3 (`results/a2_personal_eval_v3.json`,
`results/a6_portfolio_eval_v3.json`):** these were not in the task list but use the engine against their own
cap-first arithmetic, so the new engine default would have broken them silently (a probe with only the engine in
the wording order gave A2 28/30 users and A6 94/100 households). Each reference calculator now has its own `ORDER`
setting (own code, no engine import added), set with the engine's by `scripts/eval_reference_order.py`. On v3 both
sides use the wording order and every count is unchanged: A2 users exact 30/30, room options 90/90; A6 households
100/100, basket claims 411/411. The cap-first run reproduces both committed summaries
(`results/a2_personal_eval_cap_first.json`, `results/a6_portfolio_eval_cap_first.json`).

**C3 manual verification (`results/b3_handcalc_v3.json`; the adjudicated figures are the reference):** engine v.
adjudicated 39/40 (v1), 40/40 (v2_wait, v2_both) → **37/40 [80.1, 97.4] (v3 and v3_both)**; without the 4
ambulance-flagged claims 36/36 → 33/36. The 3 differences are `00345`, `00817` and `00847`, where both authors
followed the kit's printed rule order (sum-insured cap, then deductible, then co-pay; their notes say "SI cap
500,000.00 HIT; deductible 25,000.00; co-pay 10%"). Each person's own figure: 40/40 (v1), 39 (v2_wait) → 36/40
(v3), 35/40 (v3_both). This is a rule difference, not an arithmetic error; the agreement in the order the kit
stated is still 40/40.

**A4 claim reader, text, 140 test claims (`results/a4_claims_eval_text_wording.json`; reference calculator
`settle()` with its own wording-order code, no engine import, run through `scripts/eval_a4_claims_order.py`):**
the order moves the truth on 5 test claims (C063, C136, C154: 2,25,000 → 2,50,000; C145: 2,40,000 → 2,50,000;
C164: 1,40,000 → 1,50,000) and 3 dev claims (C007, C025, C057). Every E5b count is unchanged on v3:
policy-should-pay 140/140, wrongful found 115/116, precision 115/115, correct cuts called unsupported 0/434, owed
122/122, truth repudiates 18, F1 0.996 [0.986, 1.000]; dev 60/60. In the cap-first order today's code gives
139/140 (C145): since RD's change the Star Group Top Up spec (SHAHLGP21567V012021) is typed as a top-up, so the
product uses the wording order on it while a cap-first reference does not
(`results/a4_claims_eval_text_cap_first.json`). The merge re-parsed specs moved some A4 rows' amounts in both
orders; the counts above are on the merged code.

**Gate on the 300 B3 test claims (G9b/G10b → v3, `results/gate_error_types_v3.json`; the reference is the current
engine, so it moves with the order):** false alarms 0/300 [0, 1.26%] (unchanged); −1% flagged 39/246 (unchanged);
median interval width 51.6% → **52.1%**; pinned within Rs 1 13/246 (unchanged). Error types that changed (caught /
claims where the payout changed): T01 100/105 → 103/108; T02 72/112 → 74/117; T05 51/67 → 56/73; T06 127/184 →
134/192; T07 0/60 → 0/62; T10 74/125 → 66/118; T12 96/135 → 90/132; T13 37/111 → 37/109; T14 14/14 → 10/10; T15
2/12 → 1/9; T19 23/182 → 23/188; T20 126/181 → 133/189. The three order errors are restated against the new order:
T17 "cap before co-payment" 2/12 (was "co-pay before cap" 21/66), T18 "deductible before sub-limit" 0/29 (9/37), and
new **T21 "cap before deductible and co-payment (the old order)" 2/18 [miss 67.2%, 96.9%]**; T16 (co-pay before
deductible) 8/56 unchanged. Gate v2 (`results/gate_error_types_v2gate_v3.json`): every type caught, T21 18/18,
false alarms 0/300.

**Gate on the October generator (G1 to G5, G12, G13; `results/gate_interval_position_v3.json`,
`results/gate_v2_comparison_v3.json`):** unchanged on v3: 704/704 underpayments; +1/+10/+50/+100% flagged
105/109/161/171 of 176; 0 false alarms on 560 and 4,000 controls and on all 7,220 controls (v1 and v2); lower end
within Rs 0.39 to 0.66 of the payout on all 176. The order changes the engine's payout on some control claims (the
stage patterns with a sum-insured cap step grow from 6 to 8 of 560 and 51 to 62 of 4,000) without a false alarm.
Demo claim `icu_high_value` (E3-type interval): Rs 4,27,500 pinned → payout **Rs 4,81,663.66**, interval
Rs 4,81,663.14 to Rs 5,00,000.50 (the cap no longer pins it). Room-upgrade demo claim (E2, E3): unchanged
(Rs 1,48,275; interval Rs 1,48,274.50 to Rs 2,12,850.50).

**Section 7.5, LLM drafts (`results/b4_rescore_v3.json`; 100 claims from the October generator; the reference is
re-keyed by the order alone):** 2 claims move (`MAN-202406-4701`, `MAN-202503-1248`: Rs 2,70,000 → Rs 3,00,000),
and both models drafted the cap-first Rs 2,70,000 on both. Drafts correct 47% / 52% → **45% / 50%**; incorrect
53 / 48 → 55 / 50. Gate: Haiku 4.5 drafts 38/53 → **40/55 (72.7% [59.8, 82.7])**, Gemini 2.5 Flash-Lite 42/48 →
**44/50 (88.0% [76.2, 94.4])**, false flags 0/99 → **0/95** (0/45, upper 7.9%; 0/50, upper 7.1%); together 80/101 →
**84/105**. After replacement 85% and 94% (unchanged; +40 and +44 points, was +38 and +42). Chain-of-verification:
missed 13.2% / 18.8% → 12.7% / 18.0%; false alarms 25.5% / 36.5% → **22.2% / 34.0%**. Haiku 4.5 judge: misses 100%
(Haiku drafts) and 98% (Gemini drafts, 1 of 50 flagged). Gemini 2.5 Flash-Lite judge: after 20% / 23% → 19% / 22%
(−26 and −28 points; was −27 and −29). Self-consistency (Gemini): missed 39.6% → 42.0%, false alarm 51.9% → 54.0%.

**B7 bill reading, 600 images (`results/b7_rescore_v3.json`; letters v2 priced cap first, not re-priced):** payable
exact, current heads: OCR + rules 444 → 443, Haiku 5.5 OCR 476 (=), Flash-Lite OCR 472 (=), vision Haiku 5.5 462
(=), vision Flash-Lite 471 → **470**, vision Sonnet 5.5 161/200 (=). Wrongful-deduction F1 falls 0.02 to 0.03 for
every arm (e.g. vision Flash-Lite 0.723 → 0.701, false positives 21 → 32), because 4 letters (00124, 00151, 00158,
00170) were priced in the cap-first order and are no longer consistent with the v3 reference (196/200 letters
consistent): the audit then calls their correct cap-first deductions unsupported. Re-pricing the letters is
needed before B7's v3 F1 is a fair figure (Blocked item 3).

**Examiner's top-up case (N-RD-1):** untyped ordinary spec Rs 5,00,000 → **Rs 7,00,000** (the default now);
cap-first Rs 5,00,000.

## Paper edits

Edits for the main text use v3, with v1 and v2_wait moved to a new Appendix Table A.4. Each block supersedes the
P-block named; OLD is that P-block's NEW text where the review already rewrote the sentence, otherwise the PDF.

**AV3-1 · report page 13, Section 5.3, paragraph after Table 5.2 (supersedes P34)**
OLD: Order matters because the deductions do not commute, so the order is stated once and tested. Policy wordings that state an assessment order differ from it in one respect: all 30 such clauses we could read (Care and Niva Bupa wordings) apply the deductible before the claim is deducted from the sum insured, and 28 apply the co-payment first as well. For products typed as top-ups (8 of the 130 specifications), the engine therefore applies the deductible and co-payment before the sum-insured cap, with a super top-up's deductible counted over the policy year. For other policies it keeps the order above and states the alternative amount whenever the cap binds. Applied to every benchmark policy, the wording order would raise 18 of the 300 test reference answers.
NEW: Order matters because the deductions do not commute, so the order is stated once and tested. The engine applies the deductible and then the co-payment to the admissible amount and caps the result at the balance sum insured. This is the order the policy wordings state: all 30 assessment-order clauses we could read (Care and Niva Bupa wordings) apply the deductible before the claim is deducted from the sum insured, and 28 apply the co-payment first as well. A super top-up's deductible is counted over the policy year. The engine's first version capped the claim before the deductible and the co-payment; that order produced the reference answers used for the earlier results (Appendix Table A.4) and is kept so they can be reproduced. On the 300 test claims the two orders give different reference answers for 18 claims, each higher in the wording order, by Rs 3,900 to Rs 1,00,000.
(The rest of P34's NEW, from "When a policy record does not list the heads..." to the end, stays.)

**AV3-2 · report page 13, Figure 5.2 (box labels) and Table 5.2 rows 6 to 8 (supersedes P33)**
OLD (figure labels): 6 Sum- insured cap (+ bonus) 7 Deductible 8 Co-payment
NEW (figure labels): 6 Deductible 7 Co-payment 8 Sum-insured cap (+ bonus)
OLD (table rows): 6 Sum-insured cap | Sum insured plus bonus; 7 Deductible | Applied before co-payment; 8 Co-payment | Applied to what remains
NEW (table rows): 6 Deductible | Taken from the admissible amount (over the policy year for a super top-up); 7 Co-payment | Applied to what remains; 8 Sum-insured cap | Sum insured plus bonus, less earlier use this policy year
Note: P33's top-up note is no longer needed, because every policy now uses this order.

**AV3-3 · report page 21, Section 9, Limitation 3, second sentence (supersedes the D1 sentence of P84 item 3)**
OLD: The stage order is a modelling choice, and the engine follows the wordings' deductible-first order only for products typed as top-ups.
NEW: The stage order follows the policy wordings that state one (deductible, co-payment, then the sum-insured cap); no IRDAI document we hold prescribes it, and a policy that caps first would pay less on claims that exceed the sum insured.

**AV3-4 · report page 17, Section 7.2, test-set paragraph (supersedes P57)**
OLD: The reference answers were first computed with a literal keyword match of the specified-disease list. We later matched that list by cited ICD-10 disease group, which moves five test claims to repudiation. Table 7.1 gives every model and method run on the test set against both sets of reference answers. With the medical match, Fable 5.2 agreed with the reference on 99.7% of claims with direct answers [98.1, 99.9], on 99.3% with chain-of-thought and on 99.3% with PAL, and Opus 5.5 on 98.0% with PAL [95.7, 99.1]. With the keyword match the Fable 5.2 figures are 98.7%, 98.3% and 99.0%, and Opus 5.5 with PAL scores 98.3%. Paired McNemar tests between models within each method (55 comparisons, Benjamini–Hochberg correction) were significant for 48 pairs with the medical match and 46 with the keyword match. They do not separate Fable 5.2 from Opus 5.5 with PAL (+1.3 points, adjusted p = 0.13; keyword match 0.65) or with chain-of-thought (+2.0 points, adjusted p = 0.08), and Fable 5.2's three methods do not differ from one another (adjusted p = 1.0 for each pair). With direct answers Fable 5.2 is ahead of Opus 5.5 (+4.0 points, adjusted p < 0.001; keyword match 0.008). With PAL, Opus 5.5 answered all 100 hard claims correctly in all three independent runs (pass^3, the fraction of claims answered correctly in all three independent runs: 100% [96.3, 100.0]; 99.0% with the keyword match).
NEW: The current reference answers match the specified-disease list by cited ICD-10 disease group and apply the deductible and co-payment before the sum-insured cap (Section 5.3). The language models were run before both changes. Their system prompt listed the earlier order, with the sum-insured cap before the deductible and the co-payment, and on the 18 test claims where the two orders differ almost every answer followed the prompt (944 of the 1,080 stored answers on such claims across all runs and sets; 6 gave the current reference). Table 7.1 gives every model and method run on the test set against the current reference answers, and Appendix Table A.4 against the two earlier sets. Fable 5.2 agreed with the reference on 93.7% of claims with direct answers [90.3, 95.9], on 93.3% with chain-of-thought and on 93.3% with PAL, and Opus 5.5 on 92.0% with PAL [88.4, 94.6]. On the 282 claims where the order does not matter, the same figures are 99.6%, 99.3%, 99.3% and 97.9%. Paired McNemar tests between models within each method (55 comparisons, Benjamini–Hochberg correction) were significant for 48 pairs. They do not separate Fable 5.2 from Opus 5.5 with PAL (+1.3 points, adjusted p = 0.13) or with chain-of-thought (+2.0 points, adjusted p = 0.08), and Fable 5.2's three methods do not differ from one another (adjusted p = 1.0 for each pair). With direct answers Fable 5.2 is ahead of Opus 5.5 (+4.0 points, adjusted p < 0.001). These comparisons are the same with the earlier reference answers, because every strong configuration answered the 18 claims the same way. With PAL, Opus 5.5 answered 86 of the 100 hard claims correctly in all three independent runs (pass^3, the fraction of claims answered correctly in all three independent runs: 86% [77.9, 91.5]; 100% with the earlier order).
(The audit sentences that follow stay, with these figures replaced:) OLD: Without these claims (keyword match, post hoc), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL, and Opus 5.5 scores 99.0% [97.0, 99.7] with PAL. → NEW: Without these claims (post hoc, keyword match and the earlier order, Appendix Table A.4), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL, and Opus 5.5 scores 99.0% [97.0, 99.7] with PAL. OLD: Without them, Fable 5.2 (all three methods) and Opus 5.5 with PAL each score 99.6% [97.9, 99.9] with the keyword match and 100.0% [98.6, 100.0] with the medical match. → NEW: Without them, Fable 5.2 (all three methods) and Opus 5.5 with PAL each score 93.2% [89.5, 95.6] (earlier order: 100.0% [98.6, 100.0]). OLD: The highest was Sonnet 5.5 with chain-of-thought, at 99% [94.6, 99.8] with either match. → NEW: The highest were Sonnet 5.5 with direct answers and with chain-of-thought, at 79% [70.0, 85.8] (99% with the earlier order).

**AV3-5 · report page 17, Section 7.2, manual-verification sentence (supersedes the result sentences of P58)**
OLD: The engine agreed within Rs 1 with the adjudicated answer on 39 of 40 claims with the keyword match [87.1, 99.6] and on 40 of 40 with the medical match [91.2, 100.0], whether or not sub-limits are also matched medically. The one difference, claim 00093, is the waiting-period reading described above.
NEW: The engine agreed within Rs 1 with the adjudicated answer on 37 of 40 claims [80.1, 97.4]. The three differences (claims 00345, 00817 and 00847) are claims where the sheet's rule order, which put the sum-insured cap before the deductible and the co-payment, gives a different answer from the current order; both authors followed the sheet. In that earlier order the engine agreed on 40 of 40 [91.2, 100.0] with the medical match and on 39 of 40 with the keyword match, where claim 00093 is the waiting-period reading described above.

**AV3-6 · report page 17, Table 7.1 (supersedes P59)**
NEW (table): the v3 grid in `reports/review/AV3_tables.md` ("Test set, run 0, default effort"; 24 rows, Fable 5.2 structured JSON "not run"), columns: Model | Method | Agreement [95% CI] | Catastrophic | MAE (Rs) | Agreement on the 282 claims the order does not move | Cost per claim (US$); plus the two effort rows "Sonnet 5.5 | direct, low effort | 71.3% [66.0, 76.2] | 38 | 6,965 | 214 of 282 | 0.0041" and "Sonnet 5.5 | direct, medium effort | 66.7% [61.2, 71.8] | 49 | 7,971 | 200 of 282 | 0.0042". The keyword-match and earlier-order columns move to Appendix Table A.4.
NEW (caption): Table 7.1: Agreement within Rs 1 with the reference answers on the 300-claim stratified test set, by model and method (one run, default effort unless stated). Reference: the specified-disease list matched by cited ICD-10 disease group, and the deductible and co-payment applied before the sum-insured cap (Section 5.3). The models' prompt gave the earlier order (cap first), which differs on 18 claims; the last agreement column leaves those 18 out. Catastrophic: more than 10% off the reference, or no parseable answer. Cost per claim: run cost divided by 300 at the Message Batches price. Appendix Table A.4 gives the same rows against the two earlier reference sets.
Note: `results/b3_rescore_v3.json` → `test_unmoved_claims` holds the 282-claim cells for default effort. For the two effort rows, 214 and 200 are their v3 counts on 300 (`results/review_b3_stats_v3.json` → `effort_direct_rates`), which equal their counts on the 282: only Haiku 4.5 direct ever gave the wording key on an order-moved claim (`answers_on_order_moved_claims`), and a recount from `runs/b3/m2_low` and `runs/b3/m3_medium` gives 214/282 and 200/282.

**AV3-7 · report page 18, Figure 7.4 bars and caption (supersedes P60)**
NEW (figure bars): Fable 5.2, direct 93.7% [90.3, 95.9]; Fable 5.2, chain-of-thought 93.3% [89.9, 95.6]; Fable 5.2, PAL 93.3% [89.9, 95.6]; Opus 5.5, PAL 92.0% [88.4, 94.6]; Sonnet 5.5, direct, default effort 91.7% [88.0, 94.3]; Sonnet 5.5, direct, low effort 71.3% [66.0, 76.2]; Sonnet 5.5, direct, medium effort 66.7% [61.2, 71.8]; Haiku 4.5, direct 8.0% [5.4, 11.6].
NEW (caption): Figure 7.4: Agreement within Rs 1 with the reference answers on the 300-claim test set, with Wilson 95% intervals (Table 7.1; earlier reference sets in Appendix Table A.4).
Note: `scripts/make_report_figures.py --keys v3` reads `results/b3_review_grid_v3.json` and `results/b3_rescore_v3.json`.

**AV3-8 · report page 18, Section 7.2, effort paragraph (supersedes the numbers of P61)**
OLD: At its default setting it answered 97.7% of claims correctly with direct answers. At low and medium effort it produced no thinking tokens and fell to 77.3% and 72.7% (keyword match: 78.3% and 73.3%).¹ Both falls are significant (adjusted p < 0.001; McNemar, Benjamini–Hochberg over the seven effort comparisons). Low and medium effort do not differ after correction (31 against 17 discordant claims, adjusted p = 0.11; keyword match 0.07). Opus 5.5 did not change with effort (95.7% to 97.3%, all adjusted p > 0.3).
NEW: At its default setting it answered 91.7% of claims correctly with direct answers. At low and medium effort it produced no thinking tokens and fell to 71.3% and 66.7%.¹ Both falls are significant (adjusted p < 0.001; McNemar, Benjamini–Hochberg over the seven effort comparisons). Low and medium effort do not differ after correction (31 against 17 discordant claims, adjusted p = 0.11). Opus 5.5 did not change with effort (89.7% to 91.3%, all adjusted p > 0.3).

**AV3-9 · report page 18, Table 7.1b paragraph and rows (supersedes the agreement numbers of P62)**
OLD: On the current reference answers, the four highest-scoring configurations (Fable 5.2 with direct answers, chain-of-thought and PAL, and Opus 5.5 with PAL) were 0.3 to 2.0 points below the engine. They cost Rs 1.28 to Rs 3.72 per claim and made one to three catastrophic errors each. PAL changed agreement by +62.0 points for Haiku 4.5 and +2.3 points for Opus 5.5. It lowered agreement for Fable 5.2 (−0.3), Sonnet 5.5 (−5.0), Sonnet 4.6 (−5.7) and Haiku 5.5 (−3.3), and it cost 1.5 to 6.1 times as much per claim as direct answers.
NEW: On the current reference answers, the four highest-scoring configurations (Fable 5.2 with direct answers, chain-of-thought and PAL, and Opus 5.5 with PAL) were 6.3 to 8.0 points below the engine, 18 claims of which come from the stage order their prompt gave. They cost Rs 1.28 to Rs 3.72 per claim and made 10 to 12 catastrophic errors each. PAL changed agreement by +56.0 points for Haiku 4.5 and +2.3 points for Opus 5.5. It lowered agreement for Fable 5.2 (−0.3), Sonnet 5.5 (−5.0), Sonnet 4.6 (−4.7) and Haiku 5.5 (−3.0), and it cost 1.5 to 6.1 times as much per claim as direct answers.
OLD (second paragraph): The engine agreed with the adjudicated answers within Rs 1 on 40 of 40 claims when waiting-period disease lists are matched by disease group, also when sub-limits are matched the same way. It agreed on 39 of 40 under the original keyword reading, where the authors read gallstones as falling under a "calculus" waiting period. When the gate screened LLM-drafted settlements (Section 7.5), it flagged 80 of 101 incorrect drafts and none of 99 correct ones.
NEW (second paragraph): The engine agreed with the adjudicated answers within Rs 1 on 37 of 40 claims. The three differences are claims where the authors, following the sheet, applied the sum-insured cap first; in that order the engine agreed on 40 of 40 with the medical match and 39 of 40 with the keyword match. When the gate screened LLM-drafted settlements (Section 7.5), it flagged 84 of 105 incorrect drafts and none of 95 correct ones.
NEW (table rows, agreement / gap / catastrophic / MAE on the current reference; cost and seconds unchanged): Engine 100.0 / 0.0 / 0 / 0; Fable 5.2, direct 93.7 / 6.3 / 10 / 2,195; Fable 5.2, chain-of-thought 93.3 / 6.7 / 11 / 2,249; Fable 5.2, PAL 93.3 / 6.7 / 11 / 2,594; Opus 5.5, PAL 92.0 / 8.0 / 12 / 3,578; Sonnet 5.5, direct 91.7 / 8.3 / 14 / 3,074; Haiku 5.5, structured JSON 69.3 / 30.7 / 50 / 13,504; Haiku 4.5, direct 8.0 / 92.0 / 194 / 62,104. The column headers drop "keyword / medical"; the earlier figures are in Appendix Table A.4.

**AV3-10 · report page 19, Section 7.4, structural-error paragraph (supersedes the numbers of P67's second paragraph)**
OLD: It flagged none of the 54 missed sub-limits, none of the 60 missed proportionate deductions and 8 of 56 payouts that applied the co-payment before the deductible. On these policies the median interval is 52% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims.
NEW: It flagged none of the 54 missed sub-limits, none of the 62 missed proportionate deductions, 8 of 56 payouts that applied the co-payment before the deductible and 2 of 18 that applied the sum-insured cap first. On these policies the median interval is 52% of the bill wide, and a −1% underpayment was flagged on 39 of 246 claims.
(P67's first paragraph and the "25 of 25 / 246 of 246 / 14 of 14" sentence: "14 of 14" → "10 of 10"; the third paragraph: "54 of 54 missed sub-limits and 60 of 60 missed proportionate deductions" → "54 of 54 missed sub-limits and 62 of 62 missed proportionate deductions", and "53 of 53 and 48 of 48 wrong drafts in Section 7.5" → "55 of 55 and 50 of 50 incorrect drafts in Section 7.5". The 704, 105/109/161/171 and 560/4,000 figures are unchanged.)

**AV3-11 · report page 19, Section 7.5, first paragraph (supersedes the numbers of P70)**
OLD: The drafts agreed with the reference on 47% and 52% of claims, which leaves 53 and 48 incorrect drafts on which to measure detection. The gate flagged 38 of 53 incorrect Haiku 4.5 drafts (71.7%, 95% interval [58.4, 82.0]) and 42 of 48 incorrect Gemini 2.5 Flash-Lite drafts (87.5% [75.3, 94.1]). It flagged none of the 99 correct drafts (0 of 47 and 0 of 52; upper bounds 7.6% and 6.9%). Replacing each flagged draft with the engine's answer raised agreement by 38 and 42 points.
NEW: The drafts agreed with the reference on 45% and 50% of claims, which leaves 55 and 50 incorrect drafts on which to measure detection. The gate flagged 40 of 55 incorrect Haiku 4.5 drafts (72.7%, 95% interval [59.8, 82.7]) and 44 of 50 incorrect Gemini 2.5 Flash-Lite drafts (88.0% [76.2, 94.4]). It flagged none of the 95 correct drafts (0 of 45 and 0 of 50; upper bounds 7.9% and 7.1%). Replacing each flagged draft with the engine's answer raised agreement by 40 and 44 points.

**AV3-12 · report page 19, Section 7.5, checker sentence and Table 7.2 (supersedes the numbers of P71 and P73)**
OLD: Chain-of-verification [28] flagged 26% to 37% of correct drafts. A Haiku 4.5 judge flagged none of the 100 Haiku 4.5 drafts and 1 of the 100 Gemini 2.5 Flash-Lite drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 27 points on Haiku 4.5 drafts and by 29 points on its own drafts.
NEW: Chain-of-verification [28] flagged 22% to 34% of correct drafts. A Haiku 4.5 judge flagged none of the 100 Haiku 4.5 drafts and 1 of the 100 Gemini 2.5 Flash-Lite drafts. A Gemini 2.5 Flash-Lite judge lowered accuracy by 26 points on Haiku 4.5 drafts and by 28 points on its own drafts.
Table 7.2 cells: take Missed / False alarm / Before / After per row from `results/b4_rescore_v3.json` → `arms.<arm>.v3` (gate Haiku drafts 27% / 0% / 45% / 85%; gate Gemini drafts 12% / 0% / 50% / 94%; the other rows as listed under "Numbers").

**AV3-13 · page 7, Abstract, third paragraph (supersedes the numbers of P01)**
OLD: the engine agreed within Rs 1 on all 40 when waiting-period disease lists are matched by disease group, and on 39 under the original keyword reading.
NEW: the engine agreed within Rs 1 on 37 of them; the three differences are claims where the authors followed the sheet's earlier rule order, which capped the claim at the sum insured first.
OLD: On settlements drafted by two language models, it flagged 80 of 101 incorrect drafts and none of 99 correct ones. Chain-of-verification flagged 81% to 87% of incorrect drafts but also 26% to 37% of correct ones, and a Haiku 4.5 judge flagged almost none.
NEW: On settlements drafted by two language models, it flagged 84 of 105 incorrect drafts and none of 95 correct ones. Chain-of-verification flagged 82% to 87% of incorrect drafts but also 22% to 34% of correct ones, and a Haiku 4.5 judge flagged almost none.
OLD: On 300 test claims the four highest-scoring configurations (Fable 5.2 with three prompting methods and Opus 5.5 with PAL) agreed with the engine's reference on 98.0% to 99.7% of claims, at Rs 1.28 to Rs 3.72 per claim, and paired tests did not separate them.
NEW: On 300 test claims the four highest-scoring configurations (Fable 5.2 with three prompting methods and Opus 5.5 with PAL) agreed with the engine's reference on 92.0% to 93.7% of claims (97.9% to 99.6% on the 282 claims where the stage order their prompt gave makes no difference), at Rs 1.28 to Rs 3.72 per claim, and paired tests did not separate them.

**AV3-14 · page 22, Section 11, results sentence (supersedes the numbers of P88)**
OLD: On synthetic claims the engine agreed with both authors' adjudicated manual calculations on 40 of 40 test claims (medical match) and computed each claim in under 1 ms without an API call.
NEW: On synthetic claims the engine agreed with both authors' adjudicated manual calculations on 37 of 40 test claims, the other three differing only by the stage order the authors' sheet stated, and computed each claim in under 1 ms without an API call.
OLD: It flagged 80 of 101 incorrect LLM-drafted payouts without a false flag.
NEW: It flagged 84 of 105 incorrect LLM-drafted payouts without a false flag.
OLD: The most accurate language-model configurations agreed with the engine's reference on 98.0% to 99.7% of claims, and paired tests did not separate them.
NEW: The most accurate language-model configurations agreed with the engine's reference on 92.0% to 93.7% of claims, and 97.9% to 99.6% where their prompt's stage order makes no difference, and paired tests did not separate them.

**AV3-15 · Appendix A, Table A.3 (supersedes the source of P94)**
NEW: the 21-row table from `results/gate_error_types_v3.json` (fixed v1 gate, wording order; T17 and T18 restated against the new order, T21 "sum-insured cap before deductible and co-payment (the earlier order)" added). Caption as P94, plus: "The reference is the current engine (wording order)."

**AV3-16 · Appendix A, new Table A.4: Table 7.1 on the earlier reference answers · insert after Table A.3**
NEW (table): `reports/review/RP_tables.md` "Proposed Table 7.1" (keyword match and medical match columns, both with the cap-first order), with the two effort rows of P59.
NEW (caption): Table A.4: Agreement within Rs 1 on the 300 test claims against the two earlier sets of reference answers, both with the sum-insured cap before the deductible and co-payment (the order the models' prompt gave): the specified-disease list matched as a literal word (v1, the submitted report) and by ICD-10 disease group (v2). Excluding the 11 claims flagged after the run (keyword match, n = 289), Fable 5.2 scores 100.0% [98.7, 100.0] with direct answers and with PAL and Opus 5.5 with PAL scores 99.0% [97.0, 99.7]. Paired tests: 43 (v1) and 45 (v2) of 50 pairs significant, 46 and 48 of 55; Opus 5.5 PAL pass^3 on hard claims 99% and 100%.

**AV3-17 · page 20, Table 7.3, bill-reading row (one number)**
OLD: Payable amount within Rs 1: Gemini 2.5 Flash-Lite 471, Haiku 5.5 462, OCR plus rules 204 as run; OCR plus rules 444 after three corrections written from these failures (post hoc)
NEW: Payable amount within Rs 1: Gemini 2.5 Flash-Lite 470, Haiku 5.5 462, OCR plus rules 204 as run; OCR plus rules 443 after three corrections written from these failures (post hoc)
[lead: 204 is the 16 Nov code figure (N-B7-2) and is not re-scored here; the claim-reader and wrongful-deduction rows (A4) are unchanged on v3.]

## New evidence

| Result | Path | Provenance | Cost |
|---|---|---|---|
| keys_v3 for B3 and B7; moved claims; RD comparison | `data/benchmarks/b3/keys_v3.json`, `data/benchmarks/b7/keys_v3.json`, `results/b3_rekey_order.json` | `scripts/b3_rekey_order.py`; locked set hashes checked (`results/b3_sets.json`, `results/b7_benchmark.json`); keys_v2 sha recorded; re-run on the merged code with identical key hashes | 0 |
| B3 analysis on v1..v3_both (+ answers on order-moved claims, 282-claim cells) | `results/b3_rescore_v3.json` | `scripts/rescore_b3_v3.py`; v1/v2 reproduce `results/b3_rescore_medical.json` (headline, pilot, every label); run digests stamped | 0 |
| B3 review grid on v1..v3_both, all four McNemar families | `results/b3_review_grid_v3.json`, `reports/review/AV3_tables.md` | same script; v1/v2 reproduce `results/b3_review_grid.json` (grid and every family) | 0 |
| Review families and effort on v3 | `results/review_b3_stats_v3.json` | `scripts/review_b3_stats.py --v3`; v1/v2 reproduce `results/review_b3_stats.json` | 0 |
| Cost and agreement table on v3 | `results/cost_latency_per_claim_v3.json` | `scripts/cost_latency_per_claim.py --v3`; v1/v2 arms equal the committed file | 0 |
| C3 on v3 | `results/b3_handcalc_v3.json` | `scripts/handcalc_v3.py` (import_handcalc's own readers); v1/v2 reproduce `results/b3_handcalc.json` | 0 |
| A4 text, both orders | `results/a4_claims_eval_text_wording.json`, `results/a4_claims_eval_text_cap_first.json` | `scripts/eval_a4_claims_order.py` (seed 20261112); `eval_a4_claims.py` still imports nothing from the engine | 0 |
| B7 on v1..v3_both | `results/b7_rescore_v3.json` | `scripts/rescore_b7_v3.py` (seed 20261127); `runs/b7/SHA256SUMS` checked; v1/v2 reproduce `results/b7_rescore_medical.json` per arm and mode | 0 |
| Gate, 300 test claims, wording order (v1 gate, v2 gate) | `results/gate_error_types_v3.json`, `results/gate_error_types_v2gate_v3.json` | `scripts/gate_error_types.py [--version 2]` (seed 20261128); `--order cap_first` reproduces `gate_error_types_v1icu.json` and `gate_error_types_v2.json` exactly, also after the ICU-head fix | 0 |
| Gate, October generator, controls, demo intervals, B4 drafts | `results/gate_interval_position_v3.json`, `results/gate_v2_comparison_v3.json` | `--order cap_first` reproduces `gate_interval_position_v1icu.json` and `gate_v2_comparison_v1icu.json` exactly (seed 11) | 0 |
| A2 personal estimate and A6 portfolio, both orders | `results/a2_personal_eval_v3.json`, `results/a2_personal_eval_cap_first.json`, `results/a6_portfolio_eval_v3.json`, `results/a6_portfolio_eval_cap_first.json` | `scripts/eval_reference_order.py`; cap_first reproduces the committed `a2_personal_eval.json` and `a6_portfolio_eval.json` summaries | 0 |
| Section 7.5 re-scored | `results/b4_rescore_v3.json` | `scripts/rescore_b4_v3.py` (seed 11; reads `runs/b4_scaled/results.json` via `BIMA_DATA_ROOT`); v1 reproduces the stored summaries of all 14 arms | 0 |

Each file carries `_provenance` (commit, argv, utc, input digests). The final re-run was on `lead/av3` after the
merge of `lead/integ`.

## Viva answers

**4. Where does the stage order come from, and does it break on super top-ups?** It is a modelling choice: none of
the 13 IRDAI documents we hold prescribes an order, so the engine follows the policy wordings that state one. All 30
readable "progressive order" clauses (Care and Niva Bupa) take the deductible, and 28 the co-payment, before the
claim is deducted from the sum insured (`results/review_rd.json`), and since 28 Nov the engine does this for every
policy: deductible, co-payment, then the sum-insured cap. The examiner's case (sum insured Rs 10 lakh, deductible
Rs 5 lakh, bill Rs 12 lakh) now pays Rs 7,00,000 on any policy; a super top-up's deductible is counted over the
policy year. The earlier cap-first order is kept to reproduce the earlier keys: it changes 18 of 300 test answers,
all upwards, and the results on both orders are reported (v3 in the text, v1 and v2 in Appendix Table A.4). The
change also exposed one gate defect (an ICU stay billed on the room head), now fixed and in the revert harness.

**Did v3 make the models worse?** No answer changed; the reference did. The prompts the models saw gave the
cap-first order, and on the 18 order-moved test claims 944 of 1,080 stored answers follow it. On the 282 other
claims every score is the same under both orders (Fable 5.2 direct 281/282), and the paired comparisons between
models are unchanged (48 of 55 significant). The v3 scores therefore measure agreement with the current rules, and
the 18-claim gap is a consequence of the prompt, which is why the paper reports both.

**Why does the manual check now say 37 of 40?** The kit the two authors worked from printed the cap-first order,
and both followed it on the three kit claims where the order matters (00345, 00817, 00847); their notes show the
cap applied first. In that order the engine agrees on 40 of 40 (`results/b3_handcalc_v3.json`).

## Terminology

| Old | New | Reason |
|---|---|---|
| the order a third-party administrator uses / a fixed order (stages 6 cap, 7 deductible, 8 co-payment) | the wording order: 6 deductible, 7 co-payment, 8 sum-insured cap | Owner decision 28 Nov; follows the wordings that state an order |
| current reference answers = medical match | current reference answers = medical match and wording order (v3) | keys_v3 |
| keyword match / medical match (Table 7.1 columns) | earlier reference sets, Appendix Table A.4 | v1/v2 move to the appendix |

## Records

**HEADLINE_NUMBERS**, Examiner review section (new rows; superseded rows kept and marked):

- `| N-AV3-1 | **keys_v3 (owner 28 Nov): wording order for every policy.** Keys higher on B3 test 18/300 (+Rs 3,900 to +Rs 1,00,000), dev 5/60, hard 20/100, B7 5/200; same claims and amounts as N-RD-3; v1/v2 reproduce keys_v2 exactly; merge of lead/integ moved no v3 key | 660 claims | — | current | results/b3_rekey_order.json | python scripts/b3_rekey_order.py |`
- `| N-AV3-2 | **B3 test on v3** (Table 7.1): Fable 5.2 direct 281/300 = 0.937 [0.903, 0.959], CoT 0.933, PAL 0.933 [0.899, 0.956]; Opus 5.5 PAL 0.920 [0.884, 0.946]; Sonnet 5.5 direct 0.917; Haiku 4.5 direct 0.080. On the 282 order-unmoved claims v3 = v2_wait for every arm (Fable 5.2 direct 281/282). 944 of 1,080 stored answers on order-moved claims give the cap-first key (prompt order), 6 the wording key | 300 | Wilson | current | results/b3_review_grid_v3.json; results/b3_rescore_v3.json | python scripts/rescore_b3_v3.py |`
- `| N-AV3-3 | **B3 McNemar + BH on v3**: 50-pair family 45 significant (v1 43, v2_wait 45); 55-pair 48; PAL v. direct 2; Fable 5.2 method pairs 0; Fable 5.2 v. Opus 5.5 PAL p_BH 0.135, CoT 0.079, direct 0.00064 (all = v2_wait) | 300 | — | current | results/b3_review_grid_v3.json | as N-AV3-2 |`
- `| N-AV3-4 | **B3 on v3, other cells**: pass^3 Opus 5.5 PAL hard 86/100 [0.779, 0.915] (v2_wait 100); stress highest 79/100 (Sonnet 5.5 direct, CoT; v2_wait 99); excl. 36 ambulance claims Fable 5.2 and Opus 5.5 PAL 246/264 = 0.932; effort Sonnet 5.5 default/low/medium 0.917/0.713/0.667, low v. medium p_BH 0.106 | as stated | Wilson | current | results/b3_rescore_v3.json; results/review_b3_stats_v3.json | python scripts/review_b3_stats.py --v3 |`
- `| N-AV3-5 | **Cost table on v3**: gap to engine Fable 5.2 direct 6.3 pts, CoT/PAL 6.7, Opus 5.5 PAL 8.0; catastrophic 10/11/11/12; PAL − direct Haiku 4.5 +56.0, Opus 5.5 +2.3, Sonnet 4.6 −4.7, Haiku 5.5 −3.0 | 300 | — | current | results/cost_latency_per_claim_v3.json | python scripts/cost_latency_per_claim.py --v3 |`
- `| N-C3-1f | **C3 on v3**: engine v. adjudicated 37/40 [0.801, 0.974] (v3, v3_both); differences 00345, 00817, 00847, where both authors followed the kit's cap-first order; 40/40 in that order (N-C3-1e) | 40 | Wilson | current | results/b3_handcalc_v3.json | python scripts/handcalc_v3.py |`
- `| E5c | **A4 on v3** (reference calculator in the wording order, own code): every E5b count unchanged (140/140; 115/116, 115/115, 0/434; owed 122/122; F1 0.996); the order moves the truth on 5 test and 3 dev claims; cap-first today 139/140 (C145, typed top-up since RD) | 140 | as E5b | current | results/a4_claims_eval_text_wording.json | python scripts/eval_a4_claims_order.py --order wording |`
- `| E6b | **A2 personal estimate and A6 portfolio on v3** (each reference calculator in the wording order, own code): A2 users 30/30, rooms 90/90; A6 households 100/100, basket claims 411/411 (all unchanged); cap-first reproduces E6 and the A6 file | 30 users; 100 households | as E6 | current | results/a2_personal_eval_v3.json; results/a6_portfolio_eval_v3.json | python scripts/eval_reference_order.py eval_a2_personal --order wording |`
- `| G9c | Gate v1 (P2, P2b and ICU-head fixes) on the 300 B3 test claims, wording order: false alarms 0/300 [0, 1.26%]; −1% flagged 39/246; median width 52.1% of bill; 13/246 pinned | 300 | Wilson | current | results/gate_error_types_v3.json | python scripts/gate_error_types.py --out results/gate_error_types_v3.json |`
- `| G10c | Structural errors, wording order: T07 0/62, T09 0/54, T10 66/118, T12 90/132, T14 10/10, T16 8/56, T17 (cap before co-pay) 2/12, T18 0/29, new T21 (cap first, the old order) 2/18; full table results/gate_error_types_v3.json; gate v2 catches all 21 (T21 18/18) | per type | Wilson | current | results/gate_error_types_v3.json, results/gate_error_types_v2gate_v3.json | as G9c |`
- `| G14 | Gate on the October generator, wording order: G1, G2, G3, G4, G12, G13 unchanged (704/704; 105/109/161/171; 0/560, 0/4,000, 0/7,220); demo icu_high_value payout Rs 4,81,663.66 (was 4,27,500), interval [4,81,663.14, 5,00,000.50] | as stated | — | current | results/gate_interval_position_v3.json, results/gate_v2_comparison_v3.json | python scripts/gate_interval_position.py --out results/gate_interval_position_v3.json |`
- `| B4-1c | **Section 7.5 on v3** (2 of 100 claims move, both drafted cap first): gate flags 40/55 Haiku 4.5 [0.598, 0.827], 44/50 Gemini 2.5 Flash-Lite [0.762, 0.944]; false flags 0/45, 0/50; drafts correct 45%, 50%; CoVe false alarms 22.2%, 34.0%; Gemini judge −26, −28 points | 100 + 100 | Wilson | current | results/b4_rescore_v3.json | python scripts/rescore_b4_v3.py |`
- `| N-B7-9 | **B7 on v3** (letters v2 not re-priced): payable exact vision Flash-Lite 470/600 (was 471), OCR + rules 443 (444), others unchanged; wrongful F1 −0.02 to −0.03 per arm, because 4 letters priced cap first no longer match the reference (196/200 consistent) | 600 images | bootstrap | current, F1 pending re-priced letters | results/b7_rescore_v3.json | python scripts/rescore_b7_v3.py |`
- `| N-AV3-6 | Gate defect found by the wording order: an ICU stay billed on the room head got no room excess; gate v1 flagged the engine on demo icu_high_value. Fixed f269880; no committed gate file changes in the cap-first order; silent-bug entry 31 caught | 1 | — | current | tests/test_gate_icu_on_room_head.py | python scripts/verify_silent_bugs.py |`
- Mark superseded for the paper's main numbers (kept, with "→ appendix Table A.4; v3 is N-AV3-*"): N-B3-14 to N-B3-21, N-RA-1 to N-RA-4, the cost-and-benefit table above the review rows (its v2_wait columns), N-C3-1e (main text), E5b (main text → E5c, same counts), G9b, G10b (→ G9c, G10c), B4-1/B4-2 for Section 7.5 (→ B4-1c), N-RD-1 ("untyped Rs 5,00,000" → default Rs 7,00,000), N-RD-3 (sensitivity → adopted as N-AV3-1). Superseded table line: `| N-RD-3, N-B3-14..21, G9b, G10b, B4-1/2, N-C3-1e (main numbers on cap-first keys) | N-AV3-1..6, G9c, G10c, G14, B4-1c, N-C3-1f, E5c, N-B7-9 | owner 28 Nov §5.1: wording order for every policy; v1/v2 in the appendix |`.

**PAPER_FACTS** (each citing the file named): 18/300, 5/60, 20/100, 5/200 order-moved keys (`results/b3_rekey_order.json`);
Fable 5.2 93.7% [90.3, 95.9] / 93.3% / 93.3%, Opus 5.5 PAL 92.0% [88.4, 94.6], 282-claim figures 99.6% / 99.3% /
99.3% / 97.9%, 944 of 1,080, 48 of 55, p 0.13 / 0.08 / < 0.001, pass^3 86% [77.9, 91.5], stress 79%
(`results/b3_review_grid_v3.json`, `results/b3_rescore_v3.json`); Sonnet 5.5 91.7 / 71.3 / 66.7%
(`results/review_b3_stats_v3.json`); 37 of 40 [80.1, 97.4] (`results/b3_handcalc_v3.json`); 84 of 105, 0 of 95,
72.7% [59.8, 82.7], 88.0% [76.2, 94.4], CoVe 22% to 34%, judge −26 / −28 (`results/b4_rescore_v3.json`); T21 2/18,
T07 0/62, T14 10/10 (`results/gate_error_types_v3.json`); examiner's case Rs 7,00,000; icu_high_value
Rs 4,81,663.66.

**LIMITATIONS** (Track A, claims engine; replaces RD's first line): "The stage order follows the wordings that
state one (deductible, co-payment, then the sum-insured cap) for every policy since 28 Nov 2026 (owner); the
cap-first order of the earlier keys is kept as `stage_order("cap_first")`. No IRDAI document prescribes an order.
The B3 language-model runs and the C3 kit were given the cap-first order, so on the 18 order-moved test claims v3
scores them wrong for following their instructions (Section 7.2 reports the 282 other claims too). B7 letters v2
were priced cap first and are not re-priced (4 letters inconsistent with v3)."

**PROGRESS**: "28 Nov (AV3): wording order is the engine's default for every policy (owner §5.1); keys_v3 for B3
and B7 (18/5/20/5 moved, = RD's sensitivity); every stored run re-scored on v3 at USD 0 (B3, review grid, B7, C3,
A4, gate, Section 7.5, cost); gate ICU-head defect found and fixed (bug 31). reports/review/OWNER_AV3.md."

**TASKS**: "Owner: confirm v3 as the main key set for Section 7.2 given the prompts' cap-first order (Blocked 1)."
"Re-price B7 letters v2 in the wording order (4 letters), then re-score B7 F1." "Optional: re-run a B3 arm with
`system_for()` (wording-order prompt) when API credit returns."

**REPORT_FOR_REVIEW**: the response-log rows above, under D1.

## Blocked

1. **Owner (2 minutes): v3 as the main key set in Section 7.2?** The decision is followed in the edits above, with
   the prompt caveat and the 282-claim figures. If the owner prefers, Section 7.2 can keep v2_wait as its main
   figures (the models were instructed in the cap-first order) and use v3 everywhere else; the edits for that are
   P57, P59, P60, P61, P62 as they stand, plus AV3-1, -2, -3, -5, -10 to -15.
2. **API credit (none now): a B3 arm with the wording-order prompt.** `system_for()` sends `SYSTEM_WORDING_ORDER`
   by default; the frozen B3 runners (`scripts/run_b3.py`, `scripts/run_b3_review.py`) still send `SYSTEM` and must
   not be changed for the frozen sets. A small re-run (e.g. Fable 5.2 direct on the 18 moved claims) would show
   whether the models follow the new order. Not run (no credit).
3. **B7 letters v2 re-priced in the wording order** (4 letters: 00124, 00151, 00158, 00170): until then B7's v3
   wrongful-deduction F1 is understated; the payable-exact counts are fine. About 30 minutes of agent time
   (`scripts/reprice_b7_letters.py` with the order set).
4. **Unrelated test failure seen in passing:** `tests/test_a1_v3_gold_doubts.py::test_a_guarded_build_has_no_doubtful_item_and_v3_is_unchanged`
   fails on the hash of the A1 v3 explainer set (it reads the parsed specs, which areg re-parsed; no engine call).
   Not touched.
