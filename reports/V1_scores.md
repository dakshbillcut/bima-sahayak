# V1 — policy issues and scores

Track A, 14 October 2026. Definitions and weights: `docs/SCORES.md`, committed
before any score was computed. Code: `src/bima/scoring/`. Results:
`results/v1_scores.json`, `results/v1_detector_precision.json`.

```
python scripts/check_detector_precision.py 211   # ~6 min, no API
python scripts/run_policy_scores.py              # ~4 min, no API
python -m pytest tests/test_scores.py            # 28 tests
```

> **Restated 27 November 2026 (owner decision L6): the headline population
> is the 110 standalone hospitalisation products**, with 130 kept as
> "parsed" (`reports/L6_library_restated.md`). On the 110: clarity 110 / 110,
> mean **69.09**; coverage **32 / 110 (29.1%)**, mean **59.66** (37.4–80.0),
> 11 distinct scores, tau-b v. basket B +0.921; no findable definitions
> section 78 / 110 (70.9%). On all 130: clarity mean 69.24, coverage 35 / 130,
> mean 60.83. Care Heart's coverage moved 64.5 → 71.6 when its misread 10%
> co-pay was fixed. `results/v1_scores.json` now holds `summary` (110) and
> `summary_all_parsed` (130). The 133-policy figures below are kept as
> written and are superseded.

**Headline (superseded, 133 specs): 133 policies get a clarity score, but only 35 get a coverage
score.** The other 98 do not state a room-rent rule anywhere in the wording,
and without it the largest single driver of an Indian health settlement is
unknown. They are reported as *coverage not available*, never as zero.

---

## 1. Detector precision, measured before anything was scored

`docs/SCORES.md` §1 says a detector counts toward the clarity score only after
50 of its hits are sampled at a fixed seed, labelled, and precision reported
with a Wilson interval; below 0.80 it is shown as "possible issue" and excluded.

Over **200 wording texts**, seed 20261014:

| Detector | Correct | Precision | 95% CI | Counts? |
|---|---|---|---|---|
| D1 undefined terms | 49/50 | **0.98** | [0.90, 1.00] | yes |
| D2 discretionary language | 50/50 | **1.00** | [0.93, 1.00] | yes |
| D3 dangling cross-references | 50/50 | **1.00** | [0.93, 1.00] | yes |
| D4 standard exclusion without its code | 50/50 | **1.00** | [0.93, 1.00] | yes |

### How they were labelled, and why these numbers are weaker than they look

I labelled them, **by rule, applied in code** — not by eye, case by case, which
would be unauditable and would drift toward whatever makes the detector look
good. Each rule is a second check on the same span, written out in
`scripts/check_detector_precision.py`.

The rules are not equally independent of the detectors, and that matters:

- **D3 and D4 are genuinely independent.** D3's rule asks whether the cited
  clause number has a heading anywhere in the document; D4's asks whether the
  exclusion's subject appears while its code does not. Neither re-runs the
  detector's own logic.
- **D1 is reasonably independent.** It re-checks the definitions block directly
  for the term, rather than trusting the detector's index.
- **D2 is close to tautological.** Its rule mostly confirms the pattern matched
  what the pattern was written to match, plus a check that the hit is not
  inside the definitions block. **Read its 1.00 as "the regex does what it
  says", not as "these are all real problems."**

This is weaker than human adjudication and is reported as such. It is stronger
than not checking, which was the alternative.

**A detour worth recording.** The first run of this check measured D2 at
**0.33 on three samples** and would have excluded it. Both numbers were wrong.
The sample was three because I ran on 40 documents; and the judging rule
rejected a hit whenever "means" appeared in the preceding 200 characters, on
the theory that it was inside a definition — but in a policy wording "means"
appears in every one of dozens of definitions, so the rule rejected correct
hits almost everywhere. The concern was real, the test for it was not. Locating
the definitions block directly fixed it.

---

## 2. Clarity, 133 of 133 scored

Mean **69.1**, range **28.0 – 97.0**.

| Finding | Policies affected (of 133) |
|---|---|
| No definitions section at all | **93** |
| At least one dangling cross-reference | 57 |
| Discretionary language | 49 |
| A standard exclusion restated without its code | 48 |
| Reference chains of depth ≥ 3 | 41 |
| Undefined terms used more than once | 40 |

**93 of 133 wordings have no definitions section this parser can find.** That is
the single largest penalty and the most common one. Some of those are extraction
failures on scanned documents rather than genuinely undefined policies, and the
score cannot tell the difference — see §5.

### By insurer

| Insurer | Policies | Mean clarity |
|---|---|---|
| Star Health | 41 | **78.1** |
| Aditya Birla Health | 15 | 67.5 |
| Care Health | 40 | 67.4 |
| Niva Bupa | 32 | 62.9 |
| ManipalCigna | 1 | 54.0 |
| Oriental | 4 | 53.0 |

ManipalCigna's 54.0 is **one document** and Oriental's 53.0 is four. Those two
rows should not be read as statements about the insurer. The spread *within*
Niva Bupa — from 28.0 to 97.0 — is larger than the spread between most
insurers' means, which is the more useful observation.

### Ranking stability

With each component's weight perturbed independently within ±25%, over 20
draws: **Kendall tau-b 0.835 to 0.981, median 0.916.** The ranking is not an
artefact of the exact weights.

An earlier version of this check scaled every weight by one common factor and
reported a perfect +1.000. That tested nothing: scaling all penalties by the
same number is a monotone transform of the total and cannot reorder anything.

---

## 3. Coverage, 35 of 133 scored

