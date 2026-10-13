# 03 — Closing the gate's blind spot

Phase 3. No API spend. 24 September 2026.
Code: `src/bima/eval/gate.py`, `src/bima/eval/metamorphic.py`.
Runner: `scripts/run_gate_study.py`. Results: `results/gate_study.json`.
Tests: `tests/test_gate.py` (18), `tests/test_metamorphic.py` (11).

**The blind spot is closed. Under-payment detection goes from 0 of 704 to 704
of 704 — 0% to 100% — with zero false alarms, and over-payment detection is
unchanged or slightly better at every magnitude.** The claim that no cheap
lower bound exists was wrong, and is withdrawn.

---

## 1. What was wrong

Every condition in the old gate was an upper bound: payable ≤ bill, ≤ bill less
non-payables, ≤ balance sum insured, ≤ the post-deductible and post-co-pay
balance. A settlement that was too *low* satisfies all of them.

Measured on 176 payable synthetic claims:

| Perturbation | Old gate |
|---|---|
| −100% | **0 / 176** |
| −50% | **0 / 176** |
| −10% | **0 / 176** |
| −1% | **0 / 176** |
| +1% | 100 / 176 (57%) |
| +10% | 104 / 176 (59%) |
| +50% | 161 / 176 (91%) |
| +100% | 171 / 176 (97%) |

Under-payment is the claimant-adverse direction, so the gate was blind in
precisely the direction that costs someone money — and it was the direction the
project's own worst engine bug ran in (`Limit.resolve` returning zero for an
unknown sum insured, over-deducting on 87% of real specs).

---

## 2. The rebuilt gate

### 2.1 An interval on the total deduction

`D_lo` sums the deductions that **must** occur; `D_hi` sums every deduction
that **could** occur, each at its maximum. Both walk the engine's order of
operations. Then

```
B − D_hi  ≤  P  ≤  B − D_lo
```

and the left-hand side is the missing lower bound. Both ends are sums over
charge heads, so this costs no model calls and no settlement computation.

`D_hi` uses the policy's own terms where it states them rather than always
assuming the worst: if the wording says proportionate deduction applies and
names its exempt heads, those are contract terms, not assumptions. On this
corpus that alone narrowed the widest interval from 0.428 of the bill to 0.411.

### 2.2 Line-item reconciliation

The generator is required to emit `(head, billed, allowed, deduction, reason)`
per charge head, and the gate enforces:

- `allowed_h + deduction_h == billed_h` for every head
- `0 ≤ allowed_h ≤ min(billed_h, cap_h)`
- `sum(billed_h) == B`
- `P == sum(allowed_h)`
- `allowed_h == 0` for every mandatory non-payable head

The last two are the valuable ones. A model can state a believable bottom line
alongside working that does not produce it, and without comparing them nothing
notices. This is the highest-value single check in the file and it needs no
knowledge of the right answer.

### 2.3 A non-zero floor

If the claim is not repudiated and a covered head has a non-zero billed amount
that no sub-limit zeroes, `P > 0`. This catches the exact failure mode of the
`Limit.resolve` bug — a live claim settling at nothing.

### 2.4 Tolerances local to the quantity

Every comparison is against `max(0.02, |bound| × 1e-6)`, never one epsilon
against the gross bill. A ₹50 break on a ₹3,000 head is caught on a ₹500,000
claim; a single global epsilon would absorb it. Pinned by
`test_tolerance_is_local_to_the_quantity_not_to_the_bill`.

The interval also carries an explicit **half-rupee quantisation allowance**,
because the engine rounds to paise at each of eight steps and exact Decimal
arithmetic does not. Without it the proven interval is very slightly too narrow
— caught by a test at 10 paise below `p_lo` on one claim of eighty, on a seed
the study had not used. A reported bound should be true, so the allowance is in
the interval rather than hidden in a downstream tolerance.

---

## 3. Results

### 3.1 Catch rate, both directions

