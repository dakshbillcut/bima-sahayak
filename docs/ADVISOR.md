# The advisor: how a fit report is made (A1 step 2)

Fixed on 19 November 2026, before any fit report was computed. A change to
anything here is a separate commit that says why, and it re-runs the evaluation.

The advisor is **decision support with criteria the user controls** (plan,
Part 1, rule 3). It never ranks policies by its own judgement. It filters by
what can be checked, runs the claims engine on the household's own basket of
likely claims, and orders by the criterion the user picks. Every rupee comes
from the engine or a cited table. A model may phrase results; it produces none.

## 1. Candidates

The 110 library documents that Track B classes as standalone hospitalisation
products (`results/spec_product_lines.json`, `category == "hospitalisation"`,
18 Nov 2026). Personal accident, OPD-only, add-ons, narrow covers (surrogacy,
PM-JAY) and the home-and-health package are not offered as health policies.

## 2. The household basket (`bima.household.basket`)

Each member gets the claims people of that age and sex are likely to make.
Each claim is priced from a cited public schedule. The rules are fixed here:

| Claim | Who gets it | Days | Schedule row (CGHS 2020 rate list) |
|---|---|---|---|
| Hernia repair (hernioplasty), planned surgery | every member aged 18+ | 3 | Inguinal Hernia - Hernioplasty, p. 11 |
| Appendix removal | every member under 18 | 3 | Appendicectomy, p. 11 |
| Cataract, day care | every member aged 50+ | 1 | Phaco with foldable IOL, p. 4 |
| Heart attack treated by angioplasty | every member aged 45+ | 4 | Balloon coronary angioplasty/PTCA without VCD, p. 13 |
| Normal delivery | a woman aged 18-45, only if the profile plans a child | 3 | Normal delivery with or without Episiotomy & P. repair, p. 15 |
| Caesarean delivery | as above | 4 | Cesarean Section, p. 15 |

* **Prices.** Each claim uses the schedule's NABH-hospital rate (the higher of
  CGHS's two columns), with row, page and file. They are **government package
  rates**, below what private hospitals charge. So the user sets a **private
  hospital price level** (a multiple of the CGHS rate). If it is skipped, the
  report is computed at **1×, 2× and 3×** and says whether the order of
  policies changes between them (owner's decision, 18 Nov 2026).
* **Room.** The user says what a room costs per day at the hospital they
  would use. If skipped, ₹5,000 a day is used (V1's standard basket: 1% of
  ₹5,00,000, the market-typical entitlement), shown as an assumption, and the
  report says whether the order changes at ₹3,000 and ₹8,000.
* **Bill.** The package price (× the price level) is split across heads with
  V0's `BILL_SHAPE`, and the room is added as days × the room rate. A CGHS
  package already includes a standard room, so this overstates the bill by
  about the cost of that room. Every policy is affected the same way.
* **When each claim happens.** It is priced in the policy's fifth year, with
  every waiting period served unless the profile names a date. Planned events
  are priced at the date the user gives, so a maternity waiting period can
  bite. Waiting periods are reported per policy with the date they end.
* **Weights.** The report states the basket total (each claim once) and,
  separately, an expected cost a year: each member's claims share that
  member's NSS 75 hospitalisation rate (Table A10, admissions per 1,000 a
  year, by age group and sex, urban or rural) equally. Maternity is weighted
  by nothing: NSS A10 excludes childbirth, so a planned delivery counts once.
  This is a stated model, not a forecast.
* **Not in the basket:** a separate ICU stay. CGHS prices no general ICU
  package, only coronary-care monitoring per day with room rent extra. Mixed
  ward-and-ICU stays are a pinned engine limitation (`PARKING_LOT.md`).

## 3. Eligibility (`filter_eligible`)

Checked, from the parsed policy:

* **Maternity**, when the profile plans a child: a policy that excludes
  maternity (Excl18 with no maternity waiting period) is not eligible; one
  whose maternity waiting period ends after the planned date is not eligible,
  with the date.
* **Restoration**, when the user requires it: `restoration_available` must be
  read as true. A policy where it was not read is listed as "not checked", not
  as failing.

Not checked, and shown on every policy as "not checked: confirm on the
insurer's page": **entry age** (not parsed; `NEEDS-B` of 18 Nov), **whether
the chosen sum insured is offered**, OPD cover, and network hospitals.
Pre-existing conditions do not exclude a policy. Each policy shows its PED
waiting period and when it would end.

## 4. Order (`criterion`, picked by the user)

1. `lowest_out_of_pocket`: the basket total the household pays, lowest first.
   This is the default.
2. `lowest_premium`: among policies with a known premium (the user's own quote,
   or a printed premium cell that matches the eldest member's age, the sum
   insured and the members exactly), lowest first. Policies whose premium is
   unknown are listed after them, unordered, saying so.
3. `lowest_expected_out_of_pocket`: the NSS-weighted expected cost a year.

Ties are broken by product name, so the order is deterministic. Changing the
criterion reorders the eligible set and never changes its membership.

## 5. What each policy shows

Out-of-pocket on each basket claim and in total (engine, with each deduction's
clause), the premium where known (with its table heading and tax basis as
printed), the three terms to watch that rank worst against the market (A3
market flags), the PED waiting period, the "not checked" list, and the
trade-off against the next policy in the order: the difference in total
out-of-pocket and in premium, and which basket claim drives the difference.

On screen, always: "This compares policies on your answers. It is not a
recommendation by a licensed adviser. We take no commission and link only to
insurers' own pages."

## 6. Evaluation (A1 step 5)

100 synthetic profiles, seed fixed in the script. The expected shortlist
under each criterion is computed by an independent script that reimplements
sections 1-4 from this document, using the engine but none of the advisor's
code. Report exact match on the ordered list. Every mismatch is explained.
