# A6: My policies (28 Nov 2026)

Branch `lead/a6`. Lead prompt 2.6 A6; FEATURES rows 9 (underinsurance), 12
(portfolio dashboard) and 14 (AA/ABHA comparison, replaced by upload);
BUILD_PLAN W3. Every figure below comes from `python scripts/eval_a6_portfolio.py`
(`results/a6_portfolio_eval.json`), `python scripts/eval_a6_reader.py`
(`results/a6_reader_eval.json`), both with provenance, or from the named test.
**Measured** means computed by code. **Checked by hand** is marked where it
applies. **Assumed** values are listed as assumptions.

## What the user gets

The household's health and life policies on one page (`#portfolio`, nav
"My policies"):

* **Policies**, from an uploaded or pasted schedule (A2's reader plus the
  premium, the frequency, floater or individual, and the UIN matched against
  the parsed library), from the user's own wording (A2's `/api/mypolicy/wording`),
  or typed in by hand (only the values typed are applied, and the screen says
  so). Life policies come from a schedule (sum assured, premium and frequency,
  dates, terms, life assured, plan name, UIN) or are typed in.
* **Renewals**: the health policy's end date and the life policy's next due
  date, from the schedule or the user; within 30 days is highlighted (a display
  choice, not a rule); the grace period of the health master circular is quoted.
* **Premiums** exactly as the schedules print them (a total or gross premium,
  with the net premium apart) or as typed. A total a year only where the
  frequency is known. Nothing is estimated.
* **Overlaps**: two indemnity policies on one member, with the multiple-policies
  rule quoted.
