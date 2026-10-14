# W4 — switching and porting advisor (no sale)

Track B, 14 October 2026. Code: `src/bima/porting/`, `src/bima/api/porting.py`,
`web/src/features/porting/`. Registration in the router and screen list is a
`NEEDS-A` line in `TASKS.md` (Track A's files).

## What it does

The person names the policy they hold and one they are considering, months of
continuous cover, both sums insured, and the renewal date. The endpoint
returns, each with the page and quote it rests on:

* **the dates to apply between**, computed from the window the person's own
  policy states (falling back to the new policy's if theirs states none);
* **what carries over** as the current policy lists it;
* **each waiting period on the new policy**: length, months already served,
  months left on the ported sum insured, and months left on any increase;
* **whether waits restart on an increase** in sum insured, as the new
  policy's wording says;
* **a dated checklist**: what to collect now, the first and last day to
  apply, and the renewal date. Each step is either "from your policy's
  clause", with its page and quote, or a "practical step" that states no
  rule;
* **both policies' V1 scores** (clarity, and coverage with the number of
  assumed defaults), and **what the person pays on each of the 12 standard
  basket claims** under each policy, side by side
  (`results/v1_scores.json`, Track A's V1 steps 2–4, `docs/SCORES.md`).

It does not name a "best" policy, rank, show prices or commissions, or link
anywhere but the two insurers' own documents. The policy list carries each
policy's scores but stays alphabetical. The comparison shows the two amounts
and does not subtract them, and SCORES.md's wording travels with the scores:
"These scores describe the wording and the money paid on a standard set of
claims. They are not a recommendation to buy or not buy a policy." The disclaimer ("This compares
wording and coverage. It does not recommend a policy to buy.") is in every
response, and `not_shown` lists what is withheld. All dates and month counts
come from `porting/credit.py`; the screen does no arithmetic.

## Source of the rules

IRDAI's portability rules reach the policyholder through a clause every health
wording carries. `irdai.gov.in` disallows automated access in its robots.txt,
so nothing was fetched from it; the primary source is that clause in each
policy's own contract. The advisor never applies a remembered rule.

## Coverage (`data/policy_specs/portability_terms.json`)

| | policies |
|---|---:|
| Parsed health specs (V1 step 1) | 133 |
| Listed by `/api/porting/policies` (in-patient products) | 123 |
| Standard portability clause found | 69 |
| Window stated | 68 |
| — at least 30, not earlier than 60 days before **renewal** | 45 |
| — at least 45, not earlier than 60 days before **renewal** | 20 |
| — at least 45, not earlier than 60 days before **premium due date** | 3 |
| Transferable credits listed | 34 |
| Increase-in-SI restart rule stated | 66 |

The two window versions are the most useful finding for a user: a person
reading a general guide would apply at 30 days and, under 23 of these
policies, be too late.

**Credits check.** 10 of the 34 credit extractions, drawn with seed 7, were
compared with their quotes: 10 of 10 name exactly what the quote lists (checked
by Claude against the quoted text, not by a human). Before this check, 13
further policies carried an empty credit list (a sentence about transferring
"credits" that names none); they now report "the current policy's clause does
not list them" (commit a17b5a1).

## Limits

* The waiting periods come from the V1 step 1 specs, whose field precision on
  three fresh samples was 0.72, 0.76 and 0.92 (Claude-reviewed, not human;
  `reports/V1_step1_parse.md`). A wrong wait in a spec is a wrong "months
  left" here.
* V1's coverage score exists for 35 of the 133 specs: a policy is scored
  only if it states a room-rent rule (SCORES.md §2). For the rest the
  comparison shows the clarity score and the reason, and no out-of-pocket
  amounts.
* 64 of the 133 specs have no standard portability clause found; for those
  the advisor says the policy does not state a window and tells the person to
  ask the insurer in writing.
* The window is taken from one clause. If a policy's schedule or a later
  endorsement changes it, the advisor will not know.
* Portability also depends on underwriting by the new insurer, which may
  refuse or load the premium; the advisor says nothing about acceptance.

## Tests

`tests/test_porting.py` (15: credit at the boundaries, the window, both clause
versions, the empty-credit case), `tests/test_api_porting.py` (3: ordering
without ranking, the disclaimer, 400s) and `tests/test_porting_checklist.py`
(7: the checklist's dates and statuses, the window's last day inside and the
next day outside, no window, every clause step quoted, and scores and basket
side by side with the required wording). Fixtures regenerate with
`scripts/make_porting_fixtures.py`.
