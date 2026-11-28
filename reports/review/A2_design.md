# A2 design: running the settlement engine on real health Ombudsman awards

Pre-specified analysis plan for examiner finding A2, committed before any sampled award is read.
Agent RAW, branch `lead/rawards`, 28 Nov 2026. No paid API call. No LLM is used as a checker:
fields are read by the agent and every field carries a verbatim quote that a script checks is a
substring of the award text.

## Question

Can the deterministic engine (`bima.engine.claims.adjudicate`) be run on real health Ombudsman
awards, and when it can, does its figure for the disputed deduction agree with the insurer's
figure and with the Ombudsman's awarded figure?

## Sampling frame

- All records with `line == "health"` in the de-duplicated corpus: `data/processed/awards.jsonl`
  (sha256 prefix `ec1a909cc828aad9`) and `data/processed/awards_recent.jsonl` (`a305f9ac4b954fda`).
  Expected size 3,254 (K0 in `reports/HEADLINE_NUMBERS.md`). Units are `award_id`s, sorted.
- Deduction-mention subset D: health awards whose `full_text` matches, case-insensitively,
  `room\s*-?\s*rent|proportionat|co-?\s*pay|sub-?\s*limit|capping|customary|non-?\s*payable|deduct`.
  These are the awards most likely to concern a deduction the engine computes.

## Sample (seed 20261128, Python `random.Random`, `scripts/a2_draw_award_sample.py`)

- **S1, corpus-wide:** 30 awards, simple random sample without replacement from all health
  awards (`Random(20261128).sample`). Estimates the share of the corpus that is reconstructible.
- **S2, deduction-mention:** 20 awards, simple random sample from D minus S1
  (`Random(20261129).sample`). Gives the engine its best chance.
- **S3, extension (conditional):** only if S1 + S2 together give fewer than 10 awards in class (a)
  or (b), draw 30 more from D minus S1 minus S2 (`Random(20261130).sample`, `--extend`). Reported
  separately. No other extension; no award is replaced or dropped after it is drawn.

The draw writes award IDs only (`results/a2_award_sample.json`), committed before reading.

## Per-award record (`data/manual/a2_awards/extraction.json`)

For each sampled award, from its own text: sum insured; claimed amount; amount paid or offered by
the insurer; deduction heads and amounts; room rent charged and eligible room rent or category;
days (stay, ICU); policy name, UIN, insurer; inception and admission dates (waiting periods);
diagnosis; the insurer's ground; the Ombudsman's ruling; the awarded amount. Each recorded value
has a verbatim quote. A regex pass (`scripts/a2_awards_engine_check.py`) lists every rupee figure,
percentage, date and UIN-shaped string with context, and checks every quote is in the text.
Fields the award does not state are recorded as `null` ("not stated"), never inferred.

## Classes

- **(a) sufficient:** the award states every input the engine needs to compute the disputed
  deduction: for proportionate deduction, the room rent charged, the eligible rent (or the sum
  insured and the percent), the days and the associated-charge amounts; for a co-pay, the percent
  and the base; for a sub-limit, the cap (or percent and sum insured) and the claimed amount; for
  non-payable items, the item amounts; for the sum-insured cap, the sum insured and the claim.
- **(b) partially sufficient:** one deduction can be isolated and recomputed from the award's
  figures, but the whole bill cannot (no itemised bill), so only that deduction is compared.
  A waiting-period gate that can be run from stated dates and periods, given the Ombudsman's
  finding of fact on the condition, is recorded as (b-gate) and reported apart from money checks.
- **(c) not reconstructible**, with one main reason from: c1 dispute is a question of fact or
  medical judgement (non-disclosure, PED, medical necessity, fraud), with no computation in
  dispute; c2 procedural (late intimation or submission, documents); c3 amounts in dispute but no
  bill heads, rates or policy terms to recompute them; c4 outcome or figures not stated (summary
  digest, settled or withdrawn); c5 not an in-patient indemnity claim (travel, personal accident,
  critical illness, group scheme terms, other); c6 text unusable (garbled, several awards merged).

## Engine runs

For every (a) award and every (b) award with an isolated deduction: match the policy to the
130-spec library (`data/policy_specs/wordings`) by UIN, then by insurer plus product name. Say
when it is not in the library (expected for most: the awards concern 2010s PSU Mediclaim
versions). When unmatched, build an **award-stated spec** containing only the terms the award
quotes (the rest absent). Build the `ClaimInput` from the award's figures only. Run `adjudicate`
(or for (b), the single relevant engine stage through `adjudicate` on the isolated lines). Record
the engine's deduction and payable.

## Comparisons and statistics

- Primary: engine figure for the disputed deduction (or payable) agrees with the insurer's figure
  within Rs 1. Secondary: agrees with the Ombudsman's awarded figure within Rs 1.
- Counts with 95% Wilson intervals (`bima.eval.stats.wilson`); n is the number of engine runs.
- Every disagreement listed with the award quote and one driver: missing input, policy version,
  Ombudsman discretion or ex-gratia, regulatory override, engine rule difference, other.
- Class counts (a), (b), (b-gate), (c by reason) reported per stratum with Wilson intervals; S1
  estimates the corpus share, S2 is the deduction-mention share.
- If fewer than about 10 awards are reconstructible, that is the finding, with exact counts by
  reason.

## Outputs

`results/a2_awards_engine_check.json` (via `bima.runprov.write_json`, seed and input hashes),
`reports/A2_awards_engine_check.md`, `reports/review/RAW.md` (paper edits for Sections 3, 7.2, 8,
9 and 11 where ground truth is discussed).
