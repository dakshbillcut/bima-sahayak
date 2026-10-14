# Scoring policies: definitions, weights and the standard claim basket

**This file is committed before any score is computed.** That is the point of
it. Weights chosen after seeing the results can be nudged, consciously or not,
until a particular insurer looks the way one expects — and nobody could tell
from the output. The git history is the evidence that these were fixed first.

Any later change to a weight, a basket claim or a detector's eligibility is a
separate commit that says what changed and why, and every affected score is
recomputed from scratch.

**Two scores, never merged.** A wording can be clearly drafted and stingy, or
generous and unreadable. One number would hide that, and hiding it is exactly
the harm this project exists to undo.

---

## 1. Clarity score (0–100)

*How hard is this document to hold the insurer to?*

Computed from the deterministic detectors in `bima.parsing.dispute_signals`,
over the wording's own text. No model is involved.

### Eligibility: a detector only counts if it has been precision-checked

Before a detector contributes to the score, 50 of its hits are sampled at a
fixed seed and labelled, and precision is reported with a Wilson interval.

- **precision ≥ 0.80** → counts toward the score
- **precision < 0.80** → shown on screen as "possible issue", excluded from the
  score, and labelled as such

A detector with no completed precision check does not count. `reports/V1_detector_precision.md`
holds the checks; the eligibility decision is read from that file at scoring
time, not hard-coded here.

### Components and weights

Each component is a penalty in points, capped so one pathology cannot swamp the
rest. The score starts at 100 and penalties are subtracted.

| Component | Penalty | Cap | Why this weight |
|---|---|---|---|
| **D2 discretionary language** | 8 points per distinct formulation present | 24 | The heaviest per-instance penalty. A clause that makes payment turn on the insurer's own opinion transfers the decision away from the text entirely; no amount of clear drafting elsewhere compensates. Capped at 24 because three distinct formulations is already the ceiling of what the corpus shows |
| **D4 standard exclusion restated without its code** | 10 points if any | 10 | Binary, not per-instance. The IRDAI standard exclusions exist so that those eighteen appear once, in prescribed words, and a claimant can recognise them. Restating one in the insurer's own words defeats that whether it happens once or five times |
| **D1 undefined terms** | 0.25 points per undefined term used ≥ 2 times | 20 | Per-instance but small. An undefined capitalised term is a genuine drafting defect, but 30 of them is a long document, not necessarily a worse one. Normalised against document length (per 10,000 words) before the penalty applies |
| **D3 dangling cross-references** | 4 points each | 16 | A reference to a clause number that does not exist is an unambiguous defect: the reader cannot follow it, and neither can an adjudicator |
| **D3 reference chains of depth ≥ 3** | 2 points each | 10 | Milder. Depth is a real reading cost, but legitimate drafting sometimes nests |
| **No definitions section at all** | 20 points | 20 | Not a detector finding but a structural fact |

Maximum total penalty: 100. Score floors at 0.

### What the clarity score does *not* do

- It does not read the policy's generosity. A one-page policy that covers
  nothing scores well on clarity, correctly.
- It does not compare insurers on claims practice. Nothing here measures
  behaviour, only text.
- It does not account for readability in the Flesch sense. Sentence length was
  considered and rejected: legal drafting is long by necessity, and penalising
  it would punish precision.

---

## 2. Coverage score (0–100)

*On a standard set of claims, what share of the bill does this policy pay?*

The engine is run over the **fixed basket in §3** at a stated sum insured and
city tier. The score is the **mean share of the bill paid**, across the basket
claims the policy can be run on, expressed 0–100.

Alongside the score, the rupee out-of-pocket for each basket claim is always
shown. The score compresses; the rupees do not.

### The unknown-field problem, and how it is handled

This is the most important decision in this file.

Track B's parse fills the engine-relevant fields at these rates across 133
specs: room cap **26%**, co-pay **25%**, proportionate deduction **8%**,
exempt heads **1%**. Most wordings simply do not state these in the document —
they live on the policy schedule, which is not published.

A naive implementation treats absent as absent, the engine applies no co-pay
and no room cap, and the policy scores **better** for saying less. That would
invert the whole point: it would reward opacity.

So:

1. **A policy is scored only if it states a room-rent rule** (cap or explicit
   "no cap"). Without it, the single largest driver of Indian health
   settlements is unknown and any score would be fiction. These policies get
   **"coverage: not available — room rent rule not stated in the document"**.
2. For a scored policy, each remaining unknown field is filled from a
   **stated, conservative default**, listed in §4, and the response names every
   default it applied. A score computed on three defaults is reported as such.
3. **The number of defaults used is shown next to the score**, always. Two
   policies scoring 71 are not comparable if one used no defaults and the other
   used four.

Sum insured is assumed ₹5,00,000 for every policy (Track B's parse records this
as an assumption with confidence 0), so it is a constant across the comparison
and not a source of difference.

---

## 3. The standard claim basket

Twelve claims, fixed here before scoring. Chosen to span the mechanisms that
actually decide Indian health settlements, not to be representative of claim
frequency.

Costs are from the PMJAY and CGHS schedules in `data/reference/` where a
matching procedure exists, otherwise stated as an assumption.

**Room rates are absolute rupee amounts, identical for every policy.**
See the amendment note below for why.

