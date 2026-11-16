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
