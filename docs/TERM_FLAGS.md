# Terms to watch (A3): definitions

Fixed on 16 November 2026, **before any flag is computed**. Changes go below
the line at the end, dated, with the reason.

The "terms to watch" view shows three kinds of flag for a policy. Each carries
the clause (document, page, quote), the reason in plain words, and evidence.
None of them is a recommendation.

## 1. Unfavourable terms, compared with the market (deterministic)

**Population.** The 133 parsed health PolicySpecs (`data/policy_specs/wordings/`)
less the 10 that are not in-patient indemnity products (travel 2, personal
accident 2, outpatient-only 4, surrogacy 1, plus one more outpatient wording;
listed in `reports/V1_step1_parse.md`): **123**. For each term, the comparison
set is the policies **that state the term**; its size N is shown with every
flag. A policy that does not state a term is never flagged on it, and the view
says "not stated" instead.

**Amendment, 28 Nov 2026 (owner decision, `OWNER_ANSWERS_28NOV.md` §5 item 2).** The population
is now the **110** standalone hospitalisation specs, the rows of `results/spec_product_lines.json`
with `category == "hospitalisation"` (L6), read by `bima.terms.market.population_files`. The
rule is unchanged. The 110 are a subset of the 123; on the 110 they share, no flag changes, and
18 of 110 policies carry a flag [0.106, 0.244] against 20 of 123 on the same specs, after the
re-parse of 28 Nov (`8c82b1c`); before it, 16 of 110 and 18 of 123
(`results/a3_market_flags_110.json`, `scripts/a3_market_on_110.py`).

**Rule.** A numeric term is flagged when the policy's value is **worse than at
least 75% of the N policies that state it** (strictly worse; ties are not
worse). The flag reads "worse than X% of the N policies we have that state
this", with X computed, not rounded up. A categorical term is flagged when the
policy is in the worse category and at least half of the N are in the better
one; it reads "X of the N policies we have do not have this".

| Term | Value compared | Worse means | Source field |
|---|---|---|---|
| Room rent cap | rupees a day at a sum insured of Rs 5,00,000 (percent of SI converted; "no limit" is best) | lower | `room_rent.normal_room` |
| ICU cap | as above | lower | `room_rent.icu` |
| Co-pay | percent, on every claim or above a stated age | higher | `co_pay` |
| Deductible | rupees | higher | `deductible` |
| Pre-existing disease wait | months | longer | `waiting_periods` (`ped`) |
| Specified-disease wait | months | longer | `waiting_periods` (`specific_disease`) |
| Initial wait | months (30 days = 1) | longer | `waiting_periods` (`initial`) |
| Maternity wait | months, where maternity is covered | longer | `waiting_periods` (`maternity`) |
| Disease-wise sub-limits | how many | more | `sub_limits` |
| Proportionate deduction scope | applies, with no heads exempted in the wording | categorical | `room_rent.proportionate_deduction_*` |
| Restoration | not available | categorical | `restoration_available` |
| Pre- / post-hospitalisation cover | days | fewer | `pre_/post_hospitalisation_days` |

**Not compared, because the schema has no field for them:** consumables cover
(beyond the IRDAI non-payable list) and modern-treatment limits. The plan names
both; they are listed as gaps rather than guessed from text.

## 2. Dicey wording (model, Track B's B6)

* **Model.** B6's ModernBERT-large clause classifier, the **mean probability
  of the five trained seeds** (`models/b6/ModernBERT-large-s0..s4` in Track B's
  worktree), over every distinct clause text of the 133 documents. The mean is
  chosen here, before any threshold is computed, so no seed is picked by score.
* **Threshold, provisional.** For each flag, the lowest threshold (in steps of
  0.01, from 0.50) at which **precision on silver-dev is at least the target**,
  with at least 10 predictions above it. The target is one config value,
  `precision_target` in `configs/term_flags.json`, **0.80**. Silver-dev labels
  are two models' agreement, not people's; when the human gold labels (C4)
  exist, the threshold is re-derived on them by changing `threshold_set` in the
  same file, and nothing else.
* **Display.** Probability at or above the threshold: shown as a flag, with
  "provisional". From 0.50 up to the threshold: "possible". Below 0.50: not
  shown. A flag with no threshold meeting the target is shown only as
  "possible". `conflicting` has no silver-dev positives and is not shown.
* **Not available for an uploaded wording** in the offline demo (the model is
  1.5 GB and needs a GPU to run in reasonable time); the view says so.

## 3. Dispute evidence (Track B's B6)

From `results/b6_dispute_evidence.json`: for each award ground, how many health
complaints mention it, how many were decided, and the share decided for the
policyholder, with a Wilson interval. A ground is attached to a flag through
B6's `term_flags_proposed` mapping, and to the market terms as follows:
room rent cap and proportionate scope → `room_rent_proportionate`; waits →
`waiting_period` (and `pre_existing_disease` for the PED wait); sub-limits →
`sub_limit`. Caveats shown with every number: grounds are regex mentions over
the whole award, not the ground relied on; outcomes are rule-derived.

**Award text in the app is redacted** with `bima.privacy.redact.redact_award`
(owner's decision, 16 Nov 2026), with a "names removed" note, although the
published dataset keeps names.

---

Amendments (dated, with reasons) go below this line.

* **27 Nov 2026, §2 thresholds now from the human labels (lead prompt 2.4 items 2 and 5;
  method in `reports/B6_dicey_terms.md` §2.2, committed before computing).** `threshold_set`
  is `human_cv`: per flag, the same rule (lowest t from 0.50 with precision >= 0.80 and >= 10
  clauses above) applied to all 300 human-labelled clauses (interim gold: Daksh and Amey agree;
  the adjudicated labels once they exist), chosen by 5-fold cross-validation grouped by document
  rather than on the 102-clause dev split. A flag is shown as a **flag**, without "provisional",
  only where the 95% bootstrap interval of out-of-fold precision is above 0.80 both on the sample
  and stratum-weighted to the library; **every other flag is shown only as "possible"** and keeps
  "provisional". The thresholds and their evidence are written into `configs/term_flags.json`
  (`flags`) by `scripts/b6_thresholds_to_config.py`. Reason: the silver-dev thresholds were set on
  two models' agreement, and the human labels show those models are far less precise than they
  agree (`reports/B6_dicey_terms.md`). The model is the retrained one of B6 item 3 (silver labels
  relabelled for "directly or indirectly", `docs/TERM_LABELS.md` Changes, 27 Nov).