| # | Claim | Cost | Days | Room / day | Tests |
|---|---|---|---|---|---|
| 1 | Planned surgery, private room, metro | ₹2,50,000 | 4 | ₹5,000 | the base case |
| 2 | Same, in a dearer room | ₹2,50,000 | 4 | ₹10,000 | proportionate deduction |
| 3 | ICU, 7 days | ₹4,50,000 | 7 | ₹10,000 (ICU) | ICU sub-limit, if any |
| 4 | Cataract, day care | ₹45,000 | 1 | ₹5,000 | day-care cover and sub-limits |
| 5 | Maternity, normal delivery | ₹85,000 | 3 | ₹5,000 | maternity cover, usually excluded |
| 6 | Pre-existing condition, 24 months in | ₹1,20,000 | 3 | ₹5,000 | PED waiting period (usually 36 months → repudiated) |
| 7 | Pre-existing condition, 48 months in | ₹1,20,000 | 3 | ₹5,000 | the same claim past the waiting period |
| 8 | High value, near the sum insured | ₹4,80,000 | 6 | ₹5,000 | the sum-insured cap |
| 9 | High value, above the sum insured | ₹7,50,000 | 8 | ₹5,000 | what happens past the cap |
| 10 | Accident, emergency admission | ₹1,80,000 | 4 | ₹5,000 | accident cover, initial waiting-period waiver |
| 11 | Knee replacement, implant-heavy | ₹3,20,000 | 5 | ₹5,000 | implant sub-limits and proportionate exemption |
| 12 | Short admission, 1 night, investigation-heavy | ₹55,000 | 1 | ₹5,000 | the 24-hour rule and non-payables |

### Amendment, 14 October 2026: room rates are absolute, not relative

The basket originally set each claim's room rate as a **multiple of the
policy's own entitlement** — "at entitlement", "2× entitlement". A metamorphic
test (§5.2, *a tighter room cap never raises the coverage score*) failed and was
right to: a policy with a 0.5% cap scored **80.8** against **79.5** for one with
a 2% cap.

The cause was the basket, not the engine. Scaling the room rate to each
policy's entitlement means a stingy policy is scored on a **cheaper hospital
stay** than a generous one — its room costs less, so its bill is smaller, so the
share paid comes out higher. The claims were not standard across policies, and
the score rewarded a tight cap, which is the opposite of what a policyholder
experiences.

A standard basket has to mean *the same hospital bill for every policy*. Room
rates are therefore fixed in rupees, at ₹5,000 a day — 1% of the ₹5,00,000 sum
insured, the market-typical entitlement — with claim 2 at ₹10,000 to exercise
the upgrade. A policy with a 0.5% cap now faces real room excess on every claim
and scores worse, correctly.

All scores were recomputed from scratch after this change. The figures in
`reports/V1_scores.md` are the post-amendment ones.

Every claim uses the same bill composition as V0 (`BILL_SHAPE`), which was
built to match the itemised bills in the award corpus.

**Scored at:** sum insured ₹5,00,000, metro tier, policy in its 4th year
(so the initial 30-day and most 24-month waiting periods are served, and the
36-month PED period is not — which is what claim 6 tests).

---

## 4. Conservative defaults for unknown fields

Applied only to policies that pass the room-rule gate in §2. Each is the
**market-typical** value, chosen to avoid flattering a silent document.

| Field | Default when not stated | Why this value |
|---|---|---|
| Co-pay | 0% | The engine's own behaviour, and the honest reading: a document that does not impose a co-pay cannot be assumed to have one. The alternative would invent a deduction |
| Deductible | none | As above |
| Proportionate deduction | **applies** | The conservative direction. It is the market norm in Indian retail health, and assuming it does *not* apply would score a silent policy as if it had an unusual carve-out |
| Heads exempt from proportionate deduction | **none exempt** | Conservative. The common carve-out (pharmacy, consumables, implants) is a benefit; a document that does not state it does not get credit for it |
| Sub-limits | none | Cannot be invented |
| Waiting periods | initial 30 days, PED 36 months, specific disease 24 months | The IRDAI standard exclusion maxima (Excl01, Excl02, Excl03). A policy may be better; none may be worse |

The direction is consistent: **silence is never rewarded**. Where a default
could go either way, the one that does not flatter the document is taken, and
the response says which defaults were used.

---

## 5. Required checks on the scores

Run in `tests/test_scores.py`; failures block the slice.

1. Adding a co-pay never raises the coverage score.
2. Adding or tightening a room-rent cap never raises it.
3. Raising the sum insured never lowers it.
4. Removing a flagged clause never lowers the clarity score.
5. Both scores stay within [0, 100] for all 133 specs.
6. A policy with no room rule gets `coverage: null`, never 0 — a missing score
   and a terrible score are different facts.
7. Ranking stability: Kendall's tau between the published ranking and (a) a
   second basket, (b) weights perturbed ±25%. Reported, not thresholded, in
   `reports/V1_scores.md`.

---

## 6. The wording that must appear on screen

> These scores describe the wording and the money paid on a standard set of
> claims. They are not a recommendation to buy or not buy a policy.

And next to any coverage score computed with defaults:

> Computed with N assumed value(s) because the document does not state them.
