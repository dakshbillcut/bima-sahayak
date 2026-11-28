# B3 design amendment RP: Fable 5.2 chain-of-thought and structured JSON on the test set

Examiner review, 28 Nov 2026 (findings C4, G2, addendum O1a). Written and committed **before the
first paid call**. It amends `reports/B3_design.md` (a matching "Amendment, 28 Nov 2026" section is
added there, in that file's convention). Synthetic claims only.

## Why

Table 7.1 of the submitted report shows Fable 5.2 with PAL only. Fable 5.2 ran direct and PAL on
the 300-claim test (`results/b3_reserve_fable52.json`, 11 Nov); it never ran chain-of-thought
(CoT) or structured JSON, so the model × method grid has 22 of 24 cells. The owner asked for both
missing arms (`REPORT_REVIEW_ADDENDUM.md` §1a), so every frontier model has all four methods.

## What runs

| Arm | Set | Model | Method | Runs | Effort | Ledger task |
|---|---|---|---|---|---|---|
| review_fable52_llm_cot | test (300) | claude-fable-5-2 | llm_cot | 1 (run 0) | default | R_review |
| review_fable52_llm_structured | test (300) | claude-fable-5-2 | llm_structured | 1 (run 0) | default | R_review |

Runner: `scripts/run_b3_review.py` (tests `tests/test_run_b3_review.py`). Requests are those of
every other B3 arm (`scripts/run_b3.py`): the unchanged `deduction_a1` SYSTEM prompt, variant 0,
no temperature (the 5-generation models refuse it), the model's default output ceiling (16,000),
default effort, one request per claim through Message Batches at half price.

**The sheet.** Since 28 Nov (`2d9d38c`) `describe_policy` states the medical match by default.
The B3 arms of 11-12 Nov saw the keyword sheet. The new arms use
`prompt_for(..., sheet="keyword_b3")` (commit `9ad011b`), which reproduces all 1,200 B3 test
prompts of git `3b15a9f` (the commit of the Fable 5.2 run) byte for byte:
SHA-256 `ba93a492...948412`, pinned in `tests/test_describe_b3.py`. Checked once more against the
stored runs with the free token-count endpoint on 10 claims (8 drawn with seed 20261128, plus
00093 and 00597): 30 of 30 input-token counts equal the stored rows (PAL v. the Fable 5.2 rows;
CoT and structured v. the Opus 5.5 rows, which share Fable 5.2's tokenizer).

**The keys.** `run_b3.load` stops when today's engine moves a frozen key; today's engine moves 39
test keys (36 by the ambulance rule, L8(b); 8 by the medical match; 5 by both). As the 27 and 28 Nov sections of
`reports/B3_results.md` decided, the keys stay frozen. The runner checks instead that the
frozen-key semantics of `scripts/b3_rekey_medical.py` (ambulance as before L8(b), keyword match)
reproduce all 300 frozen keys, and that `test.json` still matches its lock in `results/b3_sets.json`;
it stops otherwise. Truth in the run file is v1. `scripts/b3_review_grid.py` scores every arm on
v1, v2_wait (current) and v2_both (with the caveat that the sheets the models saw gave a keyword
sub-limit rule), with and without the 36 ambulance-rule-ambiguous claims and the 11 answer-key
audit flags, as for the other arms.

## Estimate (before any call)

Input tokens are Opus 5.5's on the same prompts (same tokenizer, verified above): CoT 463,508,
structured 498,008. Output tokens are Opus 5.5's on the same method times the Fable 5.2 / Opus 5.5
output ratio measured on the two methods both ran: 1.150 (direct) and 1.368 (PAL). Price
$8 / $40 per million tokens, half price in batches (`anthropic_direct.PRICES`, `BATCH_DISCOUNT`).

| Arm | Calls | Input $ | Estimate (ratio 1.150 to 1.368) |
|---|---|---|---|
| Fable 5.2 CoT | 300 | 1.85 | **$11.68 to $13.54** |
| Fable 5.2 structured | 300 | 1.99 | **$9.97 to $11.49** |
| Both | 600 | 3.84 | **$21.65 to $25.03** |

For comparison, the measured Fable 5.2 runs cost $4.07 (direct) and $11.85 (PAL), and the
addendum's guess was "$10 to $20 together". The estimate for both arms is above the lead's $20
stop and can reach the $25 cap, so both arms together do not fit.

## Stop rule (fixed now)

1. CoT runs first (the more commonly reported method of the two). It starts only if
   `R_review committed + 13.54 <= 20.00`.
2. After CoT, structured starts only if `R_review committed + E <= 20.00`, where
   `E = 1.99 + 347,109 × r × $40/M × 0.5` and `r` is the Fable 5.2 / Opus 5.5 output ratio
   measured on the CoT arm. The $25 cap stays the hard limit (the ledger refuses a reservation
   above it). If structured does not start, it is reported as not run, with its estimate, and the
   owner decides.
3. Nothing else is charged to `R_review` by this agent. No retries of a finished batch.

## Analysis (fixed now)

* Per arm: exact match within Rs 1 (Wilson 95%), per stratum, catastrophic errors (more than 10%
  off the key, or unparsed), MAE in rupees over parsed answers, tokens, cost, cost per claim
  (run cost / 300), calls. Per-request latency is not available from Message Batches; the batch
  turnaround (created to ended) is recorded and labelled as such.
* McNemar (paired, exact binomial below 25 discordant pairs, else continuity-corrected chi-square),
  per method, every model pair, BH across the family: (a) the published 50-pair family without the
  new arms, which must reproduce 43 (v1) and 45 (v2_wait) significant pairs; (b) the extended family
  with the new arms, reported separately.
* Within-model method comparisons: PAL v. direct for each of the six models (BH across the six);
  Fable 5.2 PAL v. Fable 5.2 direct is one of these (no new calls). With the new arms, all six
  pairs of Fable 5.2's four methods (BH across the six).
* No "best" label: a difference is described as a difference only where the paired test supports it.

## Outcome of the paid runs (added after them)

* **CoT ran** (`msgbatch_019qbrvMrXk2woCNFQ1Lj3uv`, 300 calls, 0 errors): $10.3801, below its
  estimate ($11.68 to $13.54); measured Fable 5.2 / Opus 5.5 output ratio 0.9979. Input tokens
  463,508, equal to Opus 5.5's CoT input on the same prompts, as expected.
* **Structured passed the stop rule** (`10.38 + 8.92 = 19.30 <= 20.00`, with `r = 0.9979`) **but did
  not run**: the batch submission was refused with HTTP 400, "Your credit balance is too low to
  access the Anthropic API". Nothing was billed; the $8.92 reservation was cancelled in the ledger.
  A later free token-count request got the same answer. Running it needs the owner to add API
  credit; the estimate stays $8.92 (measured ratio) to $11.49 (pre-registered upper).

## Addendum (lead's request, 28 Nov): timed sub-run, standard API. Not run

Lead: if at least $6 remains under the $20 stop, time 30 seeded test claims through the standard
(non-batch) API, in this order, stopping when the margin would drop below $2: Fable 5.2 direct,
Opus 5.5 PAL, Sonnet 5.5 direct, Haiku 5.5 structured, Haiku 4.5 PAL; same prompts and settings;
median and p90 wall-clock seconds per claim and cost at standard prices.

Estimate (standard price = 2 x the measured batch cost per claim, x 30 claims): Fable 5.2 direct
$0.81, Opus 5.5 PAL $0.92, Sonnet 5.5 direct $0.26, Haiku 5.5 structured $0.04, Haiku 4.5 PAL
$0.21; **$2.25 in all**, against a margin of $9.62 ($20 - $10.38). The budget allows it, but the API
account has no credit, so it was **not run**. Seconds per LLM claim stay "not recorded" for B3
(Message Batches give no per-request latency).
