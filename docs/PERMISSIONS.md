# Permissions and licence status

**Status (28 Nov 2026): the professor's permission is recorded (§1, owner's
confirmation of 26 Nov 2026, decision L4), the award corpus is published (decision
L5): public on Hugging Face since 28 Nov 2026 at
<https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards> (revision
`8f55e58`, 15,305 rows, Aadhaar- and PAN-shaped strings masked; HEADLINE N-B9-2), and its
licence statement is "No licence granted; research use only" (§0, item 4, owner, 28 Nov 2026).
Everything else in this file that says "not cleared" still applies to every
other source.**

This file records, per source, what we collected, what permission we believe we
have, and who said so. It is deliberately conservative: where a licence was
never stated by the publisher, this file says "not stated", not "public domain".
A document being reachable without a login is not a licence.

Maintained under task T0 (Track A). Last updated 13 October 2026; §0 added by
Track B on 11 November 2026; §1 confirmation and §0 status updated on 27 November
2026 (lead prompt L4, L5); §0 publication, §2 holdings, §4, §5 and §6 status refreshed
on 28 November 2026 (lead, B10 records refresh; the October text is kept where it is
superseded).

---

## 0. Owner's decision N3 (11 November 2026): publish the parsed awards with names

**Decision.** The parsed Ombudsman award corpus may be published **with names
(unredacted)**. Recorded as decision N3 of the November build plan
(`AGENT_B_PROMPT_NOV.md` §1.1).

* **Made by:** the project owner.
* **Basis stated:** the owner's decision and the professor's permission.
* **Redaction:** none is to be added unless the owner asks (N3). This supersedes the "redaction required before release" line in §1 and §6 for this corpus.

**Still needed before anything is published** (Track B prepared the package, `scripts/package_award_corpus.py`). Status on 27–28 Nov 2026: all five done, and the corpus was **published on 28 Nov 2026**: uploaded private on 27 Nov (revision `a30e564`, HEADLINE N-B9-1, superseded), then made public with the ID masking and the licence statement, history squashed to one commit so the unmasked private revisions cannot be fetched (revision `8f55e58`, N-B9-2; `results/b9_upload.json`). A logged-out request got 200 for the page, the API and all 9 files.

