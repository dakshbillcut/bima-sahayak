# Build status and corrections to the plan

Written during the Week 1 acquisition sprint. Everything below was verified by
running the code in this repository, not by reading documentation.

---

## 1. The day-one gate: PASSED, and larger than expected

The plan called the Wayback CDX harvest "the single gate on the whole project"
with a ~500-award escalation threshold.

| Result | Count |
|---|---|
| Distinct URLs ever captured on `cioins.co.in` | 766 |
| Distinct PDFs recoverable | 422 |
| Monthly award bundles (`AwardsMonthwise/`) | 273 |
| Book digests (`GIC/`, `LIC/`) via URL probing | 123 unique |
| **Health (mediclaim) awards parsed so far** | **3,338** |

The threshold is cleared by roughly a factor of six on the health line alone.

### Correction: the archive runs to April 2023, not March 2022

The plan states "the latest month anyone could confirm is March 2022". The CDX
index returns bundles through **`AwardsMonthwise/Apr2023/`**. Publication did
continue past the date the plan assumed.

---

## 2. The finding that changes the corpus strategy

**The monthly award bundles are almost entirely life insurance.** Classifying
all 273 by filename:

| Category | Bundles |
|---|---|
| Life — maturity | 78 |
| Life — death claim | 64 |
| Life — mis-selling | 59 |
| Life — miscellaneous | 56 |
| Life — survival benefit (unclassified by first pass) | 13 |
| Motor | 2 |
| **Health** | **1** |

One health PDF in the entire monthly archive. Had the project relied on
`AwardsMonthwise/` for health-claim ground truth, as the plan implies, there
would have been nothing to train or evaluate on.

### The recovery: mediclaim Book digests are URL-derivable

The CDX index had captured exactly two `GIC/` files, one of which was
`GIC/mediclaim/Mediclaim-Book14.pdf`. That filename implies Books 1–13 exist,
and the `LIC/` captures confirmed the convention
`<LINE>/<subdir>/<Stem>-Book<N>.pdf`. Probing that pattern directly against the
live site recovered what the archive never indexed:

| Line | Books found | Note |
|---|---|---|
| `GIC/mediclaim` | 19 (Book2–Book20) | the health corpus |
| `GIC/fire` | 18 | |
| `GIC/miscellaneous` | 18 | |
| `LIC/*` | 68 | life |

Book1 genuinely 404s on every line and Book20 is the ceiling; both were
verified directly rather than assumed. All 123 downloaded live, 85 MB total.

**These are not thin summaries.** They carry the full narrative — facts,
complainant's contention, insurer's reply, hearing, observations and the
operative holding — with rupee amounts, policy numbers and cited clauses.

---

## 3. Corpus as built

**9,833 awards parsed** from 469 bundles spanning 2003–2017.

| Line | Awards |
|---|---|
| Life | 5,930 |
| **Health (mediclaim)** | **3,526** |
| Miscellaneous | 313 |
| Fire | 64 |

| Metric | Value |
|---|---|
| Award date parsed | 8,409 (86%) |
| Outcome determined, health line | 2,403 (68%) |
| States both a billed and an awarded figure (A1 ground truth) | 223 |

Centres are now well represented: Ahmedabad 2,053 · Kochi 1,450 ·
Hyderabad 924 · Kolkata 895 · Chandigarh 790 · Bhubaneswar 737 · Bhopal 640 ·
Delhi 533 · Lucknow 271 · Guwahati 250 · Chennai 236.

Seven bundles failed to parse: four are corrupt files (PyMuPDF cannot open
them at all), two report an invalid page count and one has a cycle in its page
tree. These are almost certainly truncated Wayback captures rather than parser
faults, and re-fetching a different snapshot is the fix.

Note the denial-ground profile inverts between lines. Health is dominated by
pre-existing disease and policy exclusions; life by **non-disclosure (2,381)**
and **policy lapse (410)** — suppression of material fact in death claims.
They are different prediction problems and should not be pooled naively.

Outcome distribution, health line (3,526):

| Outcome | Awards |
|---|---|
| Dismissed (repudiation upheld) | 1,117 |
| Undetermined | 1,123 |
| Allowed | 1,067 |
| Partially allowed | 128 |
| Settled / mediated | 90 |
| Withdrawn | 1 |

