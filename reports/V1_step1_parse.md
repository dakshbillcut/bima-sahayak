# V1 step 1: health policy documents parsed into PolicySpecs

14 October 2026. Track B. Code: `src/bima/parsing/wording_spec.py` (27 tests in
`tests/test_wording_spec.py`). Runner: `scripts/parse_health_wordings.py`.
Ledger: `results/v1_step1_parse.json`. Specs: `data/policy_specs/wordings/`
(committed). No language model, no API spend, no per-policy patches.

Reproduce:

```
set BIMA_DATA_ROOT=<checkout holding data/raw>
python scripts/parse_health_wordings.py            # ~20 s, CPU
python scripts/sample_spec_fields.py --seed 20261016 --out results/v1_field_sample_v3.json
```

## Counts

The plan says "211 health wordings". On disk, `data/raw/health_wordings/`
holds **214 PDFs** (211 `.pdf` + 3 `.PDF`; the "211" was a case-sensitive
count). The manifest lists 223 rows; 9 failed to download.

| Stage | Count |
|---|---|
| PDFs on disk | 214 |
| Duplicates (same sha256 as an earlier file) | 9 |
| **Distinct documents** | **205** |
| Not a health indemnity product (by content) | 69 |
| No extractable text (scanned) | 3 |
| **Parsed into a PolicySpec** | **133** |
| **Executable** (adjudicates 20 standard claims, 0 ≤ payable ≤ bill on each) | **133 of 133** |
| **Informative** (at least one engine-relevant term read from the document) | **107 of 133** |

Why the 69 are not parsed (content classification; filenames in this folder
mislead, e.g. motor add-ons and life contracts filed as health):

| Reason | Documents |
|---|---|
| Fixed-benefit products (hospital cash, critical illness, group benefit plans): they pay a set sum, not the bill, so the claims engine does not apply | 17 |
| Personal accident | 12 |
| Travel | 10 |
| Motor | 6 |
| Life contracts (3 ABSLI files labelled "Aditya Birla Health"; 1 of them unclear) | 2 |
| Unclear: customs duty, surety bond, parametric, one-page stubs, and a few short covers with too little health vocabulary | 22 |

Known misclassifications, found by reviewing names after the run
(classification was not tuned further):

- **Rejected but should be parsed:** the Hindi "Activ One VIP" product
  information sheet is an indemnity policy but was classified fixed-benefit (it
  mentions cash benefits as add-ons).
- **Parsed but are not in-patient indemnity products** (10 of the 133): travel
  — `star_health__Group-Domestic-Travel-Insurance-CIS…`,
  `care_health__…student-explore…` (2); personal accident —
  `niva_bupa__…standard-pa-Saral-Suraksh…`,
  `star_health__CIS-Accident-Trauma-Care…`; outpatient-only (the in-patient
  claim basket does not apply) — `care_health__…care-opd…`,
  `star_health__CIS-Star-Out-Patient-Care…`, `star_health__Star-Group-OPD-Care…`
  (CIS and wording); surrogacy / oocyte donor cover —
  `care_health__…surrogacy-and-o…`. V1's coverage score should exclude these.
  (`star_health__CIS-FHO-Accident-Care…` is a combined CIS whose Family Health
  Optima section is in-patient indemnity, and is correctly parsed.)

By insurer (parsed, of which informative): Star Health 41 (37), Care Health 40
(27), Niva Bupa 32 (29), Aditya Birla Health 15 (9), Oriental 4 (4), Manipal
Cigna 1 (1). 125 of the 133 carry an IRDAI UIN. Full per-insurer status counts
are in the ledger's `summary.by_insurer`.

## What each spec contains

Every value carries the page and the verbatim span it was read from, clipped
to that page (tested). A term the document does not state is `absent` with a
reason, never a default. The **sum insured is assumed** (₹5 lakh, confidence
0, `assumed:policy-schedule-not-available`): it is chosen by the buyer and
printed only on the schedule, which is not published.

Field fill rate over the 133 parsed specs (`summary.field_fill_rate`):

