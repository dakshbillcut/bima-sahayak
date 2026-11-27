# B5.2 Premium tables from insurers' own prospectuses (16 Nov 2026)

**Source.** Only documents the polite crawl fetched from insurers' own sites
(robots.txt first, honest agent, one request every 2 s, every URL in
`data/census/crawl_log.csv`). No quote engine or aggregator was used.

## What was found

Before the crawl, none of the 3,392 held PDFs printed a premium table
(`scripts/survey_premium_tables.py`). In the crawl, HDFC ERGO's prospectuses
do, as text:

| | |
|---|---|
| Documents with a table read | 10 (all HDFC ERGO prospectuses) |
| Tables | 208: columns are sums insured in 147, family compositions ("1A", "2A 1C") in 60, a top-up's deductibles at one sum insured in 1 |
| Printed premiums (cells) | 17,304 |
| Cells printed as not offered ("-", "NA", "0") | 638, kept out |
| Products (UINs) | 11; 3 of them in the IRDAI census (Arogya Sanjeevani HDFHLIP20175V011920, HDFHLIP21131V012021, HDHHLIP21340V022021). The others were filed after FY2022-23, where IRDAI's list stops |
| Tax basis | 8,581 cells "excluding GST" as printed; 8,723 "unstated" (my:Optima Secure, most of Health Wallet and Optima Restore do not say) |
| Check: priced against the grain in the same row (larger sum insured cheaper, or larger deductible dearer) | **0** |

Files: `data/premiums/tables.csv` (one row per table: UIN, product, file,
hash, source URL, retrieval time, page, the table's own heading verbatim, tax
basis, what the columns are, and the one sum insured a non-sum-insured table
is for) and `data/premiums/cells.csv` (table, age band, column as printed,
sum insured, deductible, members, premium). Counts: `results/b5_premiums.json`.

## How it is read (`bima.parsing.premium_tables`)

An "Age" header and its columns: sums insured after it (western or Indian
grouping, including a heading wrapped across two lines), family compositions
after it, or a "Deductible ..." line before it; then rows of an age label and
exactly one premium per column. A table whose rows do not line up with its
header is dropped whole, never partly read. Rows that are not ages before
the first age row ("Reserve Benefit") are skipped and counted (35). The
heading above each table (plan, city tier, deductible, number of adults) is
kept verbatim, because the plan variant, zone and family size live there and
are not parsed into fields yet. Eight known-answer tests, including Arogya
Sanjeevani p.25 and Health Wallet p.29 and p.52.

## Not read, and why

* **Brochures** the survey flags (Arogya Sanjeevani, critical illness, Energy,
  Health Suraksha top-up, iCan, Medisure) and two prospectuses (file names
  beginning `critical-adv` and `hdfc-ergo-ho`) are not read yet: their grids
  have other layouts (ages as columns, plans side by side).
* **21 pages in 10 documents** look like premium tables printed as pictures;
  they need OCR, and OCR'd digits would need checking before use.
* **Other insurers:** only HDFC ERGO and 24 LIC documents were collected. HDFC
  Life and ICICI Lombard block at robots.txt; LIC answered 503 after 24
  documents (`reports/B4_coverage.md`).

## For Track A

`bima.advisor_data.premium_rows(uin=, age=, sum_insured=)` returns the
printed cells with their source, page, the table's heading and its tax basis;
`age_range()` turns a printed band into years. A premium is shown as printed,
in rupees a year, with "excluding GST" only where the page says so. The table
heading must be shown beside the figure, because it carries the plan, city
tier, deductible and number of adults.

# B5.2 update: tables beyond HDFC ERGO (28 Nov 2026)

