# W1 — insurer scorecard

Track B, 14 October 2026. Build: `python scripts/build_scorecard.py` →
`results/w1_scorecard.json`; fixture: `python scripts/make_scorecard_fixture.py`.
Code: `src/bima/scorecard/` (names, awards, disclosures),
`src/bima/api/scorecard.py`, `web/src/features/scorecard/`. Registering the
route and the screen is a `NEEDS-A` line in `TASKS.md` (Track A's files).

## What a card shows

One card per insurer (48), **alphabetical, never ranked**, and every
response carries the warning that only disputed claims reach the
Ombudsman. A card has three parts.

1. **Ombudsman awards in our corpus**, by line of business: awards, outcome
   counts, and the share decided for the policyholder with its Wilson
   interval, years covered, and top grounds. 15,308 distinct award texts are
   used, after 3,136 duplicate copies are dropped. 1,250 health awards and
   1,528 life awards could not be matched to an insurer and are counted, not
   guessed.
2. **Figures from the insurer's own published returns**: health line, claim
   counts. Each figure gives its form, period, whether the period is the
   quarter or the year to date, the page, its source URL, and the outcome of
   every printed-total check on the block it came from.
   * **Claims repudiated, as a share of claims settled or repudiated**
     (NL-37). Other closures the form prints (such as "claims closed without
     payment") are shown beside the share with their label as printed, not
     added into it.
   * **Claims paid within a month, as a share of claims paid** (NL-39).
   * **Ombudsman awards for the complainant, as a share of all awards**,
     health complaints (Council for Insurance Ombudsmen annual report
     2023-24, statement H3).
3. **Not available**, with what the source supports:
   * *Insurer-wise claim-rejection reasons*: not collected by IRDAI. Lok
     Sabha Unstarred Question 1146, 24 July 2026: "IRDAI captures data
     relating to the overall repudiation of health insurance claims of
     insurers, and at present does not capture claim repudiation data
     segregated on specific grounds such as "non-medical necessity", or
     "exclusion"." The quote was checked verbatim against the PDF.
   * *Cashless approval time*: not found in the forms read. No official
     statement was found that it is unpublished, and the card says exactly
     that.

## The published figures

| Insurer | Repudiated share (NL-37) | Paid within a month (NL-39) | Ombudsman awards for complainant |
|---|---|---|---|
| Aditya Birla Health | 4.1% (96,675 of 23,80,796), FY25 YTD | 99.9% (22,81,852 of 22,84,121), FY25 YTD | 63.1% (239 of 379) |
| Care Health | *held back* | *held back* | 58.6% (576 of 983) |
| ManipalCigna | 6.3% (30,779 of 4,89,587), FY25, basis not printed | 99.1% (3,90,668 of 3,94,074), **FY24** YTD¹ | 55.2% (132 of 239) |
| National Insurance | 6.1% (1,19,683 of 19,66,592), FY25 YTD; plus 1,02,425 "claims closed during the period" | 77.3% (14,28,566 of 18,46,909), FY25 YTD | 66.2% (687 of 1,038) |
| New India Assurance | 1.6% (1,88,923 of 1,16,85,321), FY25, basis not printed | 71.3% (81,94,803 of 1,14,96,398), FY25 YTD | 54.1% (386 of 713) |
| Niva Bupa | 7.4% (75,892 of 10,18,435), FY25 YTD | >99.9% (9,42,090 of 9,42,543), FY25 YTD | 58.7% (237 of 404) |
| Oriental Insurance | not obtained² | not obtained² | 67.4% (403 of 598) |
| Star Health | *held back* | *held back* | 63.5% (2,029 of 3,195) |
| United India | 4.0% (1,17,565 of 29,44,067), FY25 YTD; plus 15,030 "claims closed without payment" | 96.2% (27,17,939 of 28,26,502), FY25 YTD | 67.2% (233 of 347) |

FY25 means the year to 31 March 2025, and Ombudsman figures are for
FY2023-24. Every figure's block passes all its printed-total checks.

¹ ManipalCigna's FY2024-25 NL-39 page has two blocks that the extractor
labelled with the same period. It cannot tell which is the quarter and which
is the year to date, so neither is used, and the card shows FY2023-24.
² Oriental's disclosure list needs an API token (HTTP 403), and its file host's
robots.txt disallows all agents. Nothing was fetched.

**Read with care.** These are the insurers' own returns. A "repudiated share"
from a public-sector insurer whose book is mostly group and government
schemes is not comparable with a retail health insurer's. Definitions of
"settled" and of other closures differ between insurers: National and United
India print a large separate closure row, and the others print none. The
card shows the components and does not adjust them, and nothing is ranked.

## Extraction and checks (`scripts/extract_disclosures.py`)

A background agent collected the files and wrote the extractor. It was
interrupted mid-edit by the 01:43 shutdown and then reviewed here.

* 31 files, 175 MB, under `data/raw/disclosures/` (gitignored), from each
  insurer's own site. Each file is in `data/manifests/insurer_disclosures.csv`
  with URL, retrieval time, sha256 and what robots.txt said. They cover 8
  insurers × NL-37/39/45 × 2 years, plus 2 Ombudsman annual reports and 3 Lok
  Sabha replies.
* **3,411 values**, each with its page and the raw string read.
* **850 printed-total checks**: 694 pass (including 63 within the rounding of
  lakh figures and 22 that pass once the form's own adjustment row is
  subtracted), 25 fail, 129 cannot be checked (no total printed). The
  failures:
  * 20 are in rupee-amount blocks, 16 of them roll-forwards at the three
    public-sector insurers, where settled amounts are not expected to roll
    forward from amounts claimed;
  * 5 are in count blocks: National 2, New India 2, United India 1. All are
    on lines or periods no card uses.
  Every block a card uses passes all its checks.
* **Independent check:** 2,605 of 2,606 raw strings were found on their
  stated PDF page by a separate text read. The one miss is a value already
  flagged as a merged table cell.
* **Tests** (`tests/test_scorecard_disclosures.py`) recompute from the
  extracted values, not from the extractor's own check records:
  * every NL-37 block on a card rolls forward (opening + reported − settled −
    repudiated − other closures = closing);
  * every NL-39 block's time-to-pay buckets sum to its printed total;
  * every figure on a card passes its checks and names its file.
* Fixed in review:
  * two same-unit blocks on one page given the same period label are now
    marked "ambiguous" and never used;
  * blocks are numbered, so they cannot be confused;
  * three lint errors.
* **Not extracted:** the Ombudsman's 2024-25 annual report has no text layer
  (96 of 98 pages are scanned images) and was not OCR'd, because OCR'd digits
  could not be guaranteed. NL-45 grievances were read but are not on the
  cards, because the form is not split by line of business.

## Every insurer in the census (16 Nov 2026)

`scripts/build_scorecard.py` now reads the B4 census (`data/census/products.csv`)
and gives every insurer in IRDAI's health and life lists a card, with its
product count and how many products have a held document. **61 census
entities have cards** (62 cards in all; the Ombudsman office has none). 47
have Ombudsman awards; **9 have published returns**; the other 52 cards say
"not collected", because the 16 Nov collection rule covers wordings, CIS and
brochures only. Collecting NL-37/39 for the rest needs the owner's OK (asked
in `REPORT_FOR_REVIEW.md`).

The name map (`data/reference/insurer_names.csv`) gained the names IRDAI's
2026 lists use. Renames are merged only where the IRDAI registration number
proves the same company: Bajaj Life (116), Bharti Life (130), Generali
Central Life (133), ICICI Life (105) and IndusInd Nippon Life (121) each carry
the registration of held documents filed under the old name. Bandhan Life
(Aegon, 138) is mapped but marked unverified (no held document). New
entities: Acko Life, Go Digit Life and CreditAccess Life (previously sent to
the general insurer of the same brand, or unmatched), Navi General, DHFL
General, Edelweiss General and Reliance Health (kept separate; successors
noted). 20 awards that were unmatched now match ("Bajaj Life Insurance Co.
Ltd." 11, "ICICI Life Insurance Co." 9).

## Held back for the owner

Care Health's NL forms came from `cms.careinsurance.com` while
`www.careinsurance.com` answered every automated request, robots.txt
included, with HTTP 403. Star Health's came from an unbranded CloudFront host
found by search, because `www.starhealth.in` timed out. Both are allowed
under robots.txt (no rules on the file host), and the documents are
disclosures IRDAI requires insurers to publish. Even so, the source
permission is unclear, so their NL figures are computed but **not shown**
until the owner decides. Their Ombudsman figures come from cioins.co.in and
are shown.

## API contract

`POST /api/scorecard` (GET with `{}` is equivalent). Payload is optional:
`{"sector": "health" | "general" | "life"}`. Any other value returns 400.

```
200 {
  "warning": str,                     # always present
  "rules": [str],
  "order": "alphabetical (no ranking)",
  "sources_available": {"ombudsman_awards": bool, "insurer_disclosures": bool, "v1_clarity": bool},
  "corpus": {"awards_after_text_dedup": int, "duplicates_dropped": int, "unmatched_by_line": {..}},
  "insurers": [{
      "entity": str, "sector": "health"|"general"|"life",
      "successor_note": str, "successor_verified": str,
      "ombudsman_awards": {line: {awards, outcomes, determined, decided_for_policyholder,
                                  share_for_policyholder, wilson_95, years, dated, top_grounds}},
      "published": [{figure, display, value, k, n, ci95, definition, form, period,
                     period_basis, page, block, line, unit, checks, check_status,
                     source_url, file, other_closures?}],
      "held_back"?: [{figure, form, reason}],
      "not_published": {"claim_rejection_reasons": {status, source},
                        "cashless_approval_time": {status, source}},
      "clarity": null | {..}          # V1 clarity, when Track A produces it
  }]
}
503 {"error": "..."}                  # results/w1_scorecard.json missing
```

`display` is formatted on the server, so the screen does no arithmetic. A
share that rounds to 100% or 0% without being exact is shown as ">99.9%" or
"<0.1%".