200 claims, 176 with a non-zero payable, seed 11.

| Perturbation | Old gate | **New gate** |
|---|---|---|
| −100% | 0 / 176 — 0% | **176 / 176 — 100%** |
| −50% | 0 / 176 — 0% | **176 / 176 — 100%** |
| −10% | 0 / 176 — 0% | **176 / 176 — 100%** |
| −1% | 0 / 176 — 0% | **176 / 176 — 100%** |
| +1% | 100 / 176 — 57% | 105 / 176 — 60% |
| +10% | 104 / 176 — 59% | 109 / 176 — 62% |
| +50% | 161 / 176 — 91% | 161 / 176 — 91% |
| +100% | 171 / 176 — 97% | 171 / 176 — 97% |

**Under-payment caught: 0/704 → 704/704.**

**False alarms on the engine's own answer: 0, for both gates**, over 200
claims here and **560 claims across seven independent seeds** in the test
suite. The gate is acted on — a flag replaces the answer with the engine's — so
a false alarm would overwrite a correct answer with a fallback, and soundness
matters more than recall.

### 3.2 Why detection is asymmetric

The new gate is **tight from below and loose from above**. That is not an
oversight, it follows from where the truth sits inside the interval.

`D_hi` assumes proportionate deduction applies with the policy's stated exempt
list — which is exactly what the engine does — so `D_hi` is close to the actual
deduction and `p_lo` is close to the truth. Any under-payment therefore crosses
`p_lo` immediately. `p_hi` sits further away, because `D_lo` omits the
proportionate deduction entirely (it is not *mandatory* in the gate's sense),
so a modest over-payment can still land inside the interval.

### 3.3 Interval width — which claims the gate cannot constrain

| | Width as a share of the bill |
|---|---|
| Median | **0.0000** |
| Mean | 0.0716 |
| Max | 0.4281 |
| Worst decile, mean | 0.3100 |
| **Pinned to within paise** | **105 / 176 — 60%** |

On 60% of claims the gate determines the payable exactly: `D_lo == D_hi`, so
any deviation in either direction is caught. That is why +1% detection is 60%
and not higher — the remaining 40% are claims where the room breaches its cap
and the proportionate deduction is genuinely uncertain from the policy alone.

Reporting this width is the point: a gate that proves `0 ≤ P ≤ B` has proved
nothing, and without the width that would look identical to a gate that proves
`P = 337,892.90`.

---

## 4. Metamorphic suite

Nine relations, run offline against the engine over 200 claims.

| ID | Relation | Checked | Passed | Skipped |
|---|---|---|---|---|
| MR7 | shuffling line items, and calling twice, changes nothing | 200 | **200** | 0 |
| MR6 | scaling every rupee by k scales the payable by exactly k | 200 | **200** | 0 |
| MR12 | a dominating policy never pays less | 200 | **200** | 0 |
| MR8 | one day either side of the waiting period: 0, then > 0 | 41 | **41** | 159 |
| MR1 | raising a payable head by d moves the payable by 0…d | 200 | **200** | 0 |
| MR2 | more sum insured never pays less, and saturates | 200 | **200** | 0 |
| MR3 | removing a mandatory non-payable line changes nothing | 200 | **200** | 0 |
| MR10 | co-pay c → c′ scales the payable by (1−c′)/(1−c) | 176 | **176** | 24 |
| MR11 | charging the room at the cap never pays less | 81 | **81** | 119 |

**No engine bugs found.** The engine satisfies all nine.

### 4.1 Two relations were mis-stated, and the engine taught me how

This is the substantive finding of the section. The first run showed MR8 at 73%
and MR2 at 93%. Both were my relations being wrong, not the engine.

**MR2 — "for SI ≥ bill, payable is constant in SI" is false when a cap is a
percent of SI.** The room cap here is 1% of sum insured per day, so raising the
sum insured raises the room *entitlement* as well as the overall ceiling, and
the payable legitimately keeps climbing after the bill is covered. Traced on one
claim: at 1× the bill the entitlement was ₹3,414/day against ₹18,000 charged;
the payable only stopped moving at **20× the bill**, when the entitlement
finally overtook the charged rate at ₹68,275/day.

The corrected relation tests saturation between two points that are both past
every SI-derived cap. The lesson generalises: **the sum insured does double duty
in Indian health policies**, as a ceiling and as the base for room and
sub-limit caps, and any reasoning that treats it only as a ceiling is wrong.

**MR8 — the binding waiting period is not always the initial one.** Stepping one
day past the 30-day initial period left claims still repudiated, because they
were pre-existing-condition claims sitting behind a **36-month PED period**. The
corrected relation finds the boundary from the engine's own admissibility check
and skips cases repudiated for some other reason — which is why it now checks
41 of 200 rather than all 200.

Both corrections are in the relation, not in a tolerance. Loosening a tolerance
to make a relation pass would have destroyed the only thing it is for.

### 4.2 The relations provably catch real defects

A suite that passes on a correct engine proves nothing by itself. Each relation
is therefore also run against a **deliberately mutated** engine, and must fail:

| Mutation | Caught by |
|---|---|
| a hard-coded "waive deductions under ₹200,000" threshold | **MR6** |
| a total that depends on the first line item | **MR7** |
| a sign error on the sum-insured cap | **MR12** |
| a payable that over-reacts to a larger bill | **MR1** |
| a non-payable line leaking 10% into the total | **MR3** |
| a co-pay applied to the wrong base | **MR10** |

Every one of these passes the gate's bound checks and the line-item
reconciliation. They are invisible to an oracle-free bound test and visible to
a metamorphic one, which is the case for having both.

---

## 5. Regression protection

The one-sided gate is now **bug 13** in `scripts/verify_silent_bugs.py`. The
harness removes the lower-bound check, confirms
`test_under_payment_is_caught_at_every_magnitude` fails, and restores the file.

**13 verified, 0 not.** Suite green before and after.

Test counts added this phase: 18 gate tests, 11 metamorphic tests.

---

## 6. What changed in the paper's claims

**Withdrawn:**

1. "No cheap lower bound exists." It does — an interval on the total deduction
   — and it catches 100% of under-payment at every magnitude tested.
2. "The gate's false-alarm rate is zero by construction, and that is the trade
   for being blind below." The zero false-alarm rate survives; the blindness
   does not, so it is no longer a trade.

**New, with figures:**

1. Under-payment detection 0% → 100% at −1%, −10%, −50% and −100%.
2. The gate pins the payable exactly on 60% of claims; the median proven
   interval width is 0.0000 of the bill and the worst decile 0.31.
3. Detection is asymmetric — tight below, loose above — and the reason is that
   `D_hi` tracks the engine's actual proportionate deduction while `D_lo`
   omits it.
4. The engine satisfies all nine metamorphic relations over 200 claims, and the
   relations are shown to catch six classes of defect that bound checks miss.

**Corrected, and worth stating as a domain finding rather than a bug:** the sum
insured does double duty as a ceiling and as the base for percent-of-SI caps,
so "raise the sum insured above the bill and nothing else changes" is false for
Indian health policies.

---

## 7. Still open

**The line-item reconciliation is built and tested but not yet exercised on
model output.** It requires generators to emit per-head working, which is a new
prompting method. That is Phase 5 work: the B4 rung set gains a
`llm_lineitem` generator whose output the reconciliation checks. Until then the
reconciliation's real-world catch rate is unmeasured, and this report claims
only that it is correct on constructed decompositions.

**MR8 skips 80% of claims** because most synthetic claims are pre-existing and
repudiated on the PED period regardless of where the admission date sits. A
corpus with more non-PED claims would exercise it harder.

**Every figure here is on synthetic claims.** The gate's soundness argument is
about the engine's order of operations and holds for any claim the engine can
adjudicate, but the *detection rates* are a property of this claim
distribution.
