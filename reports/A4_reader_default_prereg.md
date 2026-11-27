# A4 image path with the new default reader: pre-registration (27 Nov 2026)

Written and committed before any paid call. Every bill is synthetic.

## What is measured

The A4 claim understander's image path, end to end (`scripts/eval_a4_claims.py
--images`), on the image set A4 already reported (section 5.4 of
`reports/A4_claim_understander.md`): the first 20 test cases, C061 to C080,
each rendered by R7's renderer and degraded to clean, scan and poor, 60
images. The renders are deterministic (seeded by case number), so they are
the same images A4 reported. The confirmation step is not simulated: lines go
to the engine as read.

Two readers, one run each, nothing tuned on these images:

| Arm | Reader | Cost |
|---|---|---|
| `vision` | Gemini 2.5 Flash-Lite on the image (`bima.bills.vision`): B7's prompt word for word, temperature 0, heads from `classify_head` | paid |
| `ocr` | RapidOCR 1.4.4 + rules, with the three word-join fixes of 27 Nov (`classify_head`, the IRDAI matcher in the audit, glued totals) | free |

The recorded baseline is A4's OCR run of 11 Nov (payout exact 5 / 3 / 4 of 20).
The word-join fixes were written from B7's failure examples, not from these
60 images, so the `ocr` arm is their first look at images they were not
written from (though the cases themselves were scored before, in A4 5.4).

**Primary:** policy-should-pay exact (within ₹0.01 of the second calculator),
by quality, with Wilson 95% intervals. **Secondary:** lines found, head
accuracy, reconciliation, wrongful-deduction recall and precision, amount
owed exact, readings that fell back from `vision` to OCR (and why), cost per
bill and seconds per bill.

n is fixed at 20 bills per quality by the existing set; intervals will be
wide (about ±0.2). No significance test is planned; the comparison is
descriptive.

## Spend

Cap `B7_readers` ($6; $2.90 spent before this run). 60 calls at B7's measured
$0.00029 a bill is about $0.02; the ledger reserves about $0.002 a call
before each one, so at most about $0.12 is ever reserved. A refusal stops the
call, which then falls back to OCR and is reported as such. Replies are cached
in `data/cache/a4_bill_vision/` (new entries only), so a re-run costs nothing.

## The 600 B7 images

Not re-read. B7's stored Flash-Lite readings (`runs/b7/vision_flashlite.rows.jsonl`)
are re-scored with today's code by `scripts/rescore_b7_heads.py` (free).

## Commands

```
BIMA_MODE=online python scripts/eval_a4_claims.py --images --reader vision
BIMA_OCR_VENDOR=vendor/r7 python scripts/eval_a4_claims.py --images --reader ocr   # output redirected, see the report
```
