# Redaction of award text: precision and recall

Track B, 14 October 2026. Owner's decision: build the redaction pass now,
before any award text appears in the UI, in letters or in a release, and
report precision and recall on a hand-checked sample of 50 awards.

Code: `src/bima/privacy/redact.py` (`redact`, `redact_award`); tests
`tests/test_redact.py`. Scoring: `scripts/eval_redaction.py`; results in
`results/redaction_eval_*.json`. The samples and labels hold personal data
and stay in the gitignored `data/processed/redaction_eval/`.

## What it removes

Personal data of private people: names, postal addresses, policy, claim,
account, courier and vehicle numbers, phones, emails, PAN and Aadhaar. Each is
replaced with a tag (`[NAME]`, `[ADDRESS]`, `[ID]`, `[PHONE]`, `[EMAIL]`). It
keeps the presiding Ombudsman's name, insurer and hospital names, dates and
rupee amounts. The rules are deterministic and use no model.

## How it was measured

* **Labels:** five separate Claude agents, ten awards each, worked from one
  written guideline. They had no access to the redactor's code or output.
  **They are Claude's labels, not a human's.** The owner asked for a
  hand-checked sample, and agent labels are weaker than that.
* **Scope:** the first 6,000 characters of each award. This covers the
  header, where most personal data sits, and the whole of a median award;
  19 of the first 50 and some of the second 50 were longer than this.
* **Two sets of 50.**
  * The first set (seed 4114) scored v1 exactly as committed, before any label
    existed. It then became the **development set** for v2.
  * v2 was frozen and committed (`373929a`), and only then was a **fresh set
    of 50** (seed 7272, no overlap) labelled the same way. The v2 result below
    is on that fresh set.
* **Measures:**
  * **span recall:** the share of labelled occurrences with at least 80% of
    their characters redacted;
  * **character precision:** the share of redacted characters that fall
    inside a labelled span.

## Results

| Version | Set | Span recall | Names | IDs | Addresses | Phones | Char. precision |
|---|---|---|---|---|---|---|---|
| v1 (`cc6f355`), frozen | dev, 436 occurrences | 0.697 [0.653, 0.739] | 0.658 | 0.824 | 0.651 | 2/2 | 0.781 |
| v2, tuned on dev | dev (seen, optimistic) | 0.835 | 0.836 | 0.931 | 0.667 | 2/2 | 0.816 |
| **v2 (`373929a`), frozen** | **test, 466 occurrences, never seen** | **0.835 [0.798, 0.866]** | **0.858** | **0.814** | **0.754** | **10/10** | **0.790** |

Intervals are Wilson intervals over occurrences. Occurrences cluster within
awards, so the true intervals are wider than these.

## What this means

* **About one personal-data mention in six still gets through** on unseen
  awards: a name in an unusual position, a policy number with no label beside
  it, or an address line with no address word.
* **That is not enough for a public release on its own.** For any release or
  export of award text, this pass should be followed by human review, or the
  text should be limited to the parts least likely to contain personal data
  (for example the Ombudsman's reasoning section rather than the header).
* **For the app it is a reasonable floor.** Any award text shown to a user
  goes through `redact_award` first. Today nothing in the app shows award
  text: the demo's BM25 index holds only citation fields
  (`docs/PERMISSIONS.md`).
* **Over-redaction is modest.** About one redacted character in five falls
  outside a labelled span, mostly words next to names.

## Changes from v1 to v2 (all made on the development set)

* Initials inside names ("Ishwarbhai A. Patel").
* Names after role words ("the complainant", "the policyholder", "his son")
  and across line breaks.
* A name found once is redacted wherever it recurs, and so is its surname.
* A stop-list, so that words like "Complainant", "Life", "Policy" and
  "Insurance" are not taken for names.
* More labelled identifiers (AWB, "bearing no.", vehicle numbers); an
  identifier must contain a digit.
* PIN codes, and address words (Nagar, Colony, Road …).
