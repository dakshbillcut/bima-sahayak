# R6 scoring rule (written before any comparison was run)

**Status:** fixed on 18 Nov 2026, after both annotation files were committed
(`tools/r6/annotator_a.json` at `e8bb5e3`, `tools/r6/annotator_b.json` at
`c84724d`) and **before any agreement, review set or parser score was
computed**. What I had seen when writing it: annotator A's notes; the list of
distinct value strings each annotator used per field (no pairing by policy);
the parser's value vocabulary over all 130 specs. Anything changed after the
first run is recorded at the bottom as an amendment, with the reason.

Code: `src/bima/eval/r6.py` (`canon`, `agree`, `anchor2`, `parser_value`).
Runner: `scripts/run_r6_compare.py`. Owner review importer:
`scripts/import_r6_review.py`.

## 1. Policy sets

| Set | Policies | Why |
|---|---|---|
| **all25** | the 25 in `tools/r6/selection.json` | as selected |
| **hosp21** (primary) | all25 minus p02, p03, p04, p08 | the four annotator A found are not hospitalisation policies (three personal accident, one drone) |
| **hosp19** | hosp21 minus p06 and p17 | p06 Care Student Explore is a student travel policy (dropped from the library as travel on 16 Nov, `a91c075`); p17 Star Group OPD Care's base cover is out-patient. Both were already listed as not in-patient indemnity in `reports/V1_step1_parse.md` |

Numbers are reported for all three. hosp21 is the headline set because it
follows the owner's instruction; hosp19 is the cleaner one.

## 2. Canonical values

Every value (annotator or parser) becomes one canonical string, or
**unknown**. Unknown means: `"unknown"`, null, empty, or the guide's
placeholder with no number filled in (`"N% of sum insured"`).

| Field | Canonical forms |
|---|---|
| `co_pay_percent` | `n:<int>` |
| `co_pay_condition` | `always`, `none`, `voluntary`, `zone`, `age` or `age:<N>`, `network`, else `text:<words>` |
| `room_rent_limit`, `icu_limit` | `pct_si:<N>`, `rs:<N>`, `pct_ded:<N>`, `no_limit`, `cat:<category>`, `alt:<a>|<b>` |
| `proportionate_deduction`, `day_care_covered`, `ayush_covered` | `true`, `false` |
| `proportionate_exempt_heads` | `set:<sorted heads>`; `none` = empty set |
| `initial_waiting_days`, `pre_/post_hospitalisation_days` | `n:<int>` |
| `ped_`, `specific_disease_waiting_months` | `n:<int>` |
| `maternity_waiting_months` | `n:<int>` or `not_covered` |
| `cataract_sub_limit` | `rs:<N>`, `pct_si:<N>`, `none` |