The allowed/dismissed split is close to even, which is unusually favourable
for B2: an outcome predictor on a 50/50 base rate is a real task, not a
majority-class exercise.

Denial grounds, multi-label, across the health corpus:

| Ground | Awards |
|---|---|
| Policy exclusion | 920 |
| Pre-existing disease | 862 |
| Non-disclosure | 220 |
| Waiting period | 192 |
| Not medically necessary | 104 |
| Late submission | 85 |
| Room rent / proportionate deduction | 7 |

That last row is worth flagging early. Proportionate deduction is the headline
mechanism the claims engine models, and it is *rare* as an explicit ombudsman
denial ground in the 2004–2014 digests. The mechanism became widespread later,
which is an argument for pushing the corpus toward the 2018–2023 bundles and
toward e-Jagriti, not for assuming the digests will supply A1 supervision.

### Known gaps in the corpus build

- **32% of awards have no determined outcome.** The rules cover the common
  holdings; the residue is long-tail phrasing. This directly caps the B2
  training set, so it is the highest-value parser improvement remaining.
- Centre extraction initially reached only 33 of 3,338 awards (1%), because
  the digests print the centre as a running page header that falls *outside*
  the award block the splitter cuts. Fixed by indexing every header in the
  document and attributing each award to the nearest preceding one:
  **coverage is now 2,830 (85%)**.
- Download complete: **410 of 422 PDFs, 5.5 GB**. The 12 failures are all
  Wayback 404/504. Individual bundles run to 168 MB.

**The most important number in the whole acquisition:** of the 410, only
**4 came from the live site and 163 from Wayback snapshots** (the rest were
already cached from an earlier pass). The archive is substantially gone from
`cioins.co.in`, and without the CDX route most of this corpus would simply
not exist. The plan was right to call this the gate.

---

## 3a. e-Jagriti: open question 3 is answered, without DevTools

The plan lists the `getCaseDetailsBySearchType` POST schema as an open
question to be captured from a browser session. It did not need one. The
endpoint validates its input and **names the field it is missing**, so the
schema was recovered by sending deliberately incomplete bodies and reading the
complaints back (`scripts/discover_ejagriti_schema.py`).

Two field names are the server's own misspellings and must not be "corrected":

```
POST https://e-jagriti.gov.in/services/case/caseFilingService/v2/getCaseDetailsBySearchType
{
  "commissionId": 11070000,   "dateRequestType": 2,
  "fromDate": "2025-01-01",   "toDate": "2025-12-31",
  "judgeId": "",              "orderType": 1,
  "page": 0,                  "size": 30,
  "serchType": 3,             <- NOT searchType
  "serchTypeValue": "STAR HEALTH"   <- NOT searchValue
}
```

Sending the correctly spelled `searchType` returns
`400 Search type cannot be blank or empty`. That is the tell that recovered
the schema.

Confirmed working, unauthenticated:

- `GET /services/report/report/getStateCommissionAndCircuitBench` — **54**
  state commissions and circuit benches, with ids.
- `serchType=2` complainant, `serchType=3` respondent, `serchType=4`
  complainant advocate all return rows. **`serchType=3` is the one that
  matters**: it finds cases filed *against* a named insurer.
- `serchType=6` (industry type) returns 500 and `serchType=7` (judge) returns
  400 for these inputs; neither is needed.

Discovery run: **58 of 175 probes returned rows** across five state
commissions, and `rows=30` is the page-size cap rather than the true count, so
the volume behind pagination is substantial. Totals by search type (all
capped): respondent 434, complainant 431, complainant advocate 150,
respondent advocate 103.

A result row carries **24 fields**, which answers the rest of open question 3:

```
caseNumber            caseFilingDate        caseStageName
complainantName       respondentName        <- the insurer
complainantAdvocateName                     respondentAdvocateName
dateOfHearing         dateOfDisposal        orderDate
judgemtmentDate       judgemtmentDocumentPath    judgemtmentDocumentBytea
orderDocumentPath     orderDocumentBytea    judgmentOrderDocumentBase64
documentBase64        dailyOrderStatus      orderAvailabilityStatusId
filingReferenceNumber additionalComplainant additionalRespondant
additionalComplainantList                   additionalRespondantList
```

