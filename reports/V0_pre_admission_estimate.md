# V0 — pre-admission estimate

Track A, 14 October 2026. Code: `src/bima/api/estimate.py`. Screen:
`web/src/features/estimate/`. Tests: `tests/test_estimate.py` (27).
Reproduce every figure below with:

```
python -m pytest tests/test_estimate.py -v
python prototype/app.py       # then open http://127.0.0.1:8000/#estimate
```

**The feature exists for one number: what taking a room above your entitlement
will actually cost you, before you take it.** On the worked example that is
**₹61,175** against an extra room charge of ₹20,000 — a factor of three, and
the difference is a clause almost no policyholder has read.

---

## 1. What it does

Given a policy, a procedure and a city, it prices **five room choices** and
reports what the policy pays and what the patient pays for each.

The engine does the arithmetic. This module only builds a plausible bill and
calls `adjudicate()` five times, so every figure carries the same clause
citations as the claim screen, and the gate's guarantees apply unchanged.

### Worked example

₹1,50,000 procedure, tier-1 city, 4 nights, ₹5,00,000 sum insured, 1% room cap
(₹5,000/day entitled), 10% co-pay.

| Room | Rate/day | Bill | Policy pays | **You pay** | Proportionate deduction |
|---|---|---|---|---|---|
| General ward | ₹2,500 | ₹1,60,000 | ₹1,44,000 | **₹16,000** | — |
| Shared room | ₹4,000 | ₹1,66,000 | ₹1,49,400 | **₹16,600** | — |
| At your entitlement | ₹5,000 | ₹1,70,000 | ₹1,53,000 | **₹17,000** | — |
| One category up | ₹10,000 | ₹1,90,000 | ₹1,11,825 | **₹78,175** | −₹45,750 |
| Deluxe / suite | ₹15,000 | ₹2,10,000 | ₹98,100 | **₹1,11,900** | −₹61,000 |

Reading across the "one category up" row: the room costs ₹20,000 more over four
nights, and the patient pays **₹61,175** more. The gap is the proportionate
deduction, which re-prices the surgeon, the theatre, the scans and the nursing
in the ratio of entitled rent to charged rent.

---

## 2. Where the numbers come from

| Input | Source | Status |
|---|---|---|
| Procedure cost | `data/reference/pmjay__HBP-2.0-Package-master.csv` (PMJAY HBP 2.0, 2022) and `cghs__New_CGHS_rate_list_2020.csv` (CGHS NABH, 2020) | **Published**. 2,814 procedures searchable; every response carries the schedule and year |
| Settlement | `bima.engine.claims.adjudicate` | **Deterministic**, same engine as every experiment |
| Bill composition | proportions from `bima.synth.bills`, built to match the itemised bills in the award corpus | **Assumption**, stated on screen |
| City tier multiplier | metro 1.25, tier1 1.00, tier2 0.85, tier3 0.75 | **Our assumption, not published.** CGHS publishes separate city lists rather than a multiplier. Labelled as ours on screen and in the response |
| Stay length | user input, default 4 nights | user input |

The screen lists all five assumptions and ends with: *"An estimate, not a
quotation. It shows how this policy's clauses would apply to a bill of this
size and shape. Your hospital's actual bill decides the real figure."*

---

## 3. What was checked

27 tests. The interesting ones are metamorphic, because there is no gold answer
to compare an estimate against — what can be checked is that it obeys the
clauses it claims to implement.

| Relation | Why it matters |
|---|---|
| A cheaper room never increases what the patient pays | The acceptance criterion from the plan. If this inverts, the screen's advice is backwards |
| At or below entitlement, the proportionate deduction is exactly 0 | It is triggered by exceeding the cap, not by the room's price |
| Adding a co-pay never lowers what the patient pays | |
| A longer stay never costs less | |
| A metro estimate is never below a tier-2 one | |
| More cover never leaves you worse off **at the same room rate** | See §4 |
| Every option keeps the engine's clause citations | Rule 2 |
| Every rate carries its schedule and year | Rule 5 |

---

## 4. Two bugs the tests caught, both in code written for this slice

Recorded because both would have produced a confident wrong rupee figure, which
is the failure mode this project is organised around.

**A negative cost silently became positive.** `_money("-5")` returned `5`. The
parser stripped every non-digit character, and a minus sign is not a digit. A
negative procedure cost would then have passed validation and produced an
estimate.

**A currency prefix moved the decimal point.** `_money("Rs. 1,23,456")` returned
**0.123456** — the full stop in "Rs." survived the strip as a decimal point, so
the figure came out six orders of magnitude low. The schedules on disk happen to
use bare integers, so this would not have fired on them; it would have fired the
first time anyone typed a formatted amount into the form.

Both are fixed by matching the number with a regex rather than carving it out of
the surrounding text, and both now have tests.

**A third failure was my test being wrong, not the code.** "A higher sum insured
never leaves the patient worse off" failed, correctly: the room cap is a
*percentage* of the sum insured, so a bigger policy entitles you to a dearer
room, and taking it means a bigger bill and a bigger co-pay. The relation only
holds with the room rate held fixed, and the test now says so.

---

## 5. Limitations

1. **The bill shape is synthetic.** Real bills vary enormously in how cost
   divides between heads, and the proportionate deduction is sensitive to that
   split because exempt heads (pharmacy, consumables, implants) are carved out.
   The direction of the finding is robust; the exact rupee figure is not.
2. **The tier multiplier is invented.** It is the one number here with no
   published source, and it is labelled as such everywhere it appears.
3. **No pre- and post-hospitalisation expenses**, which a real claim includes.
4. **One procedure at a time.** Comorbidities and multi-procedure admissions are
   not modelled.
5. **Hospitals are not bound by CGHS or PMJAY rates** and routinely charge
   above them. The schedules are a floor, not a forecast, and the screen says so.

---

## 6. What the paper can take from this

Nothing is claimed as a research result. The one reportable observation:

> For a ₹1,50,000 procedure under a typical ₹5,00,000 floater with a 1% room
> cap, choosing a room one category above entitlement increases the patient's
> share from ₹17,000 to ₹78,175 — a 4.6× increase, of which only ₹20,000 is the
> room charge itself.

That is arithmetic over published rates and one policy's clauses, not an
empirical finding, and should be presented as a worked illustration.
