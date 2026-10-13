| `scenarios.json` | the four preset cases |

The IRDAI Annexure I non-payable list lives in code, in
`src/bima/reference/non_payable.py`; `data/reference/irdai_non_payable_items.csv`
is an export of it, not a runtime input. The engine therefore reads nothing from
disk, which is why this bundle runs anywhere pydantic installs.
# Bima Sahayak — interactive prototype

A local web page over the project's **real** adjudication engine and **real**
verification gate. Nothing here re-implements or approximates them: every
number on the page comes from `bima.engine.claims.adjudicate` and
`bima.eval.gate.gate`, the same functions the experiments call.

## Run it

From the project root:

```powershell
.\run_prototype.ps1
```

or directly:

```powershell
python prototype\app.py          # then open http://127.0.0.1:8000
python prototype\app.py 8080     # a different port
```

The server is standard library only (`http.server`). The engine needs
**pydantic** and nothing else — no network, no API keys, no model downloads.
If `pydantic` is missing, `run_prototype.ps1` installs it.

## What to show, in order

**1. The case the project exists to make legible.** Open on *The room upgrade*.
A ₹2,61,000 bill, four days, one room category above entitlement. The family
expects roughly the bill back; the settlement is ₹1,48,275.

Point at the waterfall: the single largest deduction is the **₹71,750
proportionate deduction**, not the ₹20,000 of room rent that caused it. Upgrading
the room re-prices *every other head* in the ratio of eligible to charged room
rent. That is the clause almost no claimant knows about, and it is three and a
half times the size of the charge they think they are arguing about.

**2. The counterfactual, one click away.** Switch to *Same bill, eligible room*.
Identical treatment, room within entitlement: ₹2,12,850 payable on a ₹2,41,000
bill. The difference between the two scenarios is the entire argument.

**3. Make it bite harder.** Back on scenario 1, set **Room cap** to `0.5`%. The
eligible rate halves, the ratio worsens, and the proportionate deduction grows.
Or untick **Pharmacy excluded from it** and watch ₹31,000 of drugs come inside
the scope of the deduction.

**4. The repudiation path.** *Pre-existing, inside the waiting period* — admitted
26 months in against a 36-month PED waiting period. Nothing is payable, and the
page names the clause rather than just the outcome.

**5. The verification gate — the strongest result in the project.** Drag the
slider below the engine's answer. The gate proves, from the policy and the bill
alone and with **zero model calls**, that the payable must lie in a stated
interval; a settlement below it is caught immediately.

This is worth dwelling on. The earlier gate enforced only upper bounds, so a
settlement that was too *low* satisfied every check it made — it caught **0 of
704** under-payments. The two-sided version catches **704 of 704**, at no extra
cost, with zero false alarms across 560 claims on seven seeds.

**6. And what the gate honestly cannot do.** On scenario 1, push the slider to
**+10%**. It passes. The proven interval there is 24.7% of the bill wide, so a
settlement 10% above the engine's is genuinely inside it and the gate cannot
rule it out. The page reports that width rather than hiding behind a passing
check — a gate that proves `0 ≤ P ≤ bill` has proved nothing, and the number is
how that shows up.

## A note on what is *not* wired in

The gate's strongest check is **line-item reconciliation** —
`allowed_h + deduction_h == billed_h` per head — and it needs the generator's
own per-head working. The engine does not publish one, so the prototype runs the
gate on the interval and per-head bounds only (`lines=None`).

An earlier draft of `app.py` invented an allocation by splitting the payable
across heads in proportion to billed. That put ₹22,724 on the room head against
a ₹20,000 cap and made the gate flag the engine's *own* answer — a false alarm
manufactured entirely by the presentation layer. Feeding a verifier invented
working is exactly the error the gate exists to catch, so it is not done.

## Files

| | |
|---|---|
| `app.py` | stdlib HTTP server; builds a `PolicySpec` and `ClaimInput` from the form and calls the real engine |
| `index.html` | the page: controls, waterfall, gate panel, audit trail |
| `scenarios.json` | the four preset cases |

The policy is shaped like a real Customer Information Sheet: every field carries
provenance, and fields a CIS routinely omits are `absent()` rather than silently
zero. That distinction is load-bearing — treating an unknown sum insured as 0
over-deducted on 87% of real specs once, and is now silent bug 10 in
`scripts/verify_silent_bugs.py`.
