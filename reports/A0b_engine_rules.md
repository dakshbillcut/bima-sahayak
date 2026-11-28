# A0b: engine and regulatory items of the lead prompt (L8(b) to (e), L9, mixed ICU stays)

Lead/engine branch, 27-28 November 2026. **Every bill, letter and person here is synthetic.**
The regulatory reading behind each item is in `docs/REGULATORY_FINDINGS.md`.

| Item | Outcome |
|---|---|
| A2 and A4 re-runs after Excl02 | Done; headline accuracy unchanged, case mix moved (below) |
| L8(b) ambulance | Done: engine, gate, metamorphic relations, A4 audit |
| L8(d) non-payable citation | Done: the 2024 text carries no list, so the 2020 citation stays, marked superseded |
| L8(e) Annexure 30 in force | Done: no document held supersedes it; recorded in `claims/writer.py` and `api/preauth.py` |
| L8(c) insurers' claim forms | Done: 3 insurers, field-by-field table |
| L9 exempt heads | Not settled: the 2020 guideline (194/07/2020, supplied 27 Nov) has no rule on proportionate deduction, nor does the Health MC 2024; the Standardization MC 2020 spares only medicines and the June 2020 norm spared diagnostics; default unchanged, range kept (`docs/REGULATORY_FINDINGS.md` §5). *28 Nov (AREG):* the June 2020 circular is now held; its clause 4 is quoted with page in the engine warning, and the parser reads the spared heads from 20 wordings that carry the 2020 definition (§7 below) |
| Mixed ward + ICU | No primary-source rule found; limitation kept, behaviour unchanged. *28 Nov (AREG):* clause 7 of the June 2020 circular (no proportionate deduction for ICU charges) is applied where the wording carries it; otherwise warned (§7) |

## 1. Re-runs on main after the Excl02 switch (1bce868)

Commands: `python scripts/eval_a2_personal.py`, `python scripts/eval_a4_claims.py` (text reading;
the 60 image readings were not re-run, because the A4 reader is changing on another branch).

**What moved, and why.** The evals draw policies from the live library with a seeded
`random.choice`. Silent-bug fix a91c075 took 3 travel wordings out of the library (133 → 130), all
from the "no room rule" stratum. A shorter list changes the drawn index, and `random.choice`'s
rejection sampling then used a different number of random bits for C022 to C037, which also
redrew those cases' paid amount, deductible and co-pay. So the re-run measures a partly different
set of cases. Each moved row is one of two kinds (checked by replaying the draws against the
7847a63 library, and by the engine trail):

* **A4 (200 cases, `results/a4_claims_eval_text_postexcl02.json`): 63 rows moved.** 56 drew
  another policy or other personal values (dev C007, C010, C016, C019, C022 to C037, C043, C046,
  C055; test C070, C073, C076, C079, C085, C088, C091, C094, C097, C100, C106, C109, C115, C118,
  C121, C127, C130, C133, C136, C139, C142, C145, C148, C151, C154, C166, C172, C178, C184, C187,
  C193, C196, C199). 7 kept their policy and are now repudiated by the truth and the product
  alike as a specified-disease wait (Excl02): dev C039, C045; test C084, C096, C125, C128, C177.
  In every moved row the product and the independent calculator still agree.
* **A2 (30 users, `results/a2_personal_eval_postexcl02.json`): 9 users moved.** U01, U04, U07,
  U10, U22, U25 drew other policies (U10's new one repudiates as pre-existing; U22's no longer
  has a PED wait). U11 (cataract) and U19 (cholecystectomy) are now repudiated under Excl02;
  U18 was already repudiated (initial wait) and gains an Excl02 ground. Still 30 / 30 exact.

| Measure | 11/15 Nov | After Excl02 | After this branch's engine changes |
|---|---|---|---|
| A4 test: policy should pay, exact | 140 / 140 | 140 / 140 [0.973, 1.00] | 140 / 140 |
| A4 test: wrongful deductions found | 122 / 123 | 116 / 117 = 0.992 [0.953, 0.999] | same |
| A4 test: flagged that were wrongful | 122 / 122 | 116 / 116 [0.968, 1.00] | same |
| A4 test: correct cuts called unsupported | 0 / 451 | 0 / 436 [0, 0.009] | same |
| A4 test: unverifiable called unclear | 36 / 36 | 35 / 35 | same |
| A4 test: amount owed exact | 128 / 128 | 123 / 123 | same |
| A4 test: claims the truth repudiates | 12 | 17 | same |
| A2: users exact | 30 / 30 | 30 / 30 [0.887, 1.00] | 30 / 30 |
| A2: repudiated room options | 6 | 15 | 15 |

