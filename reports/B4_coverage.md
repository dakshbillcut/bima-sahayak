# B4: market coverage against IRDAI's product lists

Track B, 16 Nov 2026. Built by `scripts/build_census.py` → `results/b4_census.json`,
`data/census/products.csv`; this page by `scripts/report_b4_coverage.py`.
The census comes from the owner's hand downloads from irdai.gov.in (15 Nov 2026,
`data/manual/irdai/SOURCES.txt`, all 44 files hashed in `MANIFEST.sha256`).

## Read this first

* **The health census stops at FY2022-23.** IRDAI's health product list covers
  FY2013-14 to FY2022-23 (the use-and-file era began after) and its "Include
  Archives" filter returns nothing, so withdrawn health products are not marked.
  Most health documents we hold are 2023–2026 filings whose UINs are not in the
  list, so **health coverage measured against this census is a floor**.
* **The life census is current** (27 workbooks, approvals up to 2025) and marks
  withdrawn products with a closing date.
* Coverage is a count over the whole list, not a sample. The intervals are
  Wilson intervals, given as asked; they treat products as exchangeable and are
  indicative only.
* "Held, by UIN" means a document we hold prints one of the product's UINs.
  "Held, by UIN or name" adds health products whose normalised name equals a
  parsed spec's name at the same insurer (exact only; looser candidates are
  listed in the JSON, not counted).

## The census

| | Health | Life |
|---|---|---|
| UIN rows | 1,820 | 7,196 |
| Distinct UINs | 1,784 | 7,171 |
| Products (health: insurer + normalised name; life: UIN without version) | 1,342 | 3,617 |
| Insurers (health: merged UIN codes; life: registration numbers) | 30 | 27 |
| Active products | not given by IRDAI | 1,224 |

Health rows by class (from the UIN's four letters where it has them, 1,097 rows; from the list's type and the name for old-format UINs, 721 rows): retail individual health 964, group health 360, personal accident 263, travel 162, add on 29, micro group 19, csc 13, micro individual 10.

Life rows by class: non linked 4,462, linked 1,725, rider 943, group 40, letter Y 26 (letter Y is not explained in the workbooks; kept apart).

## What we hold, joined to the census

* 4,398 held PDFs read (3,434 documents in the 16 Nov held inventory, plus the 27 Nov crawl); 1,730 distinct UINs read from their first three and last two pages, file names and URLs, and the parsed specs (held folders plus the 16 and 27 Nov polite crawls in `b4_crawl`).
* 1,485 of those UINs are in the census; 245 are not (mostly health filings after FY2022-23, below).
* Life: 1,407 UINs read, 1,363 in the census, covering 923 products.

## Coverage

| Segment | Products | Held, by UIN | Held, by UIN or name [95%] | UINs | UINs held |
|---|---|---|---|---|---|
| **Health, retail individual** (headline) | 691 | 68 (9.8%) | 87 (12.6%) [10.3, 15.3] | 964 | 71 |
| Health, retail individual, classed from the UIN only (HLIP) | 436 | 63 (14.4%) | 79 (18.1%) [14.8, 22.0] | 555 | 65 |
| Health, group | 269 | 24 (8.9%) | 29 (10.8%) [7.6, 15.0] | 360 | 26 |
| Health, everything in the list (incl. PA, travel, micro, add-ons) | 1,342 | 120 (8.9%) | 144 (10.7%) [9.2, 12.5] | 1,820 | 125 |
| **Life, individual, active** (headline) | 971 | 294 (30.3%) | 294 (30.3%) [27.5, 33.2] | 988 | 296 |
| Life, individual, all (incl. withdrawn) | 2,999 | 760 (25.3%) | 760 (25.3%) [23.8, 26.9] | 6,187 | 1,191 |
| Life, riders | 575 | 143 (24.9%) | 143 (24.9%) [21.5, 28.6] | 943 | 163 |
| Life, everything | 3,617 | 914 (25.3%) | 914 (25.3%) [23.9, 26.7] | 7,196 | 1,369 |