Note `judgemtmentDate` and `judgemtmentDocumentPath` — the server's spelling
again, and a third variant `judgmentOrderDocumentBase64` alongside them.

**The judgment PDF arrives inline, base64-encoded in `documentBase64`, in the
search response itself.** There is no separate download endpoint to find, and
no second request per case.

**And the PDFs are text-based**, 1,032–1,946 characters per page across the
sampled cases (`scripts/check_ejagriti_pdfs.py`). **No OCR stage is needed for
e-Jagriti either.** The concern that older Indian court PDFs are often scanned
was worth checking and does not apply here.

Sampled Delhi State Commission judgments, searched by respondent:

```
SC/7/A/103/2024   7 pg   MR. ASHUTOSH SRIVASTAVA VS. HDFC STANDARD LIFE INSU...
SC/7/A/104/2023  12 pg   MR. SHASHANK ANIL SINGH VS. STAR HEALTH AND ALLIED...
                         ALLOWED          D.O.D.: 15.05.2025
SC/7/A/10/50      2 pg   SMT. SHOBHA RANI vs NATIONAL INSURANCE...
```

The outcome is printed in the document header ("ALLOWED"), and the date of
disposal is in the body, so the outcome label for B2 should be far cleaner
here than the 68% the ombudsman digests yield.

This is a live, current, national source running from January 2025, and it
covers the modern proportionate-deduction disputes that the 2004–2014
ombudsman digests barely contain. It should be treated as a primary corpus,
not the fallback the plan positions it as.

---

## 3c. A2 has a baseline, and a correction to the architecture

The CIS parser was run over all 77 health CIS
(`scripts/test_cis_extraction.py`). Two results.

### The regex/layout baseline fills 18% of PolicySpec

| Product-rule field | Fill rate |
|---|---|
| `co_pay` | 48% |
| `room_rent.normal_room` | 21% |
| `room_rent.icu` | 17% |
| `day_care_covered` | 19% |
| `room_rent.proportionate_deduction_applies` | 14% |
| `post_hospitalisation_days` | 10% |
| `ayush_covered` | 10% |
| `pre_hospitalisation_days` | 4% |
| **mean rule completeness** | **18%** |

`pdfplumber` recovers tables from **100%** of the documents, so this is not a
table-extraction failure — it is a *label and value* matching failure. The
mandated CIS template is followed loosely enough that row labels and value
formats vary widely between insurers.

18% is a weak baseline, which is good news for the paper: the A2 ladder has
real headroom to demonstrate, and the framing "the hard problem is document
understanding, not reasoning" now has a number behind it.

### The CIS does not contain the sum insured

Across the 77 documents, the sum-insured row most often reads:

```
12x  "Kindly refer to Your Policy schedule"
 3x  "(Strike Out which is not applicable) Individual Sum Insured (SI): Rs. ___"
 2x  "Kindly refer to Your Certificate of Insurance"
 2x  "<<Sum Insured Amount>> As per Sum Insured mentioned in Policy Schedule."
```

**A CIS is a product template, not a policy document.** It states the *rules*
(room cap as a percentage of SI, co-pay percentage, waiting periods,
exclusions) and defers every *per-customer value* to the policy schedule.

This corrects the plan, which lists sum insured and deductibles among what the
CIS supplies. A PolicySpec needs **two** documents:

| Document | Supplies |
|---|---|
| CIS / wording | the rules |
| **Policy Schedule / Certificate of Insurance** | sum insured, period, members |

The schedule is a third document type the plan does not mention, and it is
also the document a real claimant actually holds. Only **13%** of CIS-derived
specs carry enough to execute a claim.

`PolicySpec` now separates `rule_completeness` (what an extractor is scored
on) from `instance_completeness` and `is_executable`, so a CIS is no longer
penalised for lacking values it structurally cannot contain.

Also recovered: **65 distinct UINs from document content**, against 2 from
URLs — more evidence that filename-level signals are the wrong layer.

---

## 4. Verified environment facts