**After the engine changes, nothing moved** (`results/a2_personal_eval.json`,
`results/a4_claims_eval_text_engine.json`): neither eval's bills carry an ambulance line, and the
citation text is not part of their rows.

## 2. L8(b): road ambulance

`bima.engine.ambulance`. An ambulance-head line not already non-payable is List I item 67
(Standardization MC 2020, Section 1, Annexure I, p. 28). With no ambulance benefit in the spec,
the whole line is deducted (step `ambulance_list_i`, citing the list item). With a stated
`ambulance_benefit`, the part above the cap is deducted (step `ambulance_benefit_cap`, citing the
policy's own clause and page); several lines share one cap. The allowed part goes on through every
later step; the proportionate deduction scales only the allowed part. Caps per policy year and
caps with no stated basis raise a warning; an unresolvable cap pays in full with an upper-bound
warning. Step 2 of the engine's order now includes it.

* **Gate** (`eval/gate.py`): the cut is fixed by the contract, so it is in both D_lo and D_hi;
  the per-head cap and the non-zero floor use the allowed amount.
* **Metamorphic** (`eval/metamorphic.py`): MR6 scales an absolute ambulance cap with the other
  rupee limits; MR13 and MR5 lift it with the other per-claim caps.
* **A4 audit** (`claims/audit.py`): ambulance steps count as non-payable in the comparison, sit on
  the ambulance line in the line table, and an insurer's ambulance cut is "consistent" up to the
  engine's cut and "not supported" above it.
* **Tests:** `tests/test_engine_ambulance.py` (43: 13 hand-worked known answers, gate, monotone
  in the cap, bounded response, all 13 relations on 24 ambulance bills) and
  `tests/test_claim_audit_ambulance.py` (4, hand-worked).
* `bima.reference.non_payable` keeps 67 List I items (the circular has 68): the synthetic
  generator samples that table, so adding item 67 would change every generated bill.

**What this moves elsewhere (frozen answer keys, not edited):** `python scripts/engine_rule_impact.py`
→ `results/engine_rule_impact.json`. Recomputed with today's engine, B3 dev 8 / 60, B3 test
36 / 300, B3 hard 12 / 100 and B7 27 / 200 answers would differ from the stored keys, every one
through an ambulance step (the B3 generator adds "Ambulance charges" to about 20% of bills under
a synthetic policy that states no ambulance benefit). At the commit before the rule, 0 of 660
differ. 4 of the 40 C3 hand-calculation cases are among them (B3-20261111-00093, -00199, -00214,
-00626). **Owner decision (27 Nov 2026): flag, don't re-key.** The cases are listed under
`ambulance_rule_ambiguous` in that file, and every B3 and B7 headline score is now given with and
without them (`reports/B3_results.md`, `reports/B7_readers.md`, HEADLINE N-B3-1 to 9 and N-B7-2).
The B7 re-score (`scripts/rescore_b7_excluding.py`) reproduces the published all-200 table exactly.

## 3. L8(d): the non-payable citation

The 2024 Master Circular on Health Insurance Business carries no non-payable list and lists the
2020 Standardization MC as superseded (Annexure-6, item 1). The trail now cites
`IRDAI/HLT/REG/CIR/193/07/2020 Annexure I (2020; superseded 2024, no list in the 2024 circular)`,
with page and status in `bima.engine.claims.NON_PAYABLE_SOURCE`. Two tests pinned the old string
and were changed in their own commit (955541f). Fixtures re-recorded where only this text changed;
`claim_appeal.json` also carries it but was not re-recorded here (this worktree lacks the award DB,
so it drifts for unrelated reasons).

## 4. L8(e) and L8(c): the claim form

Annexure 30 of the TPA MC 2020 is still required by that circular's clause 4 (p. 4) and no
document held supersedes it (`docs/REGULATORY_FINDINGS.md` §3). The 2019 pre-auth circular cited
by `api/preauth.py` is superseded by TPA MC clause 5.3 and lives on in Annexure 30. Three insurers'
own forms (National Insurance, Bajaj General, Aditya Birla Health) were fetched politely (6
requests, no blocks, `data/manifests/claim_forms_log.csv`) and compared field by field (§4): all
keep Annexure 30's sections A to H and add fields; National drops Sl./certificate no. and age and
reshapes section E; Aditya Birla's text has no pre/post-hospitalisation period fields.

## 5. L9 and mixed stays

Not settled; see `docs/REGULATORY_FINDINGS.md` §5 and §6.

The 2020 guideline (IRDAI/HLT/REG/CIR/194/07/2020, 22 July 2020, 123 pp., SHA-256
`0f6d30de...cb0ee20`, in `data/manual/irdai/regulations/`) contains no rule on which heads a
proportionate deduction may touch: the word "proportionate" does not occur in it (PyMuPDF text of
every page, re-checked 28 Nov). Its only room or ICU cost-sharing text is the CIS template,
Schedule 2, item 6 "LossSharing" (p. 44): "Expenses exceeding the following Sub-limits" / "Room /
ICU charges beyond ----------". "Room rent" is only item 39 of the standard-definitions checklist
(Annexure 7, FORM IRDAI-HLT-CLC, part VIII B (i), p. 107).

The engine default stays pharmacy,
consumables, implants, ambulance; the A4 audit keeps stating the rupees the default puts on
investigations. A mixed ward-ICU stay is still priced on one rate and one limit.

## 6. Checks

Full suite, ruff and `scripts/verify_silent_bugs.py`: see the branch's final report. The gate
soundness sweep (`scripts/gate_soundness_sweep.py`) is unchanged: 0 false alarms in 560 and in
4,000 (its generator bills no ambulance).

## 7. The June 2020 norms, now held (review AREG, 28 Nov 2026)

Branch `lead/areg`. The circular IRDAI/HLT/REG/CIR/151/06/2020 ("Norms on Proportionate
Deductions", 11 June 2020, 2 pages, SHA-256 `8b786b22...e938ec`) was supplied by the owner on
28 Nov. Its clauses 3 to 9, verbatim with pages, are in `docs/REGULATORY_FINDINGS.md` §5a; each
quote is checked against the PDF's text layer by `tests/test_proportionate_norms_151.py` (skipped
where the gitignored PDF is absent) and `scripts/review_areg_evidence.py`.

| Clause | Text (abridged; full in §5a) | Engine before | Engine now |
|---|---|---|---|
| 4 (p. 1) | pharmacy and consumables, implants and medical devices, diagnostics may not be "associate medical expenses" | default spared heads pharmacy, consumables, implants, ambulance; warning without a source | default unchanged; warning quotes clause 4 with page, gives the payable with diagnostics spared as well, and states clause 8 and the superseded listing; the parser reads the spared heads of a wording's own 2020 definition (20 of 130 documents, 18 of the 110) |
| 6 (p. 1) | no proportionate deduction where the hospital does not follow differential billing | input `hospital_differential_billing` (RD); quote from a policy wording | same input; the warning quotes IRDAI's clause 6 with page, then the wordings |
| 7 (p. 1) | no proportionate deduction for "ICU charges" | ICU line never scaled; an ICU stay above its cap scales the associated heads | unchanged when the record is silent, with a warning quoting clause 7 and the payable without it; field `proportionate_deduction_on_icu_stay` (False where the wording carries clause 7: 5 of 130 documents, 4 of the 110) switches it off in the engine and gate v2 |
| 8 (p. 2) | products filed from 1 Oct 2020; renewals from 1 Apr 2021 | — | stated in every warning that quotes clauses 4, 6 or 7 |

**What moved.** No B3 or B7 key: the engine reproduces every stored key in v1, v2_wait and v2_both
(B3 dev 60 / 60, test 300 / 300, hard 100 / 100, B7 200 / 200; `results/review_areg.json`). Every
benchmark spec states its spared heads, so the clause 4 warning never fires on them. If clause 7
were the default, B3 test 16 / 300, dev 6 / 60, hard 8 / 100 and B7 12 / 200 keys would rise
(test: Rs 4,175 to Rs 1,00,009); this is a sensitivity, not applied. The re-parse of the 130
wordings (commit 8c82b1c) moves: 85 of 26,000 standard-basket payouts (2 specs, Oriental ART and
Star Net Plus; `results/spec_change_areg_28nov.json`); A3 market flags on the 110 from 16 to 18
policies (24 to 26 flags; the "proportionate deduction on every head" term now flags ReAssure 2.0
and Star Accident Care, because 7 of the market's policies now state spared heads;
`results/a3_market_flags_110.json`); V1 fill rate of exempt heads on all 130 from 0.8% to 15.4%
(`results/v1_step1_parse.json`); and the A4 "My claim" worked example (Star Net Plus) from
Rs 1,38,400 to Rs 1,40,000 payable (investigation now spared under the wording's own definition).
