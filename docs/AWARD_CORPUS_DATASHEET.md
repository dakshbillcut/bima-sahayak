# Datasheet: Indian Insurance Ombudsman awards corpus (Bima Sahayak)

Prepared 11 November 2026 for the release decided by the owner (November plan,
decision N3). The structure follows Gebru et al., *Datasheets for Datasets*.
Every count is computed by `scripts/b1_facts/counts.py` from the released
files; see "Track B answers for the record" (Q3, Q10) in `REPORT_FOR_REVIEW.md`.

## Motivation

* **Why it exists.** To study how Indian health and life insurance disputes are decided by the Insurance Ombudsman:
  * which denial grounds are disputed;
  * how often the policyholder wins;
  * whether models can read policy clauses against award reasoning.

  It underpins the Bima Sahayak research prototype (claim audit, appeal letters, a policy-terms risk model).
* **Who made it.** The Bima Sahayak project (student research, Shiv Nadar University). Parsing and curation were done by the project's code and agents. Owner: the project owner; academic supervisor: a Shiv Nadar University professor, whose permission to release the corpus the owner confirmed on 26 Nov 2026 (the project's `docs/PERMISSIONS.md`).
* **Funding.** None external.

## Composition

**What an instance is.** One Ombudsman award (a decision on one complaint), parsed from an award book or a monthly award release published by the Council for Insurance Ombudsmen.

**Fields:**
* `award_id`, source PDF and start page;
* case and award numbers, centre;
* complainant name as printed;
* insurer (raw and normalised), line of business;
* award date and year, policy number, sum insured;
* outcome and the evidence for it;
* denial grounds (regex), clauses cited, amounts and their roles;
* sections found, parse warnings, full text.

**Two files, released together** (with a `corpus` field in the combined release):

| File | Content years | Rows | Distinct ids | Source PDFs |
|---|---|---|---|---|
| `awards.jsonl` | 2003–2017 (award books) | 6,767 | 6,767 | 120 |
| `awards_recent.jsonl` | 2018–2023 (monthly releases) | 8,538 | 8,538 | 195 |
| **Combined** | | **15,305** | **15,304** (one id in both files) | 315 |

**By line** (main / recent):
* health 3,141 / 113;
* life 3,261 / 8,180;
* other 365 (fire 57, miscellaneous 308) / 245 (miscellaneous 200, motor 40, unknown 5).

**By outcome:**

| Outcome | Main | Recent |
|---|---|---|
| dismissed | 2,375 | 2,614 |
| allowed | 1,748 | 1,254 |
| partly allowed | 455 | 254 |
| settled | 137 | 88 |
| withdrawn | 1 | 0 |
| **unknown** | 2,051 | 4,328 |

Outcome is known for 69.7% of the main file and 49.3% of the recent file. Health with a known outcome: 2,436.

**By year:**
* main: 2003 82, 2004 114, 2005 302, 2006 676, 2007 873, 2008 494, 2009 614, 2010 481, 2011 263, 2012 450, 2013 641, 2014 336, 2015 323, 2016 106, 2017 4, **undated 1,007**;
* recent: 2015–2018 53, 2019 1,656, 2020 494, 2021 772, 2022 488, 2023 43, **undated 5,031**.

Two records carry impossible years ("0234", "7022"; date-parse errors).

**It is not a sample; it is everything parsed** from the PDFs obtained. Coverage of all awards ever issued is unknown: months and books missing from the Council's site and the Internet Archive are missing here.

**Labels are not human.** Outcome and denial grounds come from rules (`src/bima/parsing/award_parser.py`), not annotators:
* outcome is read from a printed verdict field, else from the last 2,500 characters;
* grounds are regex matches over the whole award, so a ground is *mentioned*, not necessarily *relied on*.

**Known errors:**
* **208 records over 50,000 characters are several awards that failed to split** (main: health 23, life 65, other 2; recent: health 3, life 109, other 6). The largest is 1,164,011 characters. All 113 recent health "awards" come from one such PDF.
* Line of business comes from the PDF filename, not the text.
* One 2019 record sits in the 2003–2017 file (`4271dd1b0aa991b3`).
* Insurer normalisation is incomplete for private life insurers.
* Whether today's parser reproduces every stored label exactly was **not verified** (see Maintenance).

**Duplicates.** The released files are deduplicated (`scripts/dedupe_awards.py`, 14 Oct 2026):
* 2,629 repeated rows removed (life 2,622, other 7);
* 510 same-text-under-another-id rows removed (**health 384**, life 116, other 10).

The map of every dropped id is released as `award_duplicates.jsonl`.

**Personal data. The corpus contains it, unredacted, by the owner's decision (N3), except that ID-shaped numbers are masked (below).**
* Complainant names appear in 12,791 records; an honorific plus a name in about 12,300; policy numbers in 5,472.
* Other contact data, published as it is by the owner's decision (28 Nov 2026), counted on the release file on 27 Nov 2026 as records with at least one match of the project redactor's own patterns (`bima.privacy.redact`; pattern matches, not checked by hand, and they over-match):
  * phone numbers 2,386;
  * an address block 5,838;
  * email addresses 392.