The denominator changes the headline: retail individual health is 12.6% of products, and active individual life 30.3%.

## By insurer

| Line | Insurer | Products | Held (UIN or name) | Segment | Segment held |
|---|---|---|---|---|---|
| health | HDFC ERGO General Insurance Co.Ltd. | 129 | 18 (14.0%) | retail individual 62 | 13 |
| health | Star Health and Allied Insurance Company Limited | 97 | 41 (42.3%) | retail individual 61 | 22 |
| health | ICICI Lombard GI Co. Ltd. | 86 | 0 (0.0%) | retail individual 39 | 0 |
| health | Royal Sundaram Alliance Insurance Company Limite | 82 | 0 (0.0%) | retail individual 55 | 0 |
| health | Bajaj Allianz General Insurance Co. Ltd | 80 | 6 (7.5%) | retail individual 46 | 4 |
| health | Tata AIG General Insurance Co. Ltd. | 70 | 10 (14.3%) | retail individual 29 | 8 |
| health | Cholamandalam MS General Insurance Co. Ltd. | 67 | 2 (3.0%) | retail individual 28 | 2 |
| health | United India Insurance Company Ltd | 62 | 0 (0.0%) | retail individual 30 | 0 |
| health | Future Generali India Insurance Co | 57 | 0 (0.0%) | retail individual 25 | 0 |
| health | The New India Assurance Company Limited | 54 | 1 (1.9%) | retail individual 28 | 0 |
| health | The Oriental Insurance Co. Ltd. | 48 | 0 (0.0%) | retail individual 32 | 0 |
| health | National Insurance Co. Ltd. | 45 | 3 (6.7%) | retail individual 25 | 3 |
| health | Niva Bupa Health Insurance co ltd | 43 | 12 (27.9%) | retail individual 24 | 10 |
| health | Universal Sompo General Insurance Co. Ltd. | 42 | 0 (0.0%) | retail individual 28 | 0 |
| health | IFFCO TOKIO General Insurance Co. Ltd. | 41 | 6 (14.6%) | retail individual 24 | 1 |
| health | Navi General Insurance Ltd. | 35 | 0 (0.0%) | retail individual 19 | 0 |
| health | Reliance General Insurance Co. Ltd | 35 | 0 (0.0%) | retail individual 21 | 0 |
| health | SBI General Insurance Co. Ltd. | 35 | 0 (0.0%) | retail individual 15 | 0 |
| health | Care Health Insurance Ltd. | 34 | 18 (52.9%) | retail individual 19 | 13 |
| health | Liberty General Insurance Ltd. | 30 | 0 (0.0%) | retail individual 12 | 0 |
| health | Manipal Cigna Health Insurance Company Limited | 29 | 7 (24.1%) | retail individual 18 | 1 |
| health | Aditya Birla Health Insurance Co. Ltd. | 22 | 6 (27.3%) | retail individual 10 | 5 |
| health | Kotak Mahindra General Insurance Co. Ltd. | 22 | 0 (0.0%) | retail individual 7 | 0 |
| health | Shriram General Insurance Co. Ltd. | 20 | 0 (0.0%) | retail individual 7 | 0 |
| health | Go Digit General Insurance Ltd. | 18 | 10 (55.6%) | retail individual 5 | 2 |
| health | Edelweiss General Insurance Co. Ltd. | 18 | 0 (0.0%) | retail individual 7 | 0 |
| health | Magma HDI General Insurance Co. Ltd | 16 | 3 (18.8%) | retail individual 7 | 3 |
| health | Acko General Insurance Co. Ltd. | 12 | 0 (0.0%) | retail individual 3 | 0 |
| health | Raheja QBE General Insurance Co. Ltd. | 12 | 0 (0.0%) | retail individual 5 | 0 |
| health | Kotak Mahindra Life Insurance Co. Ltd. | 1 | 1 (100.0%) | retail individual 0 | 0 |
| life | Life Insurance Corporation of India | 304 | 62 (20.4%) | individual, active 60 | 29 |
| life | Bajaj Life Insurance Limited | 250 | 52 (20.8%) | individual, active 57 | 16 |
| life | ICICI Life Insurance Company Limited | 232 | 53 (22.8%) | individual, active 46 | 10 |
| life | TATA AIA Life Insurance Company Limited | 216 | 42 (19.4%) | individual, active 48 | 17 |
| life | HDFC Life Insurance Company Limited | 215 | 0 (0.0%) | individual, active 66 | 0 |
| life | Aditya Birla SunLife Insurance Company Limited | 180 | 58 (32.2%) | individual, active 65 | 27 |
| life | IndusInd Nippon Life Insurance Company Limited | 173 | 86 (49.7%) | individual, active 43 | 41 |
| life | Aviva Life Insurance Company India Limited | 173 | 54 (31.2%) | individual, active 29 | 23 |
| life | SBI Life Insurance Company Limited | 171 | 37 (21.6%) | individual, active 34 | 2 |
| life | Kotak Mahindra Life Insurance Company Limited | 168 | 56 (33.3%) | individual, active 58 | 30 |
| life | Axis Max Life Insurance Limited | 161 | 57 (35.4%) | individual, active 34 | 13 |
| life | PNB MetLife India Insurance Company Limited | 155 | 24 (15.5%) | individual, active 37 | 7 |
| life | Bharti Life Ins Co Ltd | 122 | 50 (41.0%) | individual, active 43 | 28 |
| life | Exide Life Insurance Co. Ltd. | 119 | 0 (0.0%) | individual, active 30 | 0 |
| life | Generali Central Life Insurance Company Limited | 116 | 46 (39.7%) | individual, active 18 | 1 |
| life | Shriram Life Insurance Company Limited | 109 | 28 (25.7%) | individual, active 33 | 7 |
| life | Bandhan Life Insurance Limited | 105 | 0 (0.0%) | individual, active 23 | 0 |
| life | Ageas Federal Life Insurance Company Limited | 102 | 3 (2.9%) | individual, active 30 | 0 |
| life | Star Union Dai-Ichi Life Insurance Company Limit | 101 | 25 (24.8%) | individual, active 42 | 4 |
| life | Pramerica Life Insurance Company Limited | 100 | 87 (87.0%) | individual, active 38 | 17 |
| life | Edelweiss Life Insurance Company Limited | 98 | 10 (10.2%) | individual, active 35 | 9 |
| life | Canara HSBC Life Insurance Company Limited | 88 | 78 (88.6%) | individual, active 26 | 10 |
| life | IndiaFirst Life Insurance Company Limited | 84 | 2 (2.4%) | individual, active 37 | 0 |
| life | Sahara India Life Insurance Company Limited | 40 | 4 (10.0%) | individual, active 12 | 3 |
| life | CreditAccess Life Insurance Limited | 16 | 0 (0.0%) | individual, active 14 | 0 |
| life | Acko Life Insurance Limited | 10 | 0 (0.0%) | individual, active 5 | 0 |
| life | Go Digit Life Insurance Limited. | 9 | 0 (0.0%) | individual, active 8 | 0 |

