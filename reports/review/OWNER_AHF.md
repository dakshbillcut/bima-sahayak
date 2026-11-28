# AHF: corpus collection wording, robots.txt, Hugging Face card and Ethics (owner items 5.3 and 5.4, 28 Nov 2026)

Scope: `OWNER_ANSWERS_28NOV.md` §5 items 3 and 4, on top of RF's H2, I3 and X5 (`reports/review/RF.md`).
No paid API call. Cost $0. Branch `lead/ahf`: `ceaca93` (datasheet, PERMISSIONS, tests, record script),
`a6d7fce` (this file, first record), then, after the owner approved the second Hub push (lead's message,
28 Nov), the commit that records Hub revision `484d3b4` and applies the records rows itself.

**Current Hub revision: `484d3b4b6673636a2c4c5727d2c3262952d4e3f3`** (commits: `8f55e58` squashed release,
`fb15e68` README.md, `484d3b4` DATASHEET.md and MANIFEST.json). Data files unchanged throughout.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| 5.3 (H2, I3) datasheet | CHANGE | "robots.txt checked first, rate-limited" replaced by the owner's text, word for word, plus one sentence on robots.txt (404 on 28 Nov 2026). "No logins and no forms were used" kept (RF confirmed it). The equivalent general claim in `docs/PERMISSIONS.md` §3 ("robots.txt positions were recorded before crawling") is now limited to the insurers' sites, with the owner's text for the award books | `docs/AWARD_CORPUS_DATASHEET.md` "Collection process"; `docs/PERMISSIONS.md` §3; commit `ceaca93` | done |
| 5.3 robots.txt | RUN | One GET of `https://www.cioins.co.in/robots.txt`, 28 Nov 2026 15:24:31 UTC: 404, empty body. No robots.txt exists | fetch log below; `results/review_ahf_hf_card.json` `robots_fetch` | done |
| 5.3 Hugging Face card | CHANGE | Token in `.env` works (`whoami`: `dakshchpra12`, fine-grained token; token not printed). README.md only, rebuilt by `package_award_corpus.card()` from the corrected datasheet, uploaded as a new Hub commit on parent `8f55e58`. New revision **`fb15e68daaf5eb6a01b5caeaf0c4751483b9232e`**. A logged-out read-back of README.md at that revision got 200 and is byte-identical to the card built from the datasheet (11,342 bytes, sha256 `db93610d…8763764`); the file list is unchanged (9 files) | `results/review_ahf_hf_card.json` (`scripts/review_ahf_hf_card_record.py`); <https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards/commit/fb15e68daaf5eb6a01b5caeaf0c4751483b9232e> | done |
| 5.3 Hub datasheet copy and manifest (owner-approved) | CHANGE | One Hub commit on parent `fb15e68` changing only DATASHEET.md (byte copy of the corrected `docs/AWARD_CORPUS_DATASHEET.md`, as the package builds it) and MANIFEST.json (README.md and DATASHEET.md entries refreshed, an `_updated` note added; row counts, `_provenance` and every data-file entry unchanged). File list diffed before the commit: no data file touched. New revision **`484d3b4b6673636a2c4c5727d2c3262952d4e3f3`**. Logged-out read-back: README.md (11,342 bytes, `db93610d…`) and DATASHEET.md (11,126 bytes, `470d3cff…`) equal the local build and match MANIFEST.json; the 5 data files have the same blob ids as at `fb15e68` and match MANIFEST.json (awards.jsonl `37cae7af…`, awards.duckdb `5b85e6bc…`, same as N-B9-2); `.gitattributes` and the file list unchanged; `all_checks_pass: true` | `results/review_ahf_hf_card.json` (rerun of the extended `scripts/review_ahf_hf_card_record.py`) | done |
| 5.4 (N3) datasheet | CHANGE | New bullet in "Personal data": what the release keeps (names, phone numbers, addresses, emails), why (N3, 11 Nov 2026, with the supervisor's permission), no pseudonymisation, only Aadhaar- and PAN-shaped numbers masked, and that a later removal is still the owner's open decision. Also on the Hub card (`fb15e68`) | `docs/AWARD_CORPUS_DATASHEET.md` "Personal data" | done |
| 5.3, 5.4 Ethics (X5, I3) | CHANGE | New Ethics paragraph superseding P86 (RF's X5/I3/H3 edit): adds the owner's collection text, the robots sentence, what the release keeps and why; takedown contact and licence statement as RF wrote them; revision `484d3b4`. P99 revision updated to match. Both applied in `reports/REPORT_REVIEW_RESPONSE.md` (P86 merged, P99) | Paper edits below | done |

## Paper edits

**AHF-1 (supersedes P86, RF X5/I3/H3) · report page 22, Section 10, second paragraph**
OLD: The award corpus contains personal data. The application shows award text only after redaction, which on 50 held-out awards reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against model-written reference labels. Any release requires written permission, a recorded redaction process, a takedown contact, a licence statement and legal review, and must respect India's Digital Personal Data Protection Act, 2023.
NEW: The award corpus contains personal data. Complainant names appear in 12,791 records and policy numbers in 5,472, and many awards state a medical condition, which is sensitive personal data under India's Digital Personal Data Protection Act, 2023. The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time. A request for https://www.cioins.co.in/robots.txt on 28 November 2026 returned HTTP 404 (not found), so the site publishes no robots.txt file. The Council publishes the awards but states no reuse licence, and no position from the Council was obtained; a university's permission covers our use, not the publisher's rights. Our academic supervisor gave permission to use and release the corpus, and the written permission is attached to this report. The corpus was released on Hugging Face on 28 November 2026 (dakshchpra12/bima-sahayak-ombudsman-awards, revision 484d3b4) under the statement "No licence granted; research use only", with a datasheet that excludes uses such as profiling or contacting any named person. The release keeps complainant names, phone numbers, addresses and email addresses as printed in the published awards, beside the medical conditions those awards describe; by pattern, which over-counts, phone numbers occur in 2,386 records, address blocks in 5,838 and email addresses in 392. Keeping them was the project owner's decision (decision N3, 11 November 2026), made with the supervisor's permission, to release the awards as the Council published them; no pseudonymisation was applied, and whether a later version removes names and contact details has not been decided. Before release, 12-digit groups in the shape of an Aadhaar number (37 occurrences in 24 records) and PAN-shaped strings (8 in 7 records) were masked by pattern; numbers written in other forms are not caught. Removal requests can be sent to dc163@snu.edu.in, and removed records are listed in the next version's changelog. Inside the application, precedents are shown by citation (case number, centre, year and outcome), and award excerpts are shown only after automatic redaction. On 50 held-out awards the redactor reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against reference labels written by language models, so about one personal span in six can remain in an excerpt. The shipped precedent index stores citation fields and the word counts of each award, which include name tokens, but no readable award text.

Notes for the lead: (a) what changed against RF's P86 NEW: three collection sentences and the robots sentence inserted after the first two sentences; "The Council for Insurance Ombudsmen publishes" shortened to "The Council publishes" (named one sentence earlier); revision 8f55e58 → 484d3b4; "Names, phone numbers, addresses and email addresses were kept as printed in the published awards." replaced by the three sentences on what is kept and why. The takedown and licence sentences are RF's, unchanged. (b) "the project owner" can be replaced by the owner's name if the paper names him. (c) The counts (12,791; 5,472; 2,386; 5,838; 392) are under one lakh, so Indian and international grouping print the same. Sources: 12,791 and 5,472 datasheet "Personal data" (`scripts/b1_facts/pii.py`); 2,386, 5,838, 392, 37/24, 8/7 datasheet "Personal data" (counted on the release file, 27 Nov 2026).

**AHF-2 (supersedes P99's revision only) · Code and data availability (new statement)**
OLD (P99 NEW): The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision 8f55e58), for research use only.
NEW: The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision 484d3b4), for research use only.

P21 (Section 4.1) needs no change: its NEW text already says "located by requesting file names that follow the site's naming pattern" and "No login or form was used", and claims nothing about robots.txt or rate limits.

## New evidence

| What | Path | Provenance | Cost |
|---|---|---|---|
| robots.txt fetch (one request) | `results/review_ahf_hf_card.json` → `robots_fetch`; raw log in the scratchpad `C:\Users\dc163\AppData\Local\Temp\claude\a2fc0177b28dc437\2a1b20f6-6734-4adf-affc-5ec6fa5192dc\scratchpad\ahf_robots\fetch_log.txt` (not committed) | curl, generic user agent | 0 |
| Hub revision `484d3b4` read back logged out | `results/review_ahf_hf_card.json` | `scripts/review_ahf_hf_card_record.py` (extended: all three text files against the local build and MANIFEST.json, data files against `fb15e68` and MANIFEST.json), input `docs/AWARD_CORPUS_DATASHEET.md` sha256 `470d3cff6862aeac`; README.md `db93610db686ec5a811c6c634b76ba299142951863ecb2eca37e9e5e38763764`, DATASHEET.md `470d3cff6862aeacdf4e3194173583a8b4186bffbf91c7f77c2b77eb9e88d1e2`, MANIFEST.json `2c9a6d4c7606909f78b17f1097cf6cc883f92fea76bb0c7541a67976a6c61757` (2,542 bytes; the old one was CRLF, the new one LF); `all_checks_pass: true` | 0 |

Robots fetch log:

```
request_utc: 2026-11-28T15:24:31Z
server_date: Sat, 28 Nov 2026 15:24:35 GMT
method: GET (curl, user agent "Mozilla/5.0 (compatible; research-client)", no redirects followed)
url: https://www.cioins.co.in/robots.txt
status: 404 Not Found
content_type: (none)
body: 0 bytes (sha256 e3b0c442...7852b855, the empty string): no robots.txt exists
```

(Agrees with RF's request at 2026-11-28T01:40:44Z, also 404.)

## Viva answers

**How were the award books collected, and did you respect robots.txt?** The books were downloaded from cioins.co.in in September 2026; books missing from the monthly archive were found by trying file addresses that follow the site's naming pattern (`src/bima/acquisition/cio_probe.py`). The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time; the earlier datasheet line saying otherwise was wrong and was corrected on 28 Nov (`docs/AWARD_CORPUS_DATASHEET.md`, Hub revision `484d3b4`). The site has no robots.txt: two requests on 28 Nov 2026 returned 404 (`results/review_ahf_hf_card.json`). No login or form was used.

**Why does the public corpus keep names and contact details when the app redacts them?** It was the project owner's decision N3 (11 Nov 2026), made with the supervisor's permission, to release the awards as the Council published them; only Aadhaar- and PAN-shaped numbers are masked (37 in 24 records, 8 in 7). The paper and the datasheet say so, give the counts, and give a takedown address. Whether a later version removes names and contact details is an open decision of the owner (`OWNER_ANSWERS_28NOV.md` §5.4).

## Terminology

None.

## Records

Applied in this branch (the lead asked AHF to apply them; no other agent touches these rows):

- `reports/HEADLINE_NUMBERS.md`: new row **N-B9-3** (Hub revision `484d3b4`, after `fb15e68`; owner's wording, robots 404, N3 reason; logged-out checks; three commits); N-B9-2 gets "Data files current; card, datasheet copy and manifest superseded by N-B9-3 (`484d3b4`)".
- `docs/PAPER_FACTS.md`: release paragraph, sentences on the two Hub commits (current `484d3b4`, data unchanged), the owner's collection wording and the robots 404.
- `docs/LIMITATIONS.md`: item 30 rewritten (owner's wording; robots 404; corrected in the datasheet and on the Hub at `484d3b4`).
- `reports/REPORT_REVIEW_RESPONSE.md`: P86 now carries AHF-1 (revision 484d3b4) with a merge note; P99 revision 484d3b4 (AHF-2); §1 H2 row Done (AHF); §3 evidence row; §6 item 7 resolved for the wording and the Hub, N3 left open; a closing line under "Records applied".

Not applied (outside what the lead listed): **TASKS** row "Datasheet "rate-limited" wording" → done (AHF, Hub `484d3b4`); **REPORT_FOR_REVIEW / PROGRESS** line: "AHF (owner 5.3, 5.4): datasheet, Hub card, datasheet copy and manifest carry the owner's collection wording; cioins.co.in robots.txt 404 (28 Nov); why names are kept; Ethics P86 and P99 at revision 484d3b4; $0."; the two viva answers above for §4.

## Blocked

1. ~~Two Hub files still carry the old wording.~~ **Resolved 28 Nov** with the owner's approval: DATASHEET.md and MANIFEST.json pushed at `484d3b4`, data files untouched and checked logged out. `results/b9_upload.json` is left as the B9 release record; `results/review_ahf_hf_card.json` is the current one. `publish_award_corpus_hf.py --go-public` would now refuse (three commits); it is not needed again.
2. **The CIO probe's user agent** reads "academic research; polite crawler" (`src/bima/acquisition/cio_probe.py` line 26, also `download.py`). It is a code string, not a document claim, so it was left as is; change it if an examiner might read it as a claim.
3. **N3 itself** (whether a later version removes names and contact details): the owner's separate decision; the paper now states it is undecided.
