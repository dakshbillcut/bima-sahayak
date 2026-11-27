# B4 (27 Nov 2026): more insurer collection, new specs, and a fresh precision sample

Lead stream B4/L7 (lead prompt section 2.7). This file is written in two steps.
The pre-registration below was committed before the field sample was drawn
or any new spec was read.

## Pre-registration of the field-precision sample (committed before drawing)

* **Pool:** every sourced field of every spec written to
  `data/policy_specs/wordings_b4/` by `scripts/parse_b4_wordings.py` (the V1
  parser, unchanged), drawn by `scripts/sample_spec_fields.py` exactly as for
  V1-3: the same field list, list-valued fields element by element, the assumed
  sum insured never sampled.
* **Draw:** n = 50, seed **20261127**, `python scripts/sample_spec_fields.py
  --specs data/policy_specs/wordings_b4 --seed 20261127 --out
  results/b4_field_sample.json`.
* **Judging:** each sampled value is judged right or wrong against the source
  PDF's own page text (the page the evidence names, read in full, not only the
  quoted span), by the agent running this stream. **Agent-checked, not by
  hand**, as V1-3b was. A value is right when the page states that value for
  that field for this policy's base cover; a value read from an optional
  cover, another plan's column, an example, or a different clause is wrong.
* **Report:** k / 50 with a Wilson 95% interval; every wrong item listed with
  the reason. Defects found are not fixed in this stream, so the number stays
  an independent measurement of the parser as it stands.

## 1. Collection from insurers' own sites (27 Nov 2026)