## Health documents we hold that the census cannot count

197 held health UINs are not in IRDAI's list. By the filing year in the UIN (last four digits):

| Insurer | UINs | Filed in | Products named (parsed specs) |
|---|---|---|---|
| bajaj_general | 36 | FY20-21, FY22-23, FY23-24, FY24-25, FY25-26, FY26-27 | — |
| care_health | 29 | FY22-23, FY23-24, FY24-25, FY25-26, FY26-27 | Care; Care Advanced; Care Advantage; Care Classic; Care Freedom; Care Heart; Care Opd; Care Saksham; Care Supreme; Extra Care; Group Care; Group Care 360˚; Group Global Care; Group Secure; Protect Plus; Secure; Supreme Enhance; Surrogacy Oocyte Care; Ultimate Care; Ultimate Joy |
| go_digit | 25 | FY17-18, FY22-23, FY23-24, FY24-25, FY25-26, FY26-27 | — |
| star_health | 23 | FY19-20, FY20-21, FY22-23, FY23-24, FY25-26, FY26-27 | Arogya Sanjeevani Insurance; Diabetes Safe Insurance; FHO Accident Care; Family Health Optima Insurance Plan; Gorup Top Up; Medi Classic Insurance Individual; Senior Citizens Red Carpet; Smart Health Pro; Special Care Gold; Star Comprehensive Insurance; Star Extra Protect Add On Cover; Star Flexi; Star Group OPD Care; Star Health Assure Insurance; Star Special Care Platinum; Star Women Care Insurance; Super Star; Young Star Extra Protect Add On Cover V2; Young Star Insurance |
| niva_bupa | 12 | FY20-21, FY22-23, FY23-24, FY24-25, FY25-26, FY26-27 | Aspire; Health Companion; Heart Beat; RISE; ReAssure; ReAssure 2.0; ReAssure 3.0; Senior First |
| tata_aig | 12 | FY22-23, FY23-24, FY24-25, FY25-26, FY26-27 | — |
| magma | 11 | FY14-15, FY20-21, FY22-23, FY23-24, FY24-25, FY26-27 | — |
| hdfc_ergo | 10 | FY22-23, FY23-24, FY24-25, FY25-26 | — |
| manipal_cigna | 9 | FY19-20, FY24-25, FY26-27 | — |
| national | 7 | FY22-23, FY23-24, FY24-25, FY25-26 | — |
| aditya_birla_health | 5 | FY21-22, FY22-23, FY23-24, FY26-27 | Activ Fit (Young Adult Product); Activ Health; Activ One MAX; Activ One NXT; Activ One VIP; Activ One VIP Plus; Activ One VYTL; Group Activ Health |
| cholamandalam | 5 | FY19-20, FY21-22, FY25-26, FY26-27 | — |
| iffco_tokio | 5 | FY18-19, FY24-25 | — |
| united_india | 3 | FY24-25, FY25-26 | — |
| code_GCI | 2 | FY19-20, FY23-24 | — |
| oriental | 2 | FY23-24, FY25-26 | OSSSP; Oriental ART & Surrogacy Policy |
| shriram_general | 1 | FY26-27 | — |