> **Amendment, 16 November 2026 (owner's decision): the coverage score now
> applies each policy's own exclusions.** Until then every scored policy was
> built with an empty exclusion list, so the basket's maternity claim was
> paid on policies that exclude maternity (`reports/A0_engine_fixes.md` §5).
> The policy's maternity waiting period is carried with the exclusions, since
> it is what lifts Excl18 on a policy that covers maternity.
>
> **24 of the 35 scores moved, every one through the maternity claim
> (Excl18), each down by 4.0 to 8.4 points.** Mean **65.4 → 60.6**; range
> **41.4 – 84.1 → 37.4 – 84.1**; distinct scores **8 → 12**; Kendall tau-b
> against basket B (which has no maternity claim, so its scores do not move)
> **+0.976 → +0.930**. Clarity scores are untouched. Before the change the
> scores were re-run on Track B's parser fixes (`c256ee2`) and moved
> nothing, so the whole difference is the exclusions. The 24, with old and
> new scores: `reports/V1_exclusions_amendment.md`. The figures below this
> box are the pre-amendment ones and are kept as written.

Mean **65.4**, range **41.4 – 84.1**, mean **3.54 assumed fields** per scored
policy.

### Why 98 policies have no coverage score

They do not state a room-rent rule. Track B's parse fills that field on 26% of
wordings, because in most products the room entitlement lives on the policy
schedule, which insurers do not publish.

The alternative — treat absent as "no cap" — would have the engine apply no
room limit and no proportionate deduction, and the policy would score **better
for saying less**. That inverts the entire purpose, so the gate exists and those
policies return `coverage: null` with a reason.

### The score barely discriminates, and that is the finding

**8 distinct coverage scores across 35 policies.** With 3.54 of roughly five
engine-relevant fields filled by default, the score is close to a function of
the room cap alone.

Kendall tau-b against the second basket is **+0.976**, which looks like
robustness and is better read as a symptom: two quite different baskets rank
the policies almost identically because there is only one variable doing work.

> **Do not present the coverage score as a comparison between products.** On
> this data it mostly compares room caps. The per-claim rupee figures, which
> are always shown beside it, carry far more information than the score does.

### A worked basket (Care Health, coverage 60.0)

| Claim | Bill | Policy pays | Share |
|---|---|---|---|
| Planned surgery, private room | ₹3,32,500 | ₹1,99,500 | 0.60 |
| **Same surgery, dearer room** | ₹3,52,500 | **₹1,05,750** | **0.30** |
| ICU, seven days | ₹6,32,500 | ₹3,79,500 | 0.60 |
| Pre-existing, 24 months in | ₹1,65,000 | **₹0** | **0.00** (repudiated) |
| Pre-existing, 48 months in | ₹1,65,000 | ₹99,000 | 0.60 |
| High value, above the sum insured | ₹9,77,500 | ₹5,00,000 | 0.51 |

The second row is the product's whole argument in one line: the same operation,
in a dearer room, and the policy pays **half**.

---

## 4. A design flaw the tests caught

`docs/SCORES.md` §5.2 requires that a tighter room cap never raises the
coverage score. It failed: a 0.5% cap scored **80.8** against **79.5** for a 2%
cap.

The cause was the basket, not the engine. Each claim's room rate was set as a
*multiple of that policy's own entitlement*, so a stingy policy was scored on a
**cheaper hospital stay** — smaller room charge, smaller bill, higher share
paid. The claims were not standard across policies, and the score rewarded a
tight cap, which is the opposite of what a policyholder experiences.

A standard basket has to mean the same hospital bill for every policy. Room
rates are now absolute: ₹5,000 a day, with the upgrade claim at ₹10,000. The
amendment is recorded in `docs/SCORES.md` §3 and was committed **before** the
code changed and before anything was recomputed, as that file's own rule
requires.

Effect: coverage mean fell from 74.8 to **65.4**, and tau-b against basket B
fell from a degenerate +1.000 to **+0.976**.

---

## 5. Limitations

1. **The coverage score discriminates weakly** (§3). Eight distinct values
   across 35 policies.
2. **"No definitions section" conflates two things**: a document that genuinely
   has none, and one whose definitions did not survive text extraction. 93
   policies carry this penalty and the score cannot separate them.
3. **D2's precision check is close to tautological** (§1). Its 1.00 should not
   be read as "every hit is a real problem".
4. **Sum insured is assumed ₹5,00,000 for every policy**, as Track B's parse
   records with confidence 0. It is constant across the comparison, so it does
   not distort ranking, but no score here reflects the cover a buyer would
   actually choose.
5. **Two insurers are represented by one and four documents.** Their means are
   in the table because omitting them would be worse, but they carry no weight.
6. **Nothing here measures claims behaviour.** A clearly drafted policy from an
   insurer that pays slowly scores well. W1's scorecard is where behaviour goes.

---

## 6. What the paper can take from this

| Claim | Figure |
|---|---|
| Health wordings with no findable definitions section | **93 of 133 (69.9%)** |
| Wordings with at least one dangling cross-reference | **57 of 133 (42.9%)** |
| Wordings with discretionary language | **49 of 133 (36.8%)** |
| Wordings restating a standard exclusion without its code | **48 of 133 (36.1%)** |
| Wordings that state a room-rent rule at all | **35 of 133 (26.3%)** |
| Clarity ranking stability, weights ±25%, 20 draws | tau-b 0.835–0.981, median **0.916** |

The last row of the first group is the one worth leading with. **Three quarters
of health policy wordings do not tell the reader their room-rent entitlement**,
which is the clause that most often decides what a claim pays.