`scripts/b4_collect.py --batch a|b|c` (`bima.acquisition.polite`): robots.txt
first, honest User-Agent, one request every 2 s per process (each batch on
different hosts), every request in `data/census/crawl_log_{a,b,c}.csv`, three
blocked answers in a row stop the insurer. At general insurers only health
documents were taken (the link must name a health product or carry a health
UIN code). Nothing from irdai.gov.in or any aggregator. The run was
interrupted at 06:43 UTC (the lead's session ended) and resumed from the batch
logs at 17:25 UTC: document addresses already fetched were not requested again
(`skip_docs`, tested).

* **4,742 logged requests; 889 documents saved** (1.3 GB in `data/raw/b4_crawl/`,
  under the 5 GB limit; the commit message of `b4_crawl` says 965, which is
  wrong: 846 are counted in the result files and 43 more are United India's
  from the interrupted first run).
* Saved by insurer: LIC 150, Bajaj General 150, Magma 142, Tata AIG 88,
  Cholamandalam 89, Go Digit 85, IFFCO-Tokio 77, United India 43, Generali
  Central 36, Manipal Cigna 13, National 10, Shriram 3, New India 2, Niva Bupa 1.
  Acko (documents on another host), Universal Sompo, Navi, Zuno, Oriental, SBI
  General, Aditya Birla Health: none (robots refusals on document hosts, no
  health documents found in 120 pages, or JavaScript-only pages).
* **The three that blocked before, tried once:** LIC answered this time (84
  pages, 150 documents; 29 active individual products now held, was 0). HDFC
  Life and ICICI Lombard again answered robots.txt with HTTP 403, so nothing was
  fetched. IndusInd General (Reliance General's new name) answered three 503s
  in a row and was stopped by the crawler.

## 2. Parsing (V1 parser unchanged)

`scripts/parse_b4_wordings.py` reads the 27 Nov crawl, the 16 Nov HDFC ERGO
crawl and the 16 Sep general-line wordings (never parsed before) with
`bima.parsing.wording_spec.build_spec`, exactly as V1 step 1 did. Specs go to
`data/policy_specs/wordings_b4/`, not the V1 library folder, so V1's 130 parsed
and the 110 standalone set (L6, another stream) are untouched until the lead
merges them. Ledger: `results/b4_parse.json`.

| | Files |
|---|---|
| Read | 1,408 (1,006 crawl, 402 September wordings) |
| Brochure, prospectus, form or notice (by file name; not a wording) | 361 |
| Same bytes as a V1 file / as an earlier file in this run | 2 / 117 |
| Not health by content (unclear 213, life 97, travel 85, motor 81, fixed benefit 72, PA 30) | 578 |
| No text layer | 8 |
| **Parsed** | **342**, all executable (20 synthetic claims, seed 11), 245 informative |

The 342 carry **174 distinct UINs, none already in the V1 library**; 41 have
no UIN read. Fill rates: exclusions 90%, post-hospitalisation days 65%,
pre-hospitalisation 63%, waiting periods 53%, proportionate deduction 36%,
sub-limits 28%, co-pay 23%, room rent 20%, ICU 15%, exempt heads 12%,
deductible 3%.

## 3. Standalone hospitalisation (the 18 Nov method)

`scripts/check_b4_spec_product_lines.py` applies the method of
`scripts/check_spec_product_lines.py`: flag by UIN product code, title and
keyword counts, then judge each flagged spec from its title, code, CIS "type
of product" row or first pages (verdicts with evidence in
`data/policy_specs/b4_product_line_verdicts.json`). **Agent-judged, not
checked by a person.** 163 of 342 were flagged.

| Category | Specs | Distinct UINs |
|---|---|---|
| **Standalone hospitalisation** | **265** | **137** (29 specs without a UIN) |
| Narrow hospitalisation (Corona Kavach, surrogacy/oocyte donor, organ donor, dengue, accident-only hospitalisation, PM-JAY) | 19 | 8 |
| Add-on or rider | 9 | 5 |
| Group package, in-patient one optional section (Go Digit group protect family) | 10 | 4 |
| Not hospitalisation (PA, hospital cash, OPD only, drone, emigrant workers' scheme, LIC Health Shield) | 24 | 14 |
| **Not judged** (group or benefit products whose base cover the first pages did not settle: Go Digit Life Healthy group/glow, Digit S..., HDFC ERGO Sarv Suraksha Plus and Home Credit Assure Shakti, Generali Poorna Suraksha group, Bajaj Personal..., Chola Health and Accident) | 15 | 8 |

So the new set adds **265 standalone hospitalisation specs, 137 distinct
products by UIN** (up to 15 specs / 8 UINs more if the not-judged ones are
hospitalisation). Many specs are a product's wording and its CIS, or several
versions; count products by UIN, not specs.

## 4. Field precision on a fresh sample (pre-registered above)

`results/b4_field_sample.json`: pool 1,273 sourced fields in the 342 specs,
n = 50, seed 20261127. **Agent-checked against the source page's full text,
not by hand**, as V1-3b was.

| Rule | Right | Precision [95% Wilson] |
|---|---|---|
| **Strict** (pre-registered: a value that leaves out a cap, band or plan condition printed with it is wrong) | **39 / 50** | **0.78 [0.65, 0.87]** |
| A left-out rupee or percent cap allowed (added after the first 24 items were read, because V1-3's labels do not say how caps were judged) | 45 / 50 | 0.90 [0.79, 0.96] |

The 11 strict misses: 6 limits whose printed cap ("subject to maximum of
Rs 50,000", "or Rs 40,000 whichever is lower") is left out although the
schema has room for both (cataract 5, room rent 1); a worked example read as
the room limit (Go Digit Health Plus, "if You have opted a room rent limit of
Rs 1,500"); a room limit that applies only to sums insured up to 2 lakh (Chola
Flexi Health Supreme); a template's option list read as 180 days (Go Digit
group CIS "<<0, 30, 60, 90, 120, 180 days>>"); a plan-only cataract limit
(United India Gold and Senior Citizen); and post-hospitalisation's 60 days read
as pre-hospitalisation (Bajaj Silver Health Plan B). Two more values are a
plan-table column the spec does not name (counted right). **Read with V1-3
(0.92) and V1-3b (0.90):** those samples were drawn from the library the
parser was developed on; this one is from insurers it had never seen (Bajaj,
Chola, Go Digit, Magma, Tata AIG, United India, National), so 0.78 strict is
the out-of-sample figure. The defects were not fixed here, so the number
stays independent.

## 5. Census coverage after the crawl (`reports/B4_coverage.md`)

| Segment | 16 Nov | 27 Nov |
|---|---|---|
| Retail individual health, by UIN or name (a floor: the list stops at FY2022-23) | 71 / 691 = 10.3% [8.2, 12.8] | **87 / 691 = 12.6% [10.3, 15.3]** |
| Active individual life, by UIN | 265 / 971 = 27.3% [24.6, 30.2] | **294 / 971 = 30.3% [27.5, 33.2]** |
| Held health UINs not in IRDAI's list (post-FY2022-23 filings) | 101 | 197 |

Most of what the crawl added at general insurers is newer than IRDAI's health
list, so the health percentage moves little; the 197 UINs outside the list
are the post-FY2022-23 products the census cannot count.

## Reproduce

```
python scripts/b4_collect.py --batch a lic hdfc_life icici_lombard bajaj_general chola_ms iffco_tokio magma go_digit
python scripts/b4_collect.py --batch b acko_general tata_aig universal_sompo reliance_general shriram_general navi_general zuno sbi_general
python scripts/b4_collect.py --batch c new_india united_india national oriental generali_central_gi manipal_cigna niva_bupa aditya_birla_health
python scripts/parse_b4_wordings.py
python scripts/check_b4_spec_product_lines.py
python scripts/sample_spec_fields.py --specs data/policy_specs/wordings_b4 --seed 20261127 --out results/b4_field_sample.json
python scripts/extract_held_uins.py
BIMA_DATA_ROOT="C:/Users/dc163/Desktop/Minor Project_DakshAmey" python scripts/build_census.py   # the life workbooks live in the data checkout
python scripts/report_b4_coverage.py
```