* **Gaps**: a member with no health cover the app could read; a basket claim no
  policy pays even with every waiting period served; a waiting period still
  running (from the schedule's first inception date), with the engine's ground;
  an earner with no life policy; dependants with no life cover on any earner.
* **Health underinsurance in rupees**, per member and per claim (below).
* **Life cover**: the sum assured on each life in years of the income the user
  entered; a target and a shortfall only against a multiple the user sets.

Endpoints `POST /api/portfolio/read`, `/api/portfolio/check`,
`/api/portfolio/example` (`src/bima/api/portfolio.py`; logic in
`src/bima/portfolio/`; contract in `web/API_CONTRACT.md`; fixtures
`web/fixtures/portfolio_*.json`). Screen `web/src/features/portfolio/`.

**Decision support (L13).** Policies are listed in the order the user added
them and never ranked. Every response and the screen carry: "This lists the
policies you hold and what they would pay on a stated basket of claims. It is
not a recommendation by a licensed adviser. It does not rank or recommend any
policy, and we take no commission."

**Upload instead of AA/ABHA (row 14).** Nothing is fetched from any account
aggregator, ABHA or other account. Documents are read in memory exactly as A2
reads them (same `_pages` and PDF reader, 15 MB limit), and every response says
`stored: false` with A2's privacy sentence.

## How the rupees are computed

* **The basket** is the advisor's `personal_basket`, reused unchanged:
  each member's likely claims (ADVISOR.md section 2) priced from the CGHS 2020
  Delhi/NCR NABH rate × the user's price level, the room at the user's rate
  (Rs 5,000 assumed when not given). With no price level the headline is at 1×
  and 2× and 3× are shown.
* **The engine** runs through the advisor's `simulate`, reused with four new
  keyword options whose defaults keep A1's behaviour
  (`tests/test_advisor_simulate_options.py`, checked against the engine called
  by hand): `admit_on`, `ages_at`, `sum_insured_already_used`,
  `exclusion_exceptions`. Each policy runs on its own rules with the user's sum
  insured, bonus, deductible, co-pay and room limit written over it (A2's
  `effective_spec`); a maternity benefit on the schedule lifts Excl18.
* **When.** The headline admits each claim on the report date with members at
  their age today, as if cover had run 48 months (every waiting period served;
  the advisor's fifth year). That is underinsurance: what the cover itself
  leaves to pay. A second run from the schedule's start of continuous cover
  finds the waiting periods still running.
* **Several policies on one member.** Master Circular on Health Insurance
  Business (IRDAI/HLT/CIR/PRO/84/5/2024, 29 May 2024), Chapter I, para 18(a),
  page 10: the policyholder claims under the policy of their choice, and that
  insurer coordinates "settlement of the balance amount as per the policy
  conditions". The circular does not say how the second policy's conditions
  apply to the balance, so the household's recovery is a **range**: at least
  the most any one policy pays alone, at most the smaller of the bill and the
  sum of what each pays alone. One policy gives one figure.
* **A floater** is also run with one claim per covered member in the same
  policy year (each member's largest non-maternity basket claim, in member
  order), drawing the sum insured down through the engine; the difference from
  separate years is "extra from sharing".
* **Expected a year** follows ADVISOR.md 7.8: NSS 75 admissions a year × the
  mean shortfall over the member's non-maternity claims, plus one delivery.
* **The clauses** that cause each shortfall are the engine's steps (label,
  rupees, clause id, page) and repudiation grounds, per policy.

**The rules cited** (`src/bima/portfolio/rules.py`): para 18(a) and 18(b)
(multiple policies) and para 8(a) and 8(b) (grace period) of the health master
circular, from the owner's download (15 Nov 2026; hash in `MANIFEST.sha256`).
**Checked by code:** the hash and size equal the manifest line, and all four
quotes are found word for word on their pages (`tests/test_portfolio_rules.py`,
with `BIMA_DATA_ROOT` pointing at the PDFs; skipped where they are absent).

**Life cover multiple: no rule, no default.** A full-text search of all 13
regulation PDFs in `data/manual/irdai/regulations/` for "times the (annual)
income", "income multiple", "human life value" and "multiple of (annual)
income" found nothing (28 Nov 2026). So the screen shows the cover as years of
income, and a target and shortfall appear only when the user types their own
multiple; the field is empty by default and labelled "your own assumption; no
default". This reads the brief's "neutral default of the user's own choosing"
as "no number until the user chooses one"; the lead may prefer otherwise.

## Evaluation

### 1. 100 synthetic households against an independent calculator (checked by code)

`scripts/eval_a6_portfolio.py`, seed 20261128, report date 28 Nov 2026.
Households of 1 to 5 members (single, couple, family, with a parent, senior),
0 to 3 health policies (62 households hold a typed-in policy, 53 a library
policy among the 110 standalone hospitalisation wordings) and 0 to 2 life
policies; price level, room rate, plans for a child and the life multiple given
or not at random.

The calculator imports nothing from `bima.portfolio`, `bima.advisor` or
`bima.household`. It rebuilds the basket from the CGHS CSV and the ADVISOR.md
table, settles a typed policy with its own arithmetic (room excess,
proportionate deduction with the default exempt heads, sum insured, deductible,
co-pay, in A2's documented order), settles a library policy by calling the
engine on a claim it builds itself, and recomputes the range, the floater
drawdown, the waiting-period gaps, expected cost a year (sharing only the NSS
table lookup), renewals, premiums, gaps, overlaps and life cover.

| Measure | Result | 95% interval (Wilson) |
|---|---|---|
| Households where every figure, gap, overlap, renewal, premium total and life figure matches | **100 / 100** | [0.963, 1.000] |
| Basket claims whose bill and both ends of the you-pay range match (within Rs 0.01) | **411 / 411** | [0.991, 1.000] |
| Claims shown as a range (two or more policies) | 35 | |
| Floaters drawn down in one year | 41 | |
| Gaps listed | 182 | |

**Is the comparison sharp enough?** Six mutants planted in `bima.portfolio.check`
(scratch script, not committed): the range's top not capped at the bill (49 of
100 households flagged), the range's bottom taken as the smaller policy (45),
a 31-day renewal window (2), the expected cost ignoring the NSS rate (64), the
floater not drawn down (12), waiting periods not served in the headline (30).
Every mutant is caught; the unmutated code is flagged in 0.

The match is between two implementations written by the same agent from the
same documents, so a shared misreading of a rule would pass. That is what the
hand-checked cases are for.

### 2. Known answers (checked by hand)

`tests/test_portfolio_check.py` (24 tests). The hernia bill at 1× with the
assumed Rs 5,000 room is worked by hand in the module docstring: room 15,000
plus the package 18,975 split by the bill shape and rounded half to even,
18,974; bill **33,974**. From it, by hand: one typed policy of Rs 20,000 pays
20,000 (you pay 13,974); two policies of 20,000 and 10,000 give you pay 3,974
to 13,974; two of 30,000 give 0 to 3,974 (never more than the bill); a
Rs 3,000 room limit without proportionate deduction costs (5,000 − 3,000) × 3 =
6,000; a Rs 40,000 floater on two hernias pays 33,974 and then 6,026, so
27,948 more than in separate years; a member with no cover pays the whole bill;
life cover of Rs 50 lakh on Rs 10 lakh income is 5.0 years, and 8 × income
leaves Rs 30 lakh short; renewal at 30 days is inside the window and 31 outside;
monthly Rs 2,000 is Rs 24,000 a year and a single premium is not added; Star
Health Assure's 24-month hernia wait from 29 May 2026 ends 29 May 2028.

`tests/test_demo_portfolio.py` hand-checks one demo figure (Rohan's hernia:
bill 42,974; H1's limit 1% of 5,00,000 = 5,000 a day, excess 9,000, so H1
pays 33,974 and Rohan pays 0 to 9,000).

Metamorphic relations, all passing: raising a sum insured never raises a
shortfall; adding a policy never raises a shortfall and does not change what
the others pay alone; the order of the policies changes no figure; a higher
price level never lowers the bill or the shortfall; a larger multiple or a
smaller sum assured never lowers the life shortfall; on every claim
0 ≤ you pay (low) ≤ you pay (high) ≤ bill.

### 3. The upload reader: P/R/F1 per field (synthetic schedules)

`scripts/eval_a6_reader.py`, seed 20261128, unit = schedule, 1,000-resample
percentile bootstrap, micro (pooled counts) and macro (fields with at least 5
positives). A value read wrongly is both a false positive and a false negative.

| Set | TP | FP | FN | P | R | F1 micro [95%] | F1 macro |
|---|---|---|---|---|---|---|---|
| Health, the reader's three layouts (30 schedules; premium, net premium, frequency, floater, UIN) | 116 | 0 | 0 | 1.00 | 1.00 | 1.00 [1.00, 1.00] | 1.00 |
| Life, the reader's three layouts (30 schedules; 9 fields) | 231 | 0 | 0 | 1.00 | 1.00 | 1.00 [1.00, 1.00] | 1.00 |
| Health, a wording the patterns were not written for (10) | 8 | 0 | 29 | 1.00 | 0.22 | 0.36 [0.26, 0.43] | 0.20 |
| Life, a wording the patterns were not written for (10) | 22 | 0 | 52 | 1.00 | 0.30 | 0.46 [0.40, 0.50] | 0.25 (UIN left out: 4 positives) |

The first two rows show only that the patterns do what they were written to do
on layouts written by the same author. The unseen-wording rows are the honest
figure for an unfamiliar schedule: most fields are not read at all, and none
is read wrongly, so the user types them. No real schedule has been read (the
project holds none; A2's report says why). A2's own schedule fields were
measured in `reports/A2_personal_estimate.md` and are not re-measured here.

## The demo household (synthetic; `prototype/portfolio_demo.json`)

Rohan 47 and Anita 40 (incomes Rs 18,00,000 and Rs 9,00,000), Kabir 11, Suresh
68 (marked dependant). H1 Star Health Assure (a real wording) on an invented
schedule: Rs 5,00,000 floater, first inception 15 Mar 2025, premium Rs 24,310
annual. H2 an employer cover typed in: Rs 3,00,000, room 1% a day,
proportionate deduction. L1 an invented term schedule on Rohan (Rs 1 crore,
Rs 18,000 a year, next due 15 Dec 2026). L2 an endowment typed in on Anita
(Rs 5,00,000). Room Rs 8,000 a day; price level not given; multiple 8 (the
example user's own number). Report date 28 Nov 2026.

| | |
|---|---|
| Basket bill, each claim once (1×) | Rs 4,30,645 |
| You would pay (1×) | Rs 1,87,373 to Rs 2,26,373 |
| at 2× / 3× | Rs 3,10,745 to 3,49,745 / Rs 4,34,120 to 4,73,120 |
| Rohan / Anita / Kabir | Rs 0 to 21,000 / 0 to 9,000 / 0 to 9,000 (room excess under H1; H2 covers the balance at most) |
| Suresh (no cover) | Rs 1,87,373: hernia, cataract, angioplasty in full |
| Gaps | Suresh not covered; hernia for Rohan and Anita in H1's 24-month wait until 15 Mar 2027 (Excl02) |
| Renewals within 30 days | L1 in 17 days, H2 in 22 days |
| Premiums a year (known) | Rs 82,310 (H2's not stated) |
| Life cover | Rohan 5.56 years of income, Rs 44,00,000 short of 8×; Anita 0.56 years, Rs 67,00,000 short |

## Reproduce

    python -m pytest tests/test_portfolio_*.py tests/test_api_portfolio.py tests/test_demo_portfolio.py tests/test_advisor_simulate_options.py
    BIMA_DATA_ROOT=<folder holding data/manual/irdai/regulations> python -m pytest tests/test_portfolio_rules.py
    python scripts/eval_a6_portfolio.py
    python scripts/eval_a6_reader.py
    python scripts/make_fixtures.py

## Not done, and why

* **e-Insurance Account statements** (BUILD_PLAN W3) are not read: no example
  is on disk to write patterns against. A user types those policies in.
* **ULIP and endowment policies** are listed with their sum assured; their
  true cost is A7's screen, which the row points to.
* **Benefit (fixed-sum) health policies** are listed and named in overlaps
  (para 18(b)) but never added to the rupee figures.
* **Overlap of identical exclusions** (W3's example) is not flagged: two
  policies' exclusions are visible on each policy's own page; A6 flags the
  overlap of cover instead.
