# A2 — "My policy" and the personalised pre-hospitalisation estimate

Track A, 11 November 2026. Branch `slice/A2-my-policy`.

| | |
|---|---|
| Code | `src/bima/personal/` (`policy.py`, `schedule.py`, `estimate.py`), `src/bima/bills/lines.py`, `src/bima/api/mypolicy.py` |
| Screen | `web/src/features/mypolicy/` ("My policy") |
| Routes | six under `/api/mypolicy/`; see `web/API_CONTRACT.md` |
| Tests | `test_personal_policy.py` (15), `test_personal_estimate.py` (81), `test_bill_lines.py` (25), `test_api_mypolicy.py` (14), `test_eval_a2.py` (11), `test_demo_mypolicy.py` (8), six contract tests |
| Evaluation | `scripts/eval_a2_personal.py` → `results/a2_personal_eval.json` |

Reproduce:

```
python -m pytest tests/test_personal_policy.py tests/test_personal_estimate.py tests/test_bill_lines.py tests/test_api_mypolicy.py tests/test_eval_a2.py tests/test_demo_mypolicy.py -v
python scripts/eval_a2_personal.py
python prototype/app.py        # then http://127.0.0.1:8000/#mypolicy, "Load the worked example"
```

**Every person, schedule and hospital estimate in this report is synthetic.**
The policies are the real parsed wordings. The project holds no real customer
schedule and no real hospital estimate.

---

## 1. What it does

A user picks their policy from the parsed library by UIN or name (or uploads
the wording), pastes their schedule, describes the planned admission, and
gets, for each room choice: what the policy pays, what they pay, every
deduction with its clause or schedule page, the gate's checked range, flags
with dates, and the cover left this year.

Three rules shaped the design.

**1. Every personal value says where it came from.** `Provided.source` is
`schedule` (with page and the line read), `user`, or `not_provided`. The
screen prints "from your schedule, page 1", "you told us" or "not provided"
next to each one.

**2. Nothing is assumed silently.** A value that was not given is never
filled in quietly. The estimate names what it used and one alternative,
labelled as an illustration, and **prices both**:

| Not given | Used | Illustration priced alongside |
|---|---|---|
| Sum insured (library policies carry ₹5,00,000 at confidence 0) | ₹5,00,000 | double |
| Cumulative bonus | none | half the sum insured |
| Claims paid this year | none | half the sum insured |
| Start of continuous cover | every waiting period served | cover that started 12 months before admission |
| Whether the admission is for a declared condition | no | yes |
| Deductible (wording states none) | none | ₹25,000 |
| Co-pay (wording states none) | none | 10% |
| Room limit (wording states none) | no cap | 1% of the sum insured a day |
| Age (wording has an age-based co-pay) | at or below the threshold | above it |

The illustrations show the size of an effect. They are not predictions, and
the response marks each `alternative_is_illustration: true`.

**3. With no personal value, the estimate is the generic one.** Personal
values enter the engine's input in one function (`effective_spec`), which
returns the base spec unchanged when nothing is provided. "Differs from the
generic estimate when, and only when, a personal field differs" is tested in
both directions: seven fields each change the money in a case built so that
they bind; four fields that cannot affect money do not.

## 2. Findings from running real parsed wordings through it

These were not in the plan. Each changed the code and is tested.

1. **The wording's bonus rate was being credited as bonus earned.**
   `PolicySpec.cumulative_bonus_pct` holds the accrual rate in 45 of 133
   specs ("5% of sum insured per claim-free year"). The engine adds it to the
   sum insured. The personal estimate now credits a bonus only when the
   schedule or the user states one. Open item for the schema in
   `PARKING_LOT.md`.