Same extractor and checks, now over the 27 Nov crawl as well
(`python scripts/extract_premium_tables.py`; it reads every crawl batch log
for each file's source address). **Supersedes the 16 Nov counts above.**

| | 16 Nov | 28 Nov |
|---|---|---|
| Documents with a table read | 10 (HDFC ERGO) | 19 |
| Tables | 208 | 238 (HDFC ERGO 207, Cholamandalam 17, Tata AIG 6, IFFCO-Tokio 3, Bajaj 2, Generali Central, National, Shriram 1 each) |
| Printed premiums | 17,304 | 19,105 (HDFC ERGO 17,188; others 1,917) |
| Products (UINs) | 11 | 20: HDFC ERGO 10 and BAJHLIP23213V052223, CHOHLIP21299V032021, CHOHLIP21303V022021, CHOHLIP27040V032627, GCIHLIP24025V012324, IFFHLIP19036V011920, NICHLIP26055V012526, SGLHLIP26035V032627, TATHLIP24113V012324, TATHLIP24132V012324 |
| In IRDAI's census | 3 | 6 |
| Priced against the grain | 0 | 0 |

**Two new drop rules** (`bima.parsing.premium_tables.tables_on_page`, two
known-answer tests), found by the against-the-grain check on the new files:
* *Age bands repeat*: two grids printed side by side are read as one with
  their rows interleaved (Chola Classic Health Family Floater pp. 12-13, four
  tables). The same rule now drops HDFC ERGO Equicover p.40 (its 58 rows held
  each single age twice), so HDFC ERGO has 207 tables and 10 products, not 208
  and 11.
* *One sum insured heads several columns*: year 1, 2 and 3 premiums at one
  sum insured (IFFCO-Tokio Critical Illness Benefit micro, p.11) are not a
  sum-insured grid.

**Independent check:** every one of the 1,917 premiums read outside HDFC ERGO
appears as a printed number on its stated page (separate PyMuPDF read). Tax
basis: 9,390 cells "excluding GST" as printed, 9,715 unstated. Two of the new
products are fixed-benefit (IFFCO Critical Illness Benefit) or narrow covers;
the table's heading is kept verbatim, so the advisor must still show it beside
any figure. Tables printed as pictures are still not read (no OCR).

# B5 city-tier prices for the advisor's basket (27 Nov 2026)

**Question.** The basket (`docs/ADVISOR.md` §2) prices each claim at the CGHS
2020 NABH rate times a private-hospital price level the user sets (1×, 2×, 3×
if skipped). Could city-tier prices replace the single national rate?

**On disk (no network):**

| File | What | City tier? |
|---|---|---|
| `data/reference/cghs__New_CGHS_rate_list_2020.csv` | CGHS 2020 list, NABH and non-NABH columns, 1,791 rows | no: one national list (used by the basket) |
| `data/reference/cghs__Rate_List_Delhi_NCR.csv`, `cghs__Rate_list_Delhi_NCR_2014.csv` | CGHS 2014, Delhi NCR (the two are byte-identical) | one city |
| `data/reference/cghs__Bhopal_CGHS_Rate_List_2014.csv` | CGHS 2014, Bhopal | one city (consultation 135 v. Delhi's 150) |
| `data/reference/pmjay__HBP-2.0-Package-master.csv`, `pmjay__National-Master-for-Website_0.csv` | PM-JAY HBP 2.0 national package rates | no: national base rates |
| `data/reference/nss75_cost_per_case.csv` | NSS 75th round (2017-18) Table A16, rupees per hospitalisation case by ailment, rural/urban × public/private | sector only, not city tier |

**Fetch attempt (primary government source, not irdai.gov.in).**
`scripts/b5_fetch_cghs.py discover` read cghs.mohfw.gov.in (Ministry of Health
and Family Welfare): robots.txt answered 404 (no rules), the home page
(124 KB) carries no link to a rate file, and the guessed `faces/rate-list`
page is 404 (3 requests, `data/census/crawl_log_cghs.csv`,
`results/b5_cghs_fetch.json`). Web search shows that the October 2025 revision
(office memorandum dated 03.10.2025, in force from 13.10.2025, separate X, Y
and Z city lists) is published on that site through a rate-list portal that
opens on a login page, and individual city lists are served by a download
handler whose file names are not linked from any page we can read. Logging in
or guessing handler file names is outside the crawl rules, so **nothing was
downloaded**. Copies of the 2025 X/Y/Z lists exist on third-party sites; they
are not primary and were not used.

**Decision recorded.** The advisor keeps the existing approach: CGHS 2020 NABH
× the user's price level. Neither CGHS 2020, PM-JAY HBP 2.0 nor NSS 75 on disk
has a city-tier dimension, so the user's price level is the only place a city
difference enters, and the report's 1×/2×/3× sensitivity covers it. If the
owner downloads the 2025 X/Y/Z lists by hand from the CGHS rate-list portal
(about 10 minutes, into `data/manual/cghs_2025/`), a city-tier column can be
added; the third-party copies' tier rule (Y 10% and Z 20% below X) must then be
checked against the memorandum itself before use.
