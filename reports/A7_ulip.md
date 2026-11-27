# A7: ULIP and endowment true cost (27 Nov 2026)

Branch `lead/a7`. Lead prompt 2.1 item 4 and 2.6 A7; BUILD_PLAN V4 and W5.
Every figure below is reproduced by `python scripts/eval_a7_ulip.py`
(`results/a7_ulip_eval.json`, with provenance) or by the named test.
**Measured** means computed by code; nothing here was **checked by hand**;
**assumed** values are listed as such.

## What the user gets

Paste a benefit illustration's text (or a PDF with a text layer), check the
table that was read, or type the figures into a form. The screen shows, for
each illustrated scenario (4% and 8% gross; "guaranteed" for a non-par
plan): the IRR over the money actually paid and received, the printed net
yield beside it, the charges the illustration lists and what they cost by
maturity, the IRR on surrender after the lock-in, term cover plus an index
fund (with the break-even term premium when no quote is entered), and red
flags each tied to an IRDAI clause, to W5 award evidence, or to a judgement
threshold labelled as such. "This compares cash flows under stated
assumptions. It is not financial advice." is on every response and screen.

Endpoints: `POST /api/ulip/parse`, `/api/ulip/analyse`, `/api/ulip/products`,
`/api/ulip/example` (`src/bima/api/ulip.py`, contract in `web/API_CONTRACT.md`,
fixtures `web/fixtures/ulip_*.json`). Screen:
`web/src/features/ulip/`, nav "ULIP / endowment true cost" (`#ulip`).

## The primary sources (the WIP brought to a tested point)

`src/bima/ulip/source.py` reads three of the owner's IRDAI downloads
(15 Nov 2026; URLs from `data/manual/irdai/SOURCES.txt`, hashes equal to
`MANIFEST.sha256`):

| Document | Ref | Used for |
|---|---|---|
| Master Circular on Life Insurance Products | IRDAI/ACTL/MSTCIR/MISC/89/6/2024, 12 Jun 2024 | 54.7 (4% and 8%; net yield only at 8%), lock-in, free look, 38.1, 36, 84 (UIN) |
| Master Circular on Protection of Policyholders' Interests | IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 Sep 2024 | Schedule B and Annexures 1, 4, 6, 9; suitability, affordability, financial underwriting |
| IRDAI (PPI, Operations and Allied Matters) Regulations, 2024 | F. No. IRDAI/Reg/11/205/2024 | Regulation 5(9), "mis-selling" |

**Checked by code:** all 25 quotes are found word for word on the PDF page
they name (`tests/test_ulip_source.py`, 37 tests, 31 of them need the PDFs via
`BIMA_DATA_ROOT`). **Corrections to the 18 Nov draft:** its retrieval date
(18 Nov; the files were downloaded 15 Nov), its two URLs (shortened forms
that are not the ones the files came from), a missing reference number for
the PPI master circular, and one reworded Part B heading. No quote in the
draft was unsupported.

**Not found in the held sources:** the minimum sum assured (Insurance
Products Regulations 2024, Schedule I clause 3; the Life Products circular
only refers to it). The flag says "not checked" and shows the multiple.

## Real illustrations: none obtained

* **Held PDFs:** a text scan of all 2,525 life PDFs (`data/raw/life_wordings`)
  for 4%/8% with illustration vocabulary found no filled-in illustration;
  documents and CIS say "refer Benefit Illustration".
* **Life product files** (`data/manual/irdai/life_products/*.xlsx`): product
  lists (UIN, name, dates, status), used for the UIN check, not illustrations.
* **Insurers' own pages** (`scripts/fetch_ulip_examples.py`, robots first,
  2 s gap, every request in `data/ulip/fetch_log.csv`): 5 explainer pages
  from one web search; Canara HSBC and Tata AIA answered robots.txt with
  403, Aviva with a firewall page; Bajaj and IndiaFirst fetched, neither has
  a sample illustration in text. Customer illustrations on document-sharing
  sites carry personal details and were not used. Nothing from irdai.gov.in.