2. **Specified-disease waiting periods are parsed without their list.** All
   74 wordings that have one carry an empty `applies_to`, so the engine can
   never apply that period. The estimate
   now raises a dated warning ("that waiting period runs until 15 March 2027…
   this estimate does NOT apply it") instead of saying nothing.
3. **A wording can list Excl01 to Excl03 with no months parsed.** The estimate
   warns that the waiting period was not read and is not applied.
4. **"Co-payment: Nil" on a schedule must not cancel the wording's own
   co-pay.** A schedule records the voluntary co-pay chosen; 21 wordings
   impose one by age or zone. Nil leaves the wording's rule in place; a
   positive schedule co-pay is applied and, where the wording has one too,
   flagged ("this estimate applies your schedule's only").
5. **Only 2 of the 133 wordings state both a room rule and a proportionate
   deduction clause.** That limits how much of the engine's main mechanism any
   evaluation on real wordings can reach (section 4).

## 3. Tests

- **Known answers**, hand-computed in the docstrings: at the entitlement
  (₹1,70,000 paid in full); one category up (₹20,000 excess, ₹45,750
  proportionate, you pay ₹65,750); schedule values with ₹7,00,000 already paid
  (sum insured cap ₹55,000, co-pay ₹12,500); a hospital estimate with a
  non-payable line.
- **Metamorphic**, over six policy variants and three bill sizes: a cheaper
  room never raises the user's share (18 cases); more remaining sum insured
  never raises it (18); admission on or after the day a waiting period is
  served never lowers the payout (12).
- **Dates.** The flag date is the first day the engine pays, checked one day
  either side, including a policy that starts on the 31st.
- **Schedule reader.** Day-first dates; ages computed at the policy start; two
  different sums insured is a conflict and the field is not used; a premium or
  a helpline number is not mistaken for a sum insured.
- **Bill lines.** Reconciliation to the printed total; a dropped line and a
  misread digit both show as a mismatch with its size, and no line is invented
  to close the gap.

## 4. Evaluation: 30 synthetic users

`python scripts/eval_a2_personal.py`, seed 20261111. Each user has a schedule
in one of three layouts (full schedule, certificate, e-card), a hospital's
written estimate, and answers to what the schedule leaves open. The product
path is run end to end and every room's payout is compared with a second
calculator in the script.

| Measure | Result | 95% interval (Wilson) |
|---|---|---|
| Users with every room's payout exactly right | **30 / 30** | [0.89, 1.00] |
| Room options exactly right | 90 / 90 | [0.96, 1.00] |
| Schedule fields read correctly | 157 / 157 | [0.98, 1.00] |
| Hospital estimates reconciled, every line read | 30 / 30 | [0.89, 1.00] |
| Mismatches to explain | none | |

**Read these numbers with four cautions.**

1. **"Expected" is a second calculator, not a hand check.** It reads the raw
   policy JSON and the true values, and imports nothing from the engine or the
   personal module (a test enforces that). The plan asks for hand-checked
   outputs; that needs a person (done for 10 users on 27 Nov, section 5a).
   Three cases are worked by hand in section 5,
   and every user's documents and workings are in the results file for the
   owner to check.
2. **One author wrote the schedule layouts and the reader.** 157 of 157 says
   the reader handles the layouts it was written against. It says nothing
   about a real insurer's schedule. Measured on real schedules: not done; none
   exist in the project.
3. **The first design also scored 30/30 and could not have failed on one
   fault.** No room option triggered a proportionate deduction, so a bill line
   classified under the wrong head changed no answer. A third stratum of ten
   users on the wordings that state the clause fixed that. This was a change
   to the evaluation after seeing a result, made to make it harder, and is
   recorded here for that reason.
4. **That stratum draws on two wordings**, because only two have both a room
   rule and the clause. The 30 users span 20 distinct wordings.

**Can it fail?** `tests/test_eval_a2.py` breaks the product four ways and
requires the evaluation to notice:

| Planted fault | Users who then mismatch |
|---|---|
| The schedule's bonus is ignored | 3 |
| Dates read month-first | 1 |
| Claims already paid are forgotten | 4 |
| Surgeon fees classified as pharmacy | 4 |

Deductions reached across the 90 room options: non-payable items 30, room
excess 20, deductible 18, co-pay 12, sum insured cap 10, proportionate 8,
repudiated 6, paid in full 18.

## 5. Three cases worked by hand

**The demo example** (`prototype/mypolicy_demo.json`; Star Health Assure,
UIN SHAHLIP26048V032526). Schedule: sum insured ₹7,50,000, room ₹7,500 a day,
co-pay 10%. Non-room lines: 55,000 + 15,000 + 22,000 + 18,500 + 12,400 + 6,300
+ 1,800 = ₹1,31,000.

| | At entitlement (₹7,500) | One category up (₹15,000) |
|---|---|---|
| Room, 3 days | 22,500 | 45,000 |
| Bill | 1,53,500 | 1,76,000 |
| Gloves (IRDAI Annexure I) | −1,800 | −1,800 |
| Room excess | — | −22,500 |
| Co-pay 10% of 1,51,700 | −15,170 | −15,170 |
| **Policy pays** | **1,36,530** | **1,36,530** |
| **You pay** | **16,970** | **39,470** |

**U03** (Star Net Plus, UIN SHAHLGP21267V022021; 2% of sum insured room cap,
proportionate deduction, exempt heads not stated so the common default is
used). Sum insured ₹10,00,000: cap ₹20,000 a day. Room at ₹28,000 for 7 days.

- Bill: 1,96,000 + 1,23,300 = 3,19,300.
- Room excess: (28,000 − 20,000) × 7 = 56,000.
- Ratio 20,000 / 28,000 = 0.714286. Scalable heads: nursing 8,200 +
  anaesthetist 24,800 + laboratory 11,300 + surgeon 47,500 = 91,800 (pharmacy
  exempt). Cut: 91,800 × 0.285714 = 26,228.55.
- Policy pays 3,19,300 − 56,000 − 26,228.55 = **2,37,071.45**. Product: the same.

**U18** (same wording, e-card layout). The user says cover started 20 days
before admission. The 1-month initial waiting period has 0 months served:
**repudiated, policy pays 0** at every room. Product: the same, citing Excl03.

## 5a. The hand check (C2, 27 Nov 2026)

Ten of the 30 users (`tools/handcheck_a2/kit.json`), at their three room
rates, were checked by hand by Daksh on the record page "Bima Sahayak Hand
Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`; owner's statement of 26 Nov,
lead prompt L2: "All annotation, mine and Amey's, was done manually and then
uploaded through a script"). One reader; minutes not recorded.

**30 of 30 hand answers agree with the product within Rs 1** (Wilson 95%
[0.886, 1.0]), and 30 of 30 with the independent calculator. Four differ by
4 to 5 paise (U12 and U24 at the 2x and 4x rooms; where the paise arise
was not investigated). No disagreement. The product figures are
from the current specs (after the Excl02 switch, `1bce868`). Details:
`reports/A2_handcheck.md`, `results/a2_handcheck.json`; reproduce with
`python scripts/import_c2_handcheck.py tools/handcheck_a2/results_daksh.csv`.

## 6. Hand-offs

- **Pre-authorisation pack (W2):** `/api/mypolicy/preauth` builds the same
  IRDAI Part C form and checklist, with the expected amount and flags from the
  personalised estimate at the room the user intends to take.
- **Advisor (A1):** will take `PersonalPolicy` directly.
- **Claim understander (A4):** `bima.bills.lines` and `PersonalPolicy` are its
  starting point.

## 7. What is not done

| | |
|---|---|
| Hand check of all 30 users by a person | 10 of the 30 checked by hand (C2, section 5a): 30/30 within Rs 1. The other 20 are not hand-checked; workings in `results/a2_personal_eval.json` |
| Schedule reader on real schedules | No real schedules exist in the project |
| PDF upload in the laptop demo | Works where `pdfplumber` (schedule) or `pymupdf` (wording) is installed; the demo's `requirements-demo.txt` has neither, so the demo takes pasted text and says why. Not added: each is one more install to fail offline |
| Procedure picker from the 2,814-procedure list on this screen | The screen takes the hospital's estimate or one typed cost. The search endpoint exists (`/api/procedures`, used by "Before admission"); wiring it in is a small frontend change |
| Mixed ward-plus-ICU stays, ICU room options | Engine limitation recorded in A0 |
| Latency on the laptop | Not measured in this clone. The 30-user run (90 requests through the router) takes about 1.5 s here including Python start-up |