- **PDFs are text-based.** 1,300–3,200 characters per page across every
  sampled bundle. **No OCR stage is needed** for the legal corpus, as the plan
  hoped.
- **GPU: NVIDIA RTX A4000, 16 GB, compute capability 8.6 (Ampere).** Enough
  for LoRA on Qwen2.5-VL-7B at r=8/α=16 with the vision encoder frozen, which
  is the plan's configuration. Tight but workable; full fine-tuning is not an
  option. `torch 2.14.0+cu126`, CUDA confirmed available.
  Note: `pip install torch` from the CUDA index is **not** enough if a CPU
  build is already present — pip treats the requirement as satisfied and
  silently leaves you on CPU. Use `--force-reinstall --no-deps`.
- **Python 3.11 at `C:\Users\dc163\.conda\envs\bima`.** The Windows Store
  Python 3.11/3.13 installs on this machine are unusable (`Access is denied`).
- **Anaconda's OpenSSL DLLs must be on `PATH`.** Without `Library\bin`, `ssl`
  fails to import and every HTTPS call raises `unknown url type: https`. This
  presented as a network outage and cost real time; `activate.ps1` fixes it.
- **`conda`'s package repo is unreachable** from this network, but **PyPI
  works**. Use pip, not conda, for everything after environment creation.

---

## 5. Insurer document sources, probed

`scripts/probe_insurers.py` results, 15 insurers:

| Insurer | Status |
|---|---|
| **Tata AIG** | `tataaig.com/downloads` — **812 PDFs, 77 CIS, 189 wordings on one page** |
| United India | 55 PDFs from the homepage |
| New India | 39 PDFs, 11 CIS |
| SBI General, Reliance, HDFC ERGO, Bajaj Allianz, Niva Bupa, Aditya Birla, National | 5–16 PDFs each, need a shallow crawl |
| **Care Health, ICICI Lombard** | WAF returns **403** to non-browser clients |
| **Star Health** | **times out** on plain fetch |
| Manipal Cigna, Oriental | probed paths 404 / JS-rendered |

The crawl produced **3,497 PDFs across 11 insurers: 269 CIS and 419 policy
wordings.**

### Two silent classification bugs, same root cause

Both were `\b` word boundaries defeated by word characters, and both failed
without any error:

1. **`\bcis\b` never matched `Arogya-Sanjeevani_CIS.pdf`.** An underscore is a
   word character, so the boundary never held. The `_CIS.pdf` convention is
   ubiquitous. Fixing it took the haul from 97 CIS to **269**, and wordings
   from 228 to **419**.
2. **`%20UIIHLIP23214V012223`** — the `0` of the percent-encoding is a word
   character, so the UIN pattern matched nothing across all 3,497 documents.
   URLs are now percent-decoded before matching.

Both now have regression tests in `tests/test_insurer_crawler.py`.

### Filename-based health detection is biased, and measurably so

The 269 CIS were downloaded and classified by **reading them**
(`scripts/fetch_and_classify_cis.py`) rather than by filename:

| Verdict from content | Count |
|---|---|
| **Health** | **77** |
| Not health (motor, travel, marine, burglary) | 118 |
| Uncertain | 56 |

**The filename heuristic missed 41 of the 77 — 53% of them.** The miss is not
random. Public-sector insurers name products by acronym, so the entire
National Insurance health catalogue was invisible: `ASP-N` (Arogya Sanjeevani
Policy), `NMPP`, `NYIMP`, `NPMPP`, `NSCMP`, `UHIP`, `DSPN`. United India went
from 1 health CIS by filename to **22** by content.

That is exactly the wrong half to lose — New India, United India, National and
Oriental write a large share of India's health cover. Any pipeline stage that
filters on filenames will inherit the same bias.

Health CIS by insurer: United India 22, Tata AIG 21, Bajaj Allianz 17,
National 14, Aditya Birla 3.

**All 251 downloaded CIS carry a text layer. No OCR needed here either.**
77 health CIS comfortably exceeds the plan's 20–30 gold PolicySpec target.

The four blocked insurers still need a real browser session — flagged below.

---

## 6. What is built and tested