So **the demo, the parser tests and the evaluation use synthetic
illustrations** (`bima.ulip.synthetic`; invented charge levels, a yearly fund
model, not Annexure 9's monthly one), labelled `synthetic` in every response
and on screen, including after the text is parsed back.

## Evaluation

| What | Result | n | Method | File |
|---|---|---|---|---|
| IRR against Excel's `IRR()` | **14/14** within 1e-7; max difference 5.7e-13 | 14 cash-flow sets (3 with closed forms, 4 the demo's) | Excel 16.0 over COM; **checked by code, not by hand** | `tests/data/ulip_irr_excel.json` |
| Parser round trip, synthetic | **126/126** illustrations exact [0.97, 1.00] (Wilson); 4,050/4,050 rows | 108 Annexure 1 + 18 Annexure 6, a grid of premium, terms, age, charge level | render to text, parse, compare every field | `results/a7_ulip_eval.json` |
| IRR unchanged by parsing | 126/126 | same | analyse source vs parsed | same |
| Printed net yield ≥ computed IRR | 108/108 synthetic ULIPs; gap 0.01 to 4.53 points, median 0.19 | 108 | relation implied by Annexure 1's definition | same |
| LifeSpec extract | 821 documents, 550 UINs, 528 on IRDAI's list; 506 linked, 185 state the FMC; 389 of 721 give a free look under 30 days | 821 | join by UIN | same |

The parser result shows it reads the layout it was written for; it says
nothing about real insurers' PDFs (Limitations 1). The demo's IRRs (8%:
5.70%, Excel 5.6967%; 4%: 1.77%, Excel 1.7663%) and the alternative's final
value (₹18,04,596; Excel, cell by cell, 18,04,595.75) are pinned in
`tests/test_demo_ulip.py`. One mistake caught by that check: the A7 agent's
first Excel row for the demo put the maturity one year early (6.29% against
5.70%); the code was right and the row was rebuilt.

**Not done: a hand check.** `tests/data/ulip_irr_excel.json` lists the cash
flows; the owner can recompute any of them in a spreadsheet in about 10
minutes. Until then the IRRs are "checked by code (Excel)", not "by hand".

## Red flags (W5) and their support

| Flag | Regulation quoted | W5 award evidence (mis-selling vs other life) | Threshold |
|---|---|---|---|
| Term past a stated age | suitability assessment (PPI MC Ch. II 5.1(ii)) | elderly or retired 14.2% vs 10.4% (1.37×) | judgement, 60 |
| Lock-in near retirement | LP MC Section I item 4; 54.2 | long term or lock-in 35.9% vs 22.3% (1.61×) | judgement, 60 |
| Premium vs income | PPI MC Part A I.5(i); Ch. II 7.6 | income/salary mention 37.0% vs 22.9% (1.62×) | judgement, 10% |
| Cover vs regulatory minimum | LP MC 36 (rule not held: not checked) | 0.1% vs 0.8% (0.06×) | none |
| IRR below term + index fund | none | none | judgement, 1 point |
| Told "guaranteed" | Schedule B cl. 5; Reg 5(9)(b) | 5.7% vs 2.3% (2.48×) | none |
| Sold as a deposit | Reg 5(9)(b) | 43.0% vs 15.4% (2.79×) | none |
| Sold at a bank | none | 3.1% vs 2.3% (1.35×), context only | none |
| Printed net yield above IRR | Annexure 1 net-yield note | none | judgement, 0.5 point |
| UIN against IRDAI's list | LP MC 84 | none | none |
| Free look (LifeSpec) | LP MC Section I 5(a); under 30 days "not checked" | none | none |

W5 shares are from `results/w5_misselling_flags.json` (4,248 mis-selling,
3,202 other life awards; filter precision 50/50, Claude-reviewed); they count
mentions, not findings.

## Reproduce

    BIMA_DATA_ROOT=<data checkout> python -m pytest tests/test_ulip_*.py tests/test_api_ulip.py tests/test_demo_ulip.py
    python scripts/eval_a7_ulip.py
    BIMA_DATA_ROOT=<data checkout> python scripts/build_ulip_lifespec.py
