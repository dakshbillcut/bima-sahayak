# AHF: corpus collection wording, robots.txt, Hugging Face card and Ethics (owner items 5.3 and 5.4, 28 Nov 2026)

Scope: `OWNER_ANSWERS_28NOV.md` §5 items 3 and 4, on top of RF's H2, I3 and X5 (`reports/review/RF.md`).
No paid API call. Cost $0. Branch `lead/ahf`, commits `ceaca93` (datasheet, PERMISSIONS, tests, record
script) and the commit that adds this file and `results/review_ahf_hf_card.json`.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| 5.3 (H2, I3) datasheet | CHANGE | "robots.txt checked first, rate-limited" replaced by the owner's text, word for word, plus one sentence on robots.txt (404 on 28 Nov 2026). "No logins and no forms were used" kept (RF confirmed it). The equivalent general claim in `docs/PERMISSIONS.md` §3 ("robots.txt positions were recorded before crawling") is now limited to the insurers' sites, with the owner's text for the award books | `docs/AWARD_CORPUS_DATASHEET.md` "Collection process"; `docs/PERMISSIONS.md` §3; commit `ceaca93` | done |
| 5.3 robots.txt | RUN | One GET of `https://www.cioins.co.in/robots.txt`, 28 Nov 2026 15:24:31 UTC: 404, empty body. No robots.txt exists | fetch log below; `results/review_ahf_hf_card.json` `robots_fetch` | done |
| 5.3 Hugging Face card | CHANGE | Token in `.env` works (`whoami`: `dakshchpra12`, fine-grained token; token not printed). README.md only, rebuilt by `package_award_corpus.card()` from the corrected datasheet, uploaded as a new Hub commit on parent `8f55e58`. New revision **`fb15e68daaf5eb6a01b5caeaf0c4751483b9232e`**. A logged-out read-back of README.md at that revision got 200 and is byte-identical to the card built from the datasheet (11,342 bytes, sha256 `db93610d…8763764`); the file list is unchanged (9 files) | `results/review_ahf_hf_card.json` (`scripts/review_ahf_hf_card_record.py`); <https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards/commit/fb15e68daaf5eb6a01b5caeaf0c4751483b9232e> | done (see the two stale Hub files under Blocked) |
| 5.4 (N3) datasheet | CHANGE | New bullet in "Personal data": what the release keeps (names, phone numbers, addresses, emails), why (N3, 11 Nov 2026, with the supervisor's permission), no pseudonymisation, only Aadhaar- and PAN-shaped numbers masked, and that a later removal is still the owner's open decision. Also on the Hub card (`fb15e68`) | `docs/AWARD_CORPUS_DATASHEET.md` "Personal data" | done |
| 5.3, 5.4 Ethics (X5, I3) | CHANGE | New Ethics paragraph superseding P86 (RF's X5/I3/H3 edit): adds the owner's collection text, the robots sentence, what the release keeps and why; takedown contact and licence statement as RF wrote them; revision updated to `fb15e68`. P99 revision updated to match | Paper edits below | done |

## Paper edits

**AHF-1 (supersedes P86, RF X5/I3/H3) · report page 22, Section 10, second paragraph**
OLD: The award corpus contains personal data. The application shows award text only after redaction, which on 50 held-out awards reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against model-written reference labels. Any release requires written permission, a recorded redaction process, a takedown contact, a licence statement and legal review, and must respect India's Digital Personal Data Protection Act, 2023.
NEW: The award corpus contains personal data. Complainant names appear in 12,791 records and policy numbers in 5,472, and many awards state a medical condition, which is sensitive personal data under India's Digital Personal Data Protection Act, 2023. The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time. A request for https://www.cioins.co.in/robots.txt on 28 November 2026 returned HTTP 404 (not found), so the site publishes no robots.txt file. The Council publishes the awards but states no reuse licence, and no position from the Council was obtained; a university's permission covers our use, not the publisher's rights. Our academic supervisor gave permission to use and release the corpus, and the written permission is attached to this report. The corpus was released on Hugging Face on 28 November 2026 (dakshchpra12/bima-sahayak-ombudsman-awards, revision fb15e68) under the statement "No licence granted; research use only", with a datasheet that excludes uses such as profiling or contacting any named person. The release keeps complainant names, phone numbers, addresses and email addresses as printed in the published awards, beside the medical conditions those awards describe; by pattern, which over-counts, phone numbers occur in 2,386 records, address blocks in 5,838 and email addresses in 392. Keeping them was the project owner's decision (decision N3, 11 November 2026), made with the supervisor's permission, to release the awards as the Council published them; no pseudonymisation was applied, and whether a later version removes names and contact details has not been decided. Before release, 12-digit groups in the shape of an Aadhaar number (37 occurrences in 24 records) and PAN-shaped strings (8 in 7 records) were masked by pattern; numbers written in other forms are not caught. Removal requests can be sent to dc163@snu.edu.in, and removed records are listed in the next version's changelog. Inside the application, precedents are shown by citation (case number, centre, year and outcome), and award excerpts are shown only after automatic redaction. On 50 held-out awards the redactor reached span recall 0.835 [0.798, 0.866] and character precision 0.790 against reference labels written by language models, so about one personal span in six can remain in an excerpt. The shipped precedent index stores citation fields and the word counts of each award, which include name tokens, but no readable award text.

Notes for the lead: (a) what changed against RF's P86 NEW: three collection sentences and the robots sentence inserted after the first two sentences; "The Council for Insurance Ombudsmen publishes" shortened to "The Council publishes" (named one sentence earlier); revision 8f55e58 → fb15e68; "Names, phone numbers, addresses and email addresses were kept as printed in the published awards." replaced by the three sentences on what is kept and why. The takedown and licence sentences are RF's, unchanged. (b) "the project owner" can be replaced by the owner's name if the paper names him. (c) The counts (12,791; 5,472; 2,386; 5,838; 392) are under one lakh, so Indian and international grouping print the same. Sources: 12,791 and 5,472 datasheet "Personal data" (`scripts/b1_facts/pii.py`); 2,386, 5,838, 392, 37/24, 8/7 datasheet "Personal data" (counted on the release file, 27 Nov 2026).

**AHF-2 (supersedes P99's revision only) · Code and data availability (new statement)**
OLD (P99 NEW): The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision 8f55e58), for research use only.
NEW: The award corpus is public at https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards (revision fb15e68), for research use only.

P21 (Section 4.1) needs no change: its NEW text already says "located by requesting file names that follow the site's naming pattern" and "No login or form was used", and claims nothing about robots.txt or rate limits.

## New evidence

| What | Path | Provenance | Cost |
|---|---|---|---|
| robots.txt fetch (one request) | `results/review_ahf_hf_card.json` → `robots_fetch`; raw log in the scratchpad `C:\Users\dc163\AppData\Local\Temp\claude\a2fc0177b28dc437\2a1b20f6-6734-4adf-affc-5ec6fa5192dc\scratchpad\ahf_robots\fetch_log.txt` (not committed) | curl, generic user agent | 0 |
| Hub card revision `fb15e68` read back logged out | `results/review_ahf_hf_card.json` | `scripts/review_ahf_hf_card_record.py`, git `ceaca93` (dirty: the result file itself untracked), input `docs/AWARD_CORPUS_DATASHEET.md` sha256 `470d3cff6862aeac`; README 200, 11,342 bytes, sha256 `db93610db686ec5a811c6c634b76ba299142951863ecb2eca37e9e5e38763764`, equals the card built from the datasheet; file list same as `results/b9_upload.json` | 0 |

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

**How were the award books collected, and did you respect robots.txt?** The books were downloaded from cioins.co.in in September 2026; books missing from the monthly archive were found by trying file addresses that follow the site's naming pattern (`src/bima/acquisition/cio_probe.py`). The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time; the earlier datasheet line saying otherwise was wrong and was corrected on 28 Nov (`docs/AWARD_CORPUS_DATASHEET.md`, Hub revision `fb15e68`). The site has no robots.txt: two requests on 28 Nov 2026 returned 404 (`results/review_ahf_hf_card.json`). No login or form was used.

**Why does the public corpus keep names and contact details when the app redacts them?** It was the project owner's decision N3 (11 Nov 2026), made with the supervisor's permission, to release the awards as the Council published them; only Aadhaar- and PAN-shaped numbers are masked (37 in 24 records, 8 in 7). The paper and the datasheet say so, give the counts, and give a takedown address. Whether a later version removes names and contact details is an open decision of the owner (`OWNER_ANSWERS_28NOV.md` §5.4).

## Terminology

None.

## Records

**HEADLINE_NUMBERS** (new row after N-B9-2):
`| N-B9-3 | **Hugging Face dataset card corrected** (28 Nov; owner item 5.3, 5.4): README.md only, new Hub commit on `8f55e58`, revision `fb15e68` (`fb15e68daaf5eb6a01b5caeaf0c4751483b9232e`). Collection text in the owner's words (six parallel requests, no delay, robots.txt not checked at the time); cioins.co.in robots.txt 404 on 28 Nov 2026 (no file exists); why names and contact details are kept (N3). Data files unchanged from N-B9-2; the history now has two commits. Hub DATASHEET.md and MANIFEST.json still carry the `8f55e58` content | — | `results/review_ahf_hf_card.json`; `docs/AWARD_CORPUS_DATASHEET.md` |`
and append to N-B9-2: "Card superseded by N-B9-3 (`fb15e68`); data files unchanged."

**PAPER_FACTS** (release paragraph, after "(`results/b9_upload.json`)."): "On 28 Nov 2026 the dataset card was corrected (README.md only, revision `fb15e68`; `results/review_ahf_hf_card.json`): the award books were downloaded in September 2026 by a collector that sent up to six requests in parallel with no delay and did not check robots.txt at the time; cioins.co.in has no robots.txt (404 on 28 Nov 2026). History: two commits (the squashed release `8f55e58` and the card fix)." Also change "with the datasheet as its card" to "with the datasheet as its card (card at `fb15e68`)".

**LIMITATIONS** item 30, replace with:
"30. **The CIO book probe** (`src/bima/acquisition/cio_probe.py`) sent up to six requests in parallel with no delay and did not check robots.txt at the time; cioins.co.in has no robots.txt (404 on 28 Nov 2026). The datasheet's earlier "robots.txt checked first, rate-limited" was wrong and was replaced by the owner's wording on 28 Nov 2026 (datasheet and Hugging Face card `fb15e68`; the Hub's DATASHEET.md copy still has the old line until it is re-uploaded) (review RF, AHF)."

**REPORT_REVIEW_RESPONSE**: P86 → superseded by AHF-1; P99 revision → AHF-2; §1 H2 row "datasheet wording Blocked 7" → "Done (AHF; card `fb15e68`)"; §3 add the two evidence rows above; §4 add the two viva answers; §6 item 7 → resolved (owner's wording applied, robots 404 recorded, card `fb15e68`), the N3 part stays open as the owner's separate decision.

**TASKS**: row "Datasheet "rate-limited" wording" → done (AHF, `ceaca93`, Hub `fb15e68`); add "Re-upload DATASHEET.md (and refresh MANIFEST.json's README hash) on the Hub so the copy matches the card | lead | AHF".

**REPORT_FOR_REVIEW / PROGRESS**: "AHF (owner 5.3, 5.4): datasheet and Hub card collection wording in the owner's words, cioins.co.in robots.txt 404 (28 Nov), why names are kept; Ethics P86 superseded; card revision `fb15e68`; $0."

## Blocked

1. **Two Hub files still carry the old wording** (lead decision; the brief said README.md only). `DATASHEET.md` on the Hub is the 8f55e58 copy and still says "robots.txt checked first, rate-limited"; `MANIFEST.json` lists the old README.md sha256. Fix, one commit: upload `docs/AWARD_CORPUS_DATASHEET.md` as `DATASHEET.md` and a MANIFEST.json with the README.md and DATASHEET.md entries refreshed (or rerun `scripts/package_award_corpus.py` and upload those three files), then rerun `scripts/review_ahf_hf_card_record.py` and `python scripts/publish_award_corpus_hf.py --repo dakshchpra12/bima-sahayak-ombudsman-awards --record`. Note: `publish_award_corpus_hf.py --go-public` now refuses (two commits); it is not needed again.
2. **The CIO probe's user agent** reads "academic research; polite crawler" (`src/bima/acquisition/cio_probe.py` line 26, also `download.py`). It is a code string, not a document claim, so it was left as is; change it if an examiner might read it as a claim.
3. **N3 itself** (whether a later version removes names and contact details): the owner's separate decision; the paper now states it is undecided.