| Component | State | Tests |
|---|---|---|
| Wayback CDX harvester, domain sweep, Book prober | working | — |
| Resumable downloader, live→Wayback fallback, content-addressed | working | — |
| Award parser: splitter, header fields, outcome, grounds, amounts | 68% outcome coverage | 37 |
| Deterministic claims engine | complete | 24 |
| CIS parser (A2 regex/layout baseline) | 18% rule completeness | 35 |
| Insurer crawler + content-based CIS classification | working | 22 |
| IRDAI Excl01–Excl18 · non-payable 145/145 (67/37/23/18) | complete | 22 |
| e-Jagriti client, schema and document route | working | — |
| `PolicySpec` + `Sourced[T]` provenance schema | complete | — |
| Hospital bill schema (DocILE KILE/LIR-compatible) | **never seen a real bill** | — |
| **Total** | | **140 passing** |

### Bugs worth recording, because all four failed silently

1. **Catastrophic regex backtracking.** The trailing-noise stripper was one
   alternation under a `+` whose branches overlapped on whitespace. On real
   input it did not fail, it *hung*. Now a loop of individually anchored
   patterns, with a timing regression test.
2. **Amount role assignment by rule order.** Awards state the billed amount,
   the sum insured and the awarded amount within a sentence or two of each
   other, so a fixed-priority scan over a wide window labelled everything
   "billed". Now assigned by proximity to the nearest cue: A1-usable awards
   went from 79 to 167.
3. **`\b` defeated by percent-encoding.** `%20UIIHLIP23214V012223` — the `0`
   of `%20` is a word character, so the UIN pattern matched nothing across
   3,497 documents. URLs are now decoded before matching: 2 UINs → 65.
4. **`\b` defeated by underscores.** `\bcis\b` never matched
   `Arogya-Sanjeevani_CIS.pdf`, an extremely common convention. CIS haul
   97 → 269, wordings 228 → 419.

Bugs 3 and 4 are the same mistake twice, which is why both now have explicit
regression tests: `\b` is the wrong tool whenever the neighbouring character
might be `_` or a digit, and filenames and URLs are full of both.

Two further mislabels caught before they could mislead:

- `classify()` computed the filename then matched the whole URL, so a brochure
  under `/policy-wordings/` was filed as a wording.
- Machine-extracted specs were being written to `data/gold/`, which is
  reserved for hand-verified ground truth. Moved to `data/processed/`; letting
  a baseline's own predictions sit in the answer-key directory is how a
  benchmark quietly becomes circular.

---

## 7. Open items

**Needs a decision or an action from you:**

1. **Hospital bills.** Zero collected. The plan calls this the long pole and it
   has not started. Nothing in the repository can substitute for it.
2. **Blocked insurers.** Star Health, Care Health and ICICI Lombard need a
   browser session. Playwright is not installed; say the word and it goes in.
3. **DocILE access request** — the form takes days. Not yet submitted.
4. **Licence clearing.** No affirmative licence on CIO, GI Council or any
   insurer site. Needed before the corpus can be released.

**Queued, no decision needed:**

5. Bulk e-Jagriti harvest across all 54 commissions. The client, the schema
   and the document route are all confirmed working.
6. PMJAY HBP 2022 (1,949 rows) and CGHS (~2,584 rows) table extraction.
7. Push award outcome coverage above 68%. 1,074 awards still undetermined.
8. Build gold PolicySpecs by hand from the 77 health CIS, to score the A2
   ladder against. The parser now runs over all of them; what is missing is
   the human-verified ground truth.
9. Raise the A2 baseline above 18% by widening CIS row-label matching. Tables
   extract from 100% of documents, so the headroom is entirely in label and
   value matching, not in layout.
10. The hospital bill schema and Label Studio config exist but have never seen
    a real bill, so they are unvalidated by construction.

**Newly identified, needs a decision:**

11. **Policy schedules / certificates of insurance.** A document type the plan
    does not mention, and without it no PolicySpec is executable — only 13% of
    CIS-derived specs currently are. Insurers do not publish these; they are
    issued per customer. They will have to come from the same personal-network
    route as the hospital bills, and ideally from the *same* people, since a
    bill and its matching schedule together are what makes an end-to-end
    evaluation case.
