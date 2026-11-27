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

Ties are broken by product name, case-insensitive (names compared in
lower case, then by `doc_id`), so the order is deterministic. Changing the
criterion reorders the eligible set and never changes its membership.
*(Case-insensitive added 28 Nov 2026, after step 5: the spec said only "by
product name", and the independent script compared names with their letter
case, so its order differed on 100 of 100 profiles; see
`reports/A1_advisor.md` 3.2. The code always compared them in lower case.)*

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

## 7. Clarifications (27 Nov 2026, before any fit report was computed)

Questions sections 1-6 leave open, settled here so that the step-5
independent script and the advisor read the same rules. Each says why.

1. **Which CGHS list.** `cghs__New_CGHS_rate_list_2020.csv` is the CGHS 2020
   list for **Delhi/NCR** (every page header says so). The NABH rate is the
   larger figure printed on the row: the parsed CSV puts the non-NABH figure
   of a few rows into the procedure name (serial 156, phaco: "... IOL 10781",
   rate 12398), so "the higher of CGHS's two columns" is read as the larger of
   all figures on the row. **No city-tier adjustment**: no file on disk states
   a CGHS city-tier rule, and V0's tier multipliers are labelled an unsourced
   assumption. The user's price level replaces it. PM-JAY rates are on disk
   but not used (section 2 chose CGHS).
2. **Price level skipped.** The report is computed at 1×, 2× and 3×; the
   order shown first, and every rupee in it, is at **1×** (the schedule as
   printed, the least assumed). The other two are shown as orders, with the
   positions that change.
3. **Sum insured** is the user's. There is no default; without it no report
   is computed and the user is asked for it.
4. **Age at a claim** is the member's age today plus the whole years from the
   policy start to the claim date (it decides age-based co-pays). Who gets
   which claim (section 2's table) uses the age today.
5. **Each basket claim is adjudicated on its own**, with the whole sum insured
   available, no bonus accrued and no other claim that year.
6. **The fifth year** is the policy start plus 48 months. The start is the
   date the profile gives, or the day the report is computed.
7. **A planned delivery.** With a planned date, both delivery claims are
   priced at that date (so a maternity waiting period can bite); without one,
   in the fifth year. The expected cost a year counts **one** delivery: the
   mean of the normal and the caesarean claim's out-of-pocket.
8. **Expected cost a year:** for each member, NSS A10 admissions a year (sex
   "all" when not given; urban unless the user says rural) × the mean
   out-of-pocket over that member's non-maternity claims; summed over
   members, plus the one delivery.
9. **Eligibility has three states per condition: met, not met, not stated.**
   "Not stated" means the parsed policy does not state the fact either way;
   it never counts as met or as not met. Entry age and the sum-insured
   options are checked where the parsed policy states them (they are being
   added to the parse; until they are, they read "not stated"). Policies with
   no "not met" condition are listed and ordered. A policy is labelled
   **eligible** only when every condition asked about is met; otherwise it is
   **listed, unconfirmed**, with each "not stated" condition beside it
   ("not stated in the policy as we parsed it: confirm on the insurer's
   page"). OPD cover and network hospitals are never checked and say so.
   Policies with a "not met" condition are listed apart, with the reason.
   *Entry age in whole years (added 28 Nov 2026, after step 5):* a member's
   age is in whole years, so a member of age *n* is *n* to *n* + 1 years old.
   A minimum or maximum in days or months ("91 days") is met or not met only
   when that whole range is on one side of it; otherwise (a child of 0
   against 91 days) it is **not stated: confirm on the insurer's page**,
   unless the member's age in days (`age_days`) is given, when it is
   compared in days. Whole-year limits are compared on the whole years
   (17 is below 18; 65 is within "up to 65").
10. **Premiums on disk (27 Nov).** `data/premiums` holds 208 printed tables for
    11 HDFC ERGO products; none of them is among the 110 candidates (UINs
    compared, version digits ignored). So a premium is "not available" unless
    the user types their own quote.
11. **Terms to watch:** the three A3 market flags with the highest
    `worse_than_pct`; ties by term name.
12. **The trade-off** is against the next policy in the order: the difference
    in basket out-of-pocket, in premium (when both are known), and the basket
    claim with the largest absolute difference (ties: basket order).
