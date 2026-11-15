# B7 steps 2–3: reader comparison and end to end (design, fixed before any reading)

Track B, 16 Nov 2026. Benchmark: `data/benchmarks/b7/cases.json` (200
synthetic cases, built at `12cc5fc`; 600 PNGs in the data checkout,
`data/processed/b7/images/`, sha256 per image in the case file). **Every
result is synthetic.**

## Arms

| Arm | Reader | Cost | Status |
|---|---|---|---|
| `truth` | The generator's own lines (no reading). The ceiling: isolates the audit from reading errors | $0 | run now |
| `ocr_rules` | RapidOCR 1.4.4 (CPU) → rows grouped after undoing tilt (`bima.bills.reader`) → Track A's rule-based line reader (`bima.bills.lines.parse_bill_text`). What A4 ships today | $0 | run now |
| `ocr_llm` × 2 models | Same OCR text → an LLM structures it into lines (JSON) | ≈ $3 | **waits for a budget line** (Report 4, question 3) |
| `vision_llm` × 2 models | The image goes straight to a vision LLM, which returns lines | ≈ $3 | **waits for a budget line** |

No arm is tuned on these images: every reader is used as committed. The
LLM arms will use one fixed prompt, written into this note before their
first call.

## Units and n

200 cases × 3 scan qualities = 600 readings per arm. Independent units are
the 200 cases (the three images of a case share a bill); intervals are
cluster-bootstrapped by case (10,000 resamples) or Wilson by quality.
n is fixed by the benchmark, so no power calculation chooses it; with 200
cases, a rate near 0.8 carries a 95% interval of about ±0.06.

## Metrics (per arm, per quality)

1. **Line recall:** true lines found with the exact amount and description
   similarity ≥ 0.8 (R7's rule, also A4's).
2. **Head accuracy:** among payable lines found, the charge head is right.
3. **Spurious lines:** lines read that match no true line.
4. **Reconciliation pass:** the lines read add up (±₹1) to the total read
   from the bill.
5. **Latency:** seconds per image, wall clock, this machine (CPU), reported
   with the machine.
6. **Payable exact (end to end):** the engine's payable on the lines read
   equals the engine's payable on the true lines (both through
   `bima.claims.audit`'s line conversion, so non-payable status comes from
   the IRDAI table in both). Isolates the reader's effect on the rupees.
7. **Wrongful-deduction detection (end to end):** the letter's deductions
   go through `bima.claims.audit.compare`; a deduction is *flagged* when its
   verdict is `not_supported`. Precision and recall against the injected
   wrongful deductions (87 letters, 103 injections), and for clean letters
   the rate of false flags.
8. **Amount-owed error:** |owed computed − owed true| in rupees, mean and
   share exact (±₹1).

**Primary metric:** line recall on `poor` images, `ocr_rules` v. each LLM
arm, paired by case (McNemar on "all lines found", BH within B7).

## What would weaken the recommendation

* If `ocr_rules` is within 0.05 of the best LLM arm on poor-image recall and
  end-to-end payable exact, the recommendation is to keep the free reader.
* If the `truth` arm itself misses wrongful deductions, those misses are the
  audit's, not the reader's, and are reported separately.

## Commands

```
BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm truth
BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm ocr_rules --resume
python scripts/run_b7_readers.py --summarise
```

## Amendment, 16 Nov 2026 (before any LLM reader; the OCR arm had read 169 images and was stopped)

**Why.** The ceiling arm (true lines) scored the audit at wrongful-deduction
precision 0.50 against the v1 letters. Cause: v1 letters were priced by the
engine on the generator's own non-payable flags, while the audit re-derives
them from IRDAI's list, and the generator bills some IRDAI items as payable
("Oxygen mask adult"). In 92 of 200 cases the v1 letter's correct payable
differed from the engine on the same bill, so correct co-pays, deductibles and
caps looked like over-deductions. This is an answer-key defect, not a reader
or audit result.

**What changes.**
1. **Letters v2** (`scripts/build_b7_letters_v2.py` →
   `data/benchmarks/b7/letters_v2.json`, sha256 `a56ea829…2ac3`): same
   cases, bills and images; each letter re-priced by the engine on the claim
   whose lines went through `bima.claims.audit`'s conversion; the v1
   letter's realised injection types, in order; injected amounts from a
   per-case stream (seed 20261116 + case number). 114 clean letters, 69
   wrongful deductions (2 of v1's injections could not be realised).
2. **Reading and scoring are separate steps.** Readings store the lines
   read; `--summarise --letters v2` scores them. The primary end-to-end
   results use letters v2; v1 is kept and can be scored the same way.
3. The 169 OCR readings made before this change are kept as
   `runs/b7/ocr_rules.v1_partial.rows.jsonl` (they lacked the stored lines);
   the OCR arm restarts from the beginning.

**Ceiling arm on v2** (true lines; this is the audit alone): precision
1.00 [0.92, 1.00], recall 0.65 [0.53, 0.75] (45 of 69); every miss is a
"consumables excluded" deduction the audit marks unclear because the insurer
did not name the items; owed exact 200/200.

## Amendment 2, 16 Nov 2026: the LLM arms, fixed before their first call

**Arms** (cap `B7_readers`, $6; every call through the ledger):

| Arm | Input | Model |
|---|---|---|
| `ocr_llm_haiku55` | the OCR text stored by `ocr_rules` (same reading, no second OCR) | Claude Haiku 5.5, Message Batches, default effort |
| `ocr_llm_flashlite` | same | Gemini 2.5 Flash-Lite via OpenRouter, temperature 0 |
| `vision_haiku55` | the PNG itself | Claude Haiku 5.5, Message Batches (chunks of 50 images) |
| `vision_flashlite` | the PNG itself | Gemini 2.5 Flash-Lite via OpenRouter, temperature 0 |

Estimated about $1.80 for all four (measured prices in the ledger). If at
least $3.50 is left afterwards, one more arm: `vision_sonnet55` (Claude Sonnet
5.5, poor images only, 200 calls), decided by that rule and nothing else.

**The prompt (identical for every arm; for OCR arms the text follows it, for
vision arms the image is attached):**

> You are reading a hospital bill. List every charge line on it, in order.
> For each line give the description exactly as printed and the amount in
> rupees as a number. Do not include subtotals, totals, taxes shown as
> totals, advances, deposits or discounts as lines. Also give the bill's
> printed grand total. Reply with JSON only, in this form:
> {"lines": [{"description": "...", "amount": 1234.50}], "total": 56789.00}
> If a value cannot be read, leave the line out rather than guess.

**Scoring is unchanged.** The model's lines go through the same scorer; each
line's charge head comes from `bima.bills.lines.classify_head`, as for the
rule reader, so arms differ only in reading. Reconciliation compares the sum
of lines with the model's own "total" (±₹1). A reply that is not valid JSON
counts as a bill with no lines read.