* **ID-shaped numbers are masked in this release** (28 Nov 2026; Aadhaar numbers must not be displayed publicly). With the same patterns:
  * every 12-digit group written 4-4-4 (the shape of an Aadhaar number) is replaced by `[AADHAAR-SHAPED NUMBER REMOVED]`: **37 occurrences in 24 records**. The 158 groups that are the tail of a complaint or award number (after `-`, `/`, a dash, or `L- `) are kept. Of the 37, read one by one (agent-read, not by a person): 2 are labelled Aadhaar numbers, 10 are parts of credit-card numbers, 20 are policy numbers or parts of them (one is the whole `policy_no` field), 1 is a toll-free number, 2 are cells of a numeric table and 2 are parts of complaint-number lists. None is a date or an amount;
  * every PAN-shaped string (five letters, four digits, a letter) is replaced by `[PAN-SHAPED STRING REMOVED]`: **8 occurrences in 7 records** (7 PAN numbers and one agent code).
  * The `n_chars` field still counts the text before masking. Other 16-digit card numbers written without spaces are not masked.
* Many awards state a medical condition, which is sensitive personal data under India's Digital Personal Data Protection Act, 2023.
* The awards were published by the Council for Insurance Ombudsmen itself.
* **Why names and contact details are kept.** The project owner decided (N3, 11 Nov 2026) to release the awards as the Council published them, with complainant names, phone numbers, addresses and email addresses, on the owner's decision and the academic supervisor's permission. No pseudonymisation was applied; only Aadhaar- and PAN-shaped numbers are masked. Whether a later version removes names and contact details is still open; the owner will decide it separately (28 Nov 2026).

**Two rules, both by the owner's decision.** The dataset is released with
names (N3, 11 Nov 2026). The Bima Sahayak app never shows award text without
first passing it through its redactor (`bima.privacy.redact.redact_award`;
held-out recall 0.835), so the app and this dataset deliberately differ.

See "Uses" and `docs/PERMISSIONS.md`.

## Collection process

* **Sources.** The Council for Insurance Ombudsmen website (`cioins.co.in`):
  * 123 award-book PDFs, fetched live;
  * 346 PDFs of monthly releases and books, fetched from the Internet Archive (Wayback Machine) where the live link had gone.
* **Collected:** 3 September 2026 (file times; no download log records times).
* **How:** The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time. No logins and no forms were used.
* **robots.txt:** A request for `https://www.cioins.co.in/robots.txt` on 28 November 2026 returned HTTP 404 (not found) with an empty body, so the site publishes no robots.txt file.
* **Provenance:** every PDF is listed in `award_sources.csv` with its URL, archive URL and SHA-256 (469 PDFs; 469 matched to a recorded source).
* Wayback capture dates are when the archive saw a file, not when this project fetched it.

## Preprocessing

1. Text extraction with PyMuPDF, without OCR. Scanned books with no text layer yield nothing.
2. Splitting books into awards at case-number lines (and "PROCEEDINGS BEFORE" banners in the 2017-Rules format).
3. Regex fields, outcome and grounds; outcome labels were rewritten on 17 Sep 2026 by a reclassification pass.
4. Deduplication (14 Oct 2026).

**Raw data:** the PDFs are not redistributed (the Council's site and the Internet Archive hold them); `rebuild_award_corpus.py` fetches them.

## Uses

* **Used for:**
  * the Bima Sahayak claim-denial entailment task (A3);
  * outcome prediction (B2) and precedent retrieval (B1);
  * the insurer scorecard (W1), mis-selling research (W5);
  * the policy-terms risk model's dispute evidence (B6).
* **Fit for:** aggregate research on disputes and outcomes; benchmark construction with the error notes above.
* **Not for:**
  * profiling, contacting or making decisions about any named person;
  * re-identifying complainants from conditions, places and dates;
  * any use that publishes an individual's health information beyond research reporting.
* Anyone using it should treat outcome and ground labels as noisy (no human labels) and exclude the 208 oversized records.

## Distribution

* **Release:** public Hugging Face dataset **`dakshchpra12/bima-sahayak-ombudsman-awards`**, <https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards> (owner's decision L5, 26 Nov 2026; public from 28 Nov 2026). Files over 50 MB are stored there with Git LFS, never in the project's git history.
* **Files:**
  * `awards.jsonl` (combined, with `corpus`), `awards.duckdb`;
  * `award_duplicates.jsonl`, `award_sources.csv`;
  * `MANIFEST.json` (sha256 of each file);
  * this datasheet (`DATASHEET.md`, and again as the dataset card `README.md`), and `rebuild_award_corpus.py`.
* **Licence:** **No licence granted; research use only** (the owner's statement, 28 Nov 2026). The Council for Insurance Ombudsmen publishes no reuse licence for the award texts, and this release grants none.
* **Takedown:** write to **dc163@snu.edu.in**. Requests from named individuals will be handled by removing their records in the next version, with a changelog entry.

## Maintenance

* **Maintainer:** the project owner.
* **Versioning:** each release carries `MANIFEST.json` with file hashes and a changelog; withdrawn records are listed by id.
* **Rebuild:** `rebuild_award_corpus.py`
  1. downloads every source PDF (live URL, else archive URL);
  2. checks each SHA-256 against `award_sources.csv`;
  3. reruns the parser;
  4. reports, by `award_id`, which records match the release and which differ.

  It does **not** promise a byte-identical result. The outcome labels were last rewritten on 17 Sep 2026 by code whose exact version was not recorded, and the split between the two files was not recorded as a command. The report says how many records differ.