These are the post-FY2022-23 products already collected from insurers' own sites.

## Gaps and their reasons

* **Crawl of insurers' own sites (16 Nov 2026, `results/b4_crawl.json`, every URL in
  `data/census/crawl_log.csv`):** HDFC ERGO collected; LIC answered HTTP 503 after 24
  documents (all withdrawn plans, so LIC's active individual segment is still 0 held);
  HDFC Life and ICICI Lombard answer robots.txt with a firewall page, so nothing was
  fetched from them. Blocked sites are reported, not retried.
* **Second crawl (27 Nov 2026, lead stream B4; `results/b4_crawl_{a,b,c}.json`, every
  URL in `data/census/crawl_log_{a,b,c}.csv`):** 22 insurers' own sites, health documents
  only at general insurers; 889 documents saved. LIC answered this time (150
  documents); HDFC Life and ICICI Lombard again answered robots.txt with HTTP 403;
  IndusInd General (Reliance General) answered three 503s and was stopped; Acko's,
  Zuno's and Go Digit's document hosts refuse robots.txt. Details: `reports/B4_collection_nov.md`.
* Reasons per request (robots-disallowed, firewall, HTTP status) are in the crawl logs.

## Not done yet

* Insurers that block the crawler (HDFC Life, ICICI Lombard, Care, Star, Royal Sundaram,
  Liberty, Zurich Kotak, IndusInd General): hand downloads only.
* Checking `bima` against the 2024 Health master circular and the Standardisation
  circular (standard exclusion codes, standard products).
* `LifeSpec` and its parser.