**Room and ICU limits (the owner's point 2).**

* A **percentage of the sum insured** is `pct_si:N`. "Covered up to Sum
  Insured" and "no limit" / "no capping" / "any room" are `no_limit`.
* A **percentage of the deductible** (top-up p12) is `pct_ded:N`. It is a
  different basis from `pct_si:N` and **never agrees** with it, even at the
  same N. The parser has no deductible basis, so a parser `pct_si:1` against a
  silver `pct_ded:1` is wrong.
* A **category** is `cat:<c>`, with the category reduced to one of:
  `single_private` (single / private / single private, with or without
  "AC" or "air-conditioned"), `shared` (shared, twin sharing, double
  occupancy), `general_ward`, `deluxe`, `suite`; anything else is
  `cat:<words>`. Two categories agree only if they reduce to the same one.
  A category **never agrees with a rupee or percentage cap**: they are
  different statements of the limit, and which is the operative one is a
  question for the owner's review, not for the scorer.
* For the parser, the value is its `normal_room` / `icu` limit
  (`pct_sum_insured` → `pct_si`, `absolute` → `rs`, `no_limit` → `no_limit`);
  when `normal_room` is empty and `room_category` is filled, the category.
* A value with two alternatives ("Rs 3,000 per day or Shared Room") is
  `alt:` and agrees only with the same pair.

**Exempt heads.** Heads reduce to: `pharmacy` (pharmacy, medicines, drugs,
pharmaceuticals), `consumables`, `implants` (implants, body implants),
`devices` (medical devices), `diagnostics`, `icu` (ICU charges); anything else
is kept as its words. Agreement is equality of the sets.

**Co-pay condition.** `age` without a number (annotator B wrote the guide's
literal "age above N") agrees with `age:<N>` for any N; two numbers must be
equal.

**Numbers.** Rupees ignore commas and "per day" / "per eye"; percentages keep
the `%`, so `1%` never equals `1`.

## 3. Anchoring (when a value counts at all)

A value counts only if its quote is on the stated page and the value is
supported by the quote. "On the page": after lower-casing and collapsing
everything that is not a letter, digit, `%` or `.` to one space, the quote is
a substring of the page text from **either** PyMuPDF (what annotator B was
shown) **or** `pdftotext` (what annotator A used). "Supported":

* rupee, percentage, `age:<N>` and other non-zero numbers: the number appears
  in the quote;
* category labels (`true`/`false`, `none`, `no_limit`, `not_covered`,
  `always`, `voluntary`, `zone`, `age`, `network`, room `cat:`, `n:0`,
  exempt-head sets): the quote is on the page; the label itself is judged by
  the second annotator and the owner, not by string match;
* anything else: its words appear in the quote.

This extends the committed `anchor()` (v1), which only let six category words
through and so rejected category labels the guide itself asks for
("voluntary", "zone", "age above N") whenever the clause words them
differently. v1's pass counts are reported beside v2's.

## 4. The 27 empty quotes: two views

Annotator A left the quote empty for co-pay 0 / "none" where the policy has
no co-pay clause and for cataract "none" where there is no sub-limit.

* **View U (strict, the guide):** an empty quote is unanchored, so the value
  is unknown.
* **View N (none):** for `co_pay_percent`, `co_pay_condition` and
  `cataract_sub_limit` only, a value of 0 / `none` with an empty quote counts
  as stated "none". This applies to either annotator.

Every agreement and parser figure is given in both views.

## 5. Agreement

For each (policy, field) cell, with both values anchored or unknown:

| Outcome | Meaning |
|---|---|
| agree-value | both known and `agree` |
| agree-unknown | both unknown ("not stated" by both) |
| one-sided | one known, the other unknown |
| disagree | both known, not `agree` |

Reported per set and view: **cell agreement** = (agree-value +
agree-unknown) / cells; **value agreement** = agree-value / cells where at
least one is known; per field and overall; Wilson intervals per field,
policy-cluster bootstrap (10,000 resamples, seed 20261118) overall.

## 6. Owner's review page (C1)

`tools/r6/review.html`. Items: **every cell that is one-sided or disagree in
either view**, over all 25 policies (the four non-hospitalisation ones are
marked and placed last, so they can be skipped), plus **20 cells that are
agree-value in both views**, drawn at seed 20261118 from hosp21. Each item
shows both values, both quotes and pages, the page text with the quote
highlighted, and a link to the PDF page. The owner picks: annotator A's value,
annotator B's value, both (when they agree), another value (typed), or "not
stated in the document". No parser output is shown. Export CSV:
`item_id, policy, field, answer, value, note`.

## 7. Silver set and parser scores

**Silver, before review** = agree-value cells (that value) and agree-unknown
cells ("not stated"); one-sided and disagree cells are undecided and left out.
**Silver, after review** = the same with every reviewed cell replaced by the
owner's answer; the 20 audited agreed cells give the **audit error rate** on
agreed values (Wilson).

**Parser value** = what the parser hands the engine:

* `co_pay_percent`: the percentage when `applies_when` is `always`, else 0;
  no co-pay found → 0 (the guide's "0 if none stated as applying to all
  claims"). `co_pay_condition`: `always` / `zone` / `age:<N>`; not found →
  `none`; "optional" → `voluntary`; "outside the network" → `network`;
  "stated circumstance (not representable)" → unknown.
* `initial_waiting_days` = initial months × 30.
* `specific_disease_waiting_months`: the most frequent value among its
  specific-disease periods (ties → the shorter).
* `maternity_waiting_months`: the maternity period if there is one; else
  `not_covered` if the exclusions carry `Excl18`; else unknown.
* `cataract_sub_limit`: the cataract sub-limit if there is one, else `none`.
* Others: the field directly; empty → unknown.

A policy with no spec in the library (p06, removed as travel) has every
parser value unknown.

**Precision** = parser values equal to the reference / parser values where
the reference is decided (a value where the reference says "not stated" is
wrong). **Recall** = parser values equal to the reference / reference cells
with a value. References: silver before review; each annotator alone (its
anchored value, unknown read as "not stated"), the "per family" figures;
silver after review. Wilson per field; policy-cluster bootstrap overall.

## Amendments

Both were made after the first run (18 Nov), from reading why quotes failed,
before any parser score was looked at beyond the one summary line the first
run printed. The first run's numbers are not kept; they rested on the defect
in amendment 2.

1. **A placeholder quote is an empty quote.** Annotator B wrote the quote
   `"unknown"` (page null or −1) where it had nothing to quote, 47 times,
   while still giving a value (16 cataract "none", 8 co-pay 0, 7 co-pay
   condition "none", 6 proportionate deduction `false`, and others). Quotes
   `""`, `"unknown"`, `"n/a"`, `"na"`, `"none"`, `"-"`, `"null"`,
   `"not stated"` are now empty, so view N treats B's unquoted 0 / "none" on
   the three fields exactly as it treats A's. Values on other fields with such
   a quote stay unanchored.
2. **A value given but not anchored is not "not stated".** As written, a cell
   where both annotators gave a value and neither quote anchored scored as
   agree-unknown, became silver "not stated" and never reached the owner
   (for example p13 room rent, where both said Rs 2,000 per day from a table;
   p18 cataract Rs 40,000 per eye). Such a cell is now **unanchored**: it
   counts as not agreed, is undecided in the silver set, and goes on the
   review page. In the single-annotator references, a value that did not
   anchor is undecided rather than "not stated". Why quotes failed: annotator
   A, 10 quotes, all from tables, whose cells `pdftotext` on this machine
   orders differently from the text A used; annotator B, 29 real quotes, 15
   of them exactly one page after the stated page and 14 not found on any
   page, plus 5 whose number is not in the quote.