| Field | Filled | Engine uses it |
|---|---|---|
| AYUSH covered | 76% | no |
| IRDAI exclusion codes cited | 75% | no (V1 detectors do) |
| Waiting periods (Excl01/02/03, maternity) | 69% | **yes** |
| Pre-hospitalisation days | 56% | no |
| Post-hospitalisation days | 53% | no |
| Room category text | 52% | no |
| Day care covered | 50% | no |
| Cumulative bonus % | 34% | **yes** |
| Room-rent cap | 26% | **yes** |
| Co-pay (incl. a stated "no co-payment") | 25% | **yes** |
| ICU cap | 13% | **yes** |
| Restoration | 13% | no |
| Proportionate deduction stated | 8% | **yes** |
| Per-procedure sub-limits | 5% | **yes** |
| Deductible | 2% | **yes** |
| Heads exempt from proportionate deduction | 1% | **yes** |

Terms deliberately left absent, with the reason in the spec's `extractor`
field, because the engine cannot represent them faithfully: a percentage cap
with a rupee maximum ("2% of SI subject to a maximum of ₹5,000"); co-pays that
apply only in a circumstance (reimbursement instead of cashless, outside the
network, a chosen OPD limit); optional or menu deductibles; initial waiting
periods shorter than a month; sub-limits that depend on the plan or the sum
insured band.

## Field precision (hand check)

Three samples of 50 extracted fields, each drawn with a fixed seed **before**
reviewing it, judged against the quoted span (and the page text where the quote
was cut). Reviewer: Claude (Track B agent); **not a human review**. The
extractor was fixed between samples, and every fix has a regression test built
from the real phrasing that fooled it. Each sample measures the code as it stood.

| Sample | Extractor | Correct | Precision [Wilson 95%] | File |
|---|---|---|---|---|
| 1 (seed 20261014) | first version | 36 / 50 | 0.72 [0.58, 0.83] | `results/v1_field_sample.json` |
| 2 (seed 20261015) | after 6 bug classes fixed | 38 / 50 | 0.76 [0.63, 0.86] | `results/v1_field_sample_v2.json` |
| **3 (seed 20261016)** | **after round-2 fixes (current)** | **46 / 50** | **0.92 [0.81, 0.97]** | `results/v1_field_sample_v3.json` |

**Read the headline with its mix.** The samples are drawn from all extracted
values, so they are dominated by the fields the extractor fills most and reads
most reliably. Sample 3 by field: waiting periods 17/17, pre/post-
hospitalisation 21/21, co-pay 5/7, cumulative bonus 2/2, ICU cap 1/1, exempt
heads 0/1, sub-limits 0/1. The engine-critical but rare fields (co-pay, exempt
heads, sub-limits) are less reliable than the headline suggests, and their
samples are too small to say how much.

Errors found and fixed (samples 1–2): "Room Rent actually incurred" read as no
room cap (6 of the first 50); "Booster sum insured proportionately reduced"
read as proportionate deduction; entry-age (61+), network, reimbursement and
OPD co-pays read as unconditional; a post-hospitalisation figure taken from the
pre clause; a personal-accident section's bonus; flattened multi-procedure
sub-limit tables; claim-submission deadlines read as cover periods; rupee
maxima dropped from percentage caps; a bonus ceiling read as the yearly rate;
SI-band and plan-category sub-limits; a 15-day wait rounded to a month.

Errors remaining in sample 3, **not fixed** so the reported number describes
the code as measured (`PARKING_LOT.md`): "aged 61 years or above" gives
threshold 61 instead of 60; a list of heads that proportionate deduction
*applies* to read as exempt heads; an "additional 10% co-payment" belonging to
one benefit read as unconditional; a cataract limit worded "Upto 4 Lakhs Sum
Insured" not recognised as band-dependent.

A side finding: `wording_parser.EXEMPTION_CUE` (behind the published "9 of 38
wordings name the exempt heads") does not match "shall not be applied". This
module uses a corrected cue; the published figure should be re-measured before
it is quoted again.

## For Track A (V1 steps 2–4)

- Load every spec in `data/policy_specs/wordings/` with
  `PolicySpec.model_validate_json`. The ledger maps each to its PDF, insurer,
  URL, UIN (125 of 133) and the engine-relevant fields found.
- **Exclude the 10 non-in-patient products listed under Counts** from the
  coverage score and ranking.
- **Coverage score:** all 133 execute, but 26 contribute nothing beyond the
  assumed sum insured. A score on those measures the engine's defaults, not the
  policy; consider reporting "not enough terms read" below a threshold of
  engine fields.
- **Clarity detectors** can run on the PDFs directly (the ledger's `file`).
- Where a term is absent, the spec's `extractor` text says why; show it rather
  than treating absence as "no restriction".