1. **The professor's permission in writing.** **Done:** recorded in §1 as the owner's confirmation of 26 Nov 2026 (L4); the written proof is attached to the final report.
2. **The destination:** **done:** a Hugging Face dataset under the owner's account, `dakshchpra12/bima-sahayak-ombudsman-awards` (L5; account name read from the token with `whoami`).
3. **A takedown contact address** for the datasheet: **done:** `dc163@snu.edu.in`, given by the owner for this purpose (L5).
4. **A licence statement**, or an explicit "no licence granted; research use", for the release. **Done (owner, 28 Nov 2026):** "No licence granted; research use only". It is on the dataset card and in the datasheet.
5. **ID-shaped numbers (lead's decision, 28 Nov 2026):** Aadhaar-shaped 4-4-4 digit groups and PAN-shaped strings are masked in the release file (`scripts/package_award_corpus.py`, `mask_ids`). The owner chose to publish names, phone numbers, address blocks and emails as they are.

**Recorded so the decision is made knowingly, not reopened.** The awards name complainants, and many state a medical condition. Under India's Digital Personal Data Protection Act, 2023, health information is personal data, and the §1 caveat about the publishers' copyright still applies. The datasheet (`docs/AWARD_CORPUS_DATASHEET.md`) says what the corpus contains, gives a takedown route, and lists uses it is not for.

---

## 1. The professor's permission — confirmed by the owner (26 Nov 2026)

PROFESSOR PERMISSION: RECORDED

**Owner's confirmation, 26 November 2026 (lead prompt decision L4):** the
professor's permission has been given. The owner confirms it, and the written
proof will be attached to the final report; the agents don't hold it and don't
need it. It unblocks publishing the award corpus (decision L5).

> **Written confirmation (filled in 27 Nov 2026 from the owner's statement).**
> Granted by: the project's professor (name not recorded in this repository)  Role: academic supervisor  Date: confirmed by the owner on 26 Nov 2026 (date of the permission itself: not recorded here)
> Scope — covers which sources: the Insurance Ombudsman award corpus (source #1 below)
> Covers public release of derived data? yes / no: yes, per the owner's confirmation ("it unblocks publishing", L4)
> Evidence stored at: held by the owner; to be attached to the final report

The text below is the original 13 October entry, kept for the record.

### Original entry (13 Oct 2026): reported, not yet evidenced

The project owner reports that **their professor obtained permission to use and
release the corpus**. That is recorded here as decision D7 of the build plan.

As of this writing we hold **no written artefact** for it: no email, no letter,
no scope, no date, no named grantor. Until one exists, treat the corpus as
usable for research and evaluation inside this project, and **not** cleared for
public release.

> **Written confirmation (to be filled in by the owner).**
> Granted by: _______________  Role: _______________  Date: _______________
> Scope — covers which sources: _______________________________________
> Covers public release of derived data? yes / no: _______________
> Evidence stored at: _______________________________________

Two caveats hold regardless of what that line says, because permission from a
university does not override them:

- **Copyright in the source documents** is held by the publishers (IRDAI, the
  Council for Insurance Ombudsmen, each insurer), not by us or by the
  university. A professor can authorise our *use*; only the rights-holder can
  authorise *redistribution*.
- **Personal data in the awards** must be redacted before any release. See §6.

---

## 2. Sources

| # | Source | What we hold | Licence as published | Our position |
|---|---|---|---|---|
| 1 | **Council for Insurance Ombudsmen** — award books and month-wise award PDFs (cio.org.in) | 15,305 distinct awards after the 14 Oct deduplication (HEADLINE K0; the 13 Oct count was 18,444 rows, 15,814 distinct, superseded) | **Not stated.** No licence or terms-of-use page found asserting reuse rights | Quasi-public adjudications. Used for research. *13 Oct: "Not cleared for redistribution. Redaction required (§6)"* — **superseded 28 Nov 2026:** published under the owner's decisions N3, L4 and L5 (§0, §1) with names kept and ID-shaped numbers masked, "No licence granted; research use only". Award text shown in the app stays redacted (§6) |
| 2 | **IRDAI** — circulars, the Annexure I non-payable list, the 18 standard exclusions, master circulars | `data/reference/irdai_*.csv`, quoted clause text | Government of India material; GoI sites commonly carry a reuse notice but **this was not captured per document** | Cite with URL and retrieval date. Re-verify each against the primary source before the paper quotes it (rule 6) |
| 3 | **Insurer websites** — policy wordings, Customer Information Sheets, benefit illustrations | Health wordings: 214 PDFs, 205 distinct, **130 parsed, 110 standalone hospitalisation** (HEADLINE V1-1c; the 13 Oct "211 wordings, 93 analysed, 76 executable specs" is superseded); the 27 Nov crawl of 22 insurers' own sites added 1,408 files and 342 more specs, kept apart (N-B4-S); 77 CIS; premium prospectuses (20 products, N-B5-2); NL public-disclosure forms of 18 insurers (W1-1b, decision L7); three insurers' claim forms (`data/manifests/claim_forms_log.csv`, L8(c)); life product documents for LifeSpec and A7 | **Not stated.** Standard insurer sites, no reuse licence | Used for research. **Not cleared for redistribution.** Derived structured specs are our own work; the source PDFs are not. Collected with robots.txt respected, a 2-second gap per host and every URL logged; no aggregator |
| 4 | **Internet Archive Wayback Machine** — historical copies of insurer documents | `data/manifests/insurer_docs_wayback.csv` | Archive copies; the underlying copyright is unchanged | Same as #3. The Archive's availability does not grant redistribution rights |
| 5 | **e-Jagriti** — consumer commission case metadata | `data/manifests/ejagriti_*.json` | **Not stated** | Probe/metadata only. Check robots and terms before any bulk collection |
| 6 | **CGHS** rate lists | 4 CSVs in `data/reference/` | Government of India published rate schedules | Used as a cost reference for synthetic bills. Cite with year |
| 7 | **PMJAY / NHA** package master | 2 CSVs in `data/reference/` | Government of India published package rates | As #6 |
| 8 | **ContractNLI** (via `nguha/legalbench`) | Transfer-learning corpus | Carries its own licence on the Hugging Face dataset card | **Action: record the exact licence string and version** in `docs/INVENTORY.md` (Track B, T1). Do not redistribute the data itself |
| 9 | **CUAD**, **LEDGAR** | Attempted; CUAD did not resolve | Own licences | Record licence if used; currently `resolved: null` in the manifest |
| 10 | **Model checkpoints** — InLegalBERT, legal-bert-base, ModernBERT-large, bert-base (fine-tuned); Qwen2.5-0.5B and BGE-M3 (used unmodified, from the Hugging Face cache) | ContractNLI-stage weights in `runs/*/checkpoints/`; the demo models in `models/` (InLegalBERT fine-tune, B2 LightGBM, BM25 index of award citation fields only). No fine-tuned Qwen weights exist (corrected 14 Oct) | Each base model has its own licence on its model card | **Action: record each base model's licence** before releasing any fine-tuned weights, because a fine-tune inherits the base licence's conditions |

---

## 3. What we did not do

Recorded because it constrains what the paper may claim about coverage:

- **No scraping of PolicyBazaar or any aggregator** (rule 8). Their terms forbid
  it, and comparison data obtained that way would not be releasable.
- **No fabricated personal data** was submitted to any insurer or government
  form (rule 8).
- **`robots.txt` positions were recorded before crawling the insurers' sites** — see
  `data/manifests/robots_positions.json` — rather than assumed. This does not hold for
  the Ombudsman award books (corrected 28 Nov 2026, owner's wording): The award books were
  downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September
  2026, including books not linked from the monthly archive, which were found by trying file
  addresses that follow the site's naming pattern. The collector sent up to six requests in
  parallel with no delay and did not check robots.txt at the time. A request for
  `https://www.cioins.co.in/robots.txt` on 28 November 2026 returned HTTP 404 (not found)
  with an empty body, so the site publishes no robots.txt file.

---

## 4. Already-public derived artefacts

Two artefacts were published to claude.ai during earlier phases as private
links: the status report and the data register. Both describe the corpus
(counts, sources, findings) but **neither contains award text or personal
data**. They are private to the owner's account. *13 Oct: "Nothing else has left the
machine."* — **superseded:** since then (a) the hand-check record page "Bima Sahayak
Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`, in the owner's claude.ai account; lead prompt
L3) holds the two authors' hand-check answers; (b) the award corpus is public on Hugging
Face (§0, 28 Nov 2026); (c) model calls sent synthetic bills, letters, prompts and award
text to the providers named in `reports/SPEND_RECONCILIATION.md` (Anthropic, OpenRouter,
Sarvam), and the A4 default bill reader sends the bill image to Gemini unless the user
picks "keep on this computer" (`local_only`).

---

## 5. Before any public release — checklist

*13 Oct: "Nothing here is satisfied yet."* Status on 28 Nov 2026, for the one release made
(the award corpus, source #1; the owner's decisions N3, L4, L5 settled it, and nothing else
has been released):

- [x] §1 confirmation line filled in: the owner's confirmation of 26 Nov 2026 (L4); the
      written evidence is held by the owner and attached to the final report
- [ ] Per-source licence strings recorded in `docs/INVENTORY.md` (not "not stated"): **not
      done**; the award release states "No licence granted; research use only" instead
- [~] Redaction run and audited (§6): the redactor exists and is audited (recall 0.835,
      HEADLINE P-1) and is used for award text **shown in the app**; the published corpus
      keeps names by the owner's decision N3 and masks only Aadhaar- and PAN-shaped strings
- [ ] A rights-holder's position obtained for #1 and #3: **not obtained**; the corpus was
      released on the owner's decision with the publishers' copyright caveat (§1) recorded
      and a takedown route (`dc163@snu.edu.in`) in the datasheet
- [ ] Base-model licences checked for every released checkpoint: **no checkpoint has been
      released**; still required before any is
- [x] The owner signs off (decisions N3, L4, L5); the professor's sign-off is the written
      proof the owner holds (L4)

---

## 6. Personal data and redaction

**Ombudsman awards name real people.** A typical award carries the complainant's
full name, often their address or city, the policy number, the hospital, the
treating condition, and the amounts. That is personal data, and the health
condition makes it sensitive personal data under the DPDP Act, 2023.

*13 Oct: "the corpus is unredacted. Redaction is not yet written."* — **superseded.**
Current state (28 Nov 2026): a redactor exists (`bima.privacy.redact`), audited on 50
held-out awards: span recall **0.835** [0.798, 0.866], character precision 0.790, labels by
five blind Claude agents, not a person (HEADLINE P-1). It is applied to every award excerpt
the app shows (owner's decision, 16 Nov 2026). The **published** corpus is not redacted for
names, by the owner's decision N3; it masks Aadhaar-shaped groups (37) and PAN-shaped
strings (8) only (§0 item 5, N-B9-2). The checklist below is the original design, kept.

What a redaction pass must do, when it is built:

1. Replace complainant and family names with stable pseudonyms (`COMPLAINANT_1`)
   so cross-references inside an award survive.
2. Remove policy numbers, claim numbers, addresses and phone numbers.
3. **Keep** insurer names, the ombudsman centre, the award date, the case
   number, the grounds and the amounts — these are the research content, and the
   award is an adjudication published under the Ombudsman's own process.
4. Keep the diagnosis only where it is needed for the research question, and
   check whether a rare condition plus a centre plus a year re-identifies
   someone.
5. Be **audited on a sample with a measured error rate**, not assumed to work.
   A redactor that misses 2% of names has not redacted the corpus.

Until that exists, award text stays on this machine and in the private repository.

---

## 7. Open questions for the owner

*Answered (26–28 Nov 2026):* 1 and 2 by decision L4 (permission given, covers release; the
owner holds the written proof); 3 by decision L5 (the corpus itself is released). Kept for
the record:

1. Can the professor supply the permission **in writing**, with scope and date?
   A forwarded email is enough.
2. Does it cover *release*, or only *use*? These are different, and the paper's
   data-availability statement depends on which.
3. Is the intended release the corpus itself, or only derived artefacts
   (counts, PolicySpecs, model weights, code)? The second is far easier to
   clear and may be all the paper needs.

---

## 8. Authors' statements on the manual checks (C3, C4)

Owner's answer of 28 Nov 2026 (`OWNER_ANSWERS_28NOV.md` §1). The C3 manual settlement checks (40
claims) and the C4 clause labels (300 clauses) were done by the two authors, Daksh Chopra and Amey
Gautam, each on his own, by hand, without a model. Amey entered his answers while logged in to
Daksh's claude.ai account (decision L2). There is no reader outside the project, and none will be
added. Until Amey's statement arrives, the paper and the records describe the checks as "manual, by
the two authors working independently".

| Statement | Status | Text | Where to record it on arrival |
|---|---|---|---|
| Amey Gautam: C3 and C4 answers are his, made by hand without a model; entered from Daksh's account; Daksh did not see or change them before submission; disagreements settled together; the C3 rule (a sheet's disease keywords mean the disease, so cholelithiasis falls under "calculus") | **Pending** (28 Nov 2026) | draft in `tools/AMEY_STATEMENT_DRAFT.md`, to be sent from Amey's own email | (1) save the email as a PDF under `data/manual/permissions/` (PDFs are gitignored; the owner keeps the original email) and add one line here: date received, sender address domain only, SHA-256 of the saved file, and any wording Amey changed from the draft; (2) mark this row "Received" with the date; (3) the lead updates the C3 and C4 rows in `reports/HEADLINE_NUMBERS.md` and `docs/PAPER_FACTS.md` and Blocked item 1 of `reports/REPORT_REVIEW_RESPONSE.md` §6 |

What the statement can and cannot support. It supports "the two authors worked independently and
without a model". It does not make the check independent of the engine's rules: neither author
wrote engine code by hand (the code was written by coding agents under the authors' direction),
but the authors set the rules the engine follows. The manual check is therefore independent of
the engine's arithmetic and implementation, and not of its rule design. This stays a limitation.
