# B8 item 4: counterfactual contamination (pre-registration)

Track B, 16 Nov 2026. Written and committed **before any model call** and
before the rewritten texts are scored. Cap: `B8_counterfactual`, $4.00, hard
stop (the runner reserves before every batch; a refusal ends the run).

## Question

Do the prompted models in A3 score better on Ombudsman award text as
published than on the same award with its surface details changed? A model
that has memorised the published awards could lean on names, insurers, dates
or amounts it has seen; one that reads the text should not care.

## Material

* **Pool:** the A3 health v3 test set (794 examples, 229 awards, 5 books).
* **Eligible:** examples whose premise names at least one person (honorific
  followed by a capitalised name) **and** an insurer from the census list.
* **Sample:** 200 eligible examples, stratified by label in proportion to the
  pool, drawn with seed 20261116. Drawn by the script before any call.
* **Rewrite (deterministic, no model):** per award, one consistent mapping:
  * person names → names from a fixed list of common Indian names (seeded);
  * the insurer's name → a different insurer from the census list, of the
    same kind (public with public, private with private);
  * case numbers → the same shape, digits replaced;
  * calendar dates → shifted by the same whole number of days within the award
    (so every interval is unchanged), year kept within ±2;
  * rupee amounts → multiplied by one factor per award (0.8–1.25, two
    decimals, rounded to whole rupees), so every comparison between amounts
    and limits keeps its direction.
  Durations ("two years", "30 days"), clause numbers, diagnoses and the
  hypothesis are **not** changed.
* **Validity checks, before any call, all must pass:** hypothesis byte-equal;
  no original person name, insurer name or case number left in the rewritten
  premise; same number of dates and amounts; the label's evidence words
  ("waiting period", "pre-existing", "sub-limit", "repudiat", "allowed",
  "dismissed") occur the same number of times. Examples that fail are
  dropped and counted; the sample is not topped up.

## Arms (the cap allows these; Sonnet or Opus would not fit)

| Model | Prompt | Runs | Why |
|---|---|---|---|
| Claude Haiku 5.5 | 3-shot (its best A3 v3 arm) | 3 | default sampling, so run-to-run variation is measured |
| Claude Haiku 4.5 | 3-shot | 1 | temperature 0 |
| Gemini 2.5 Flash-Lite (OpenRouter) | zero-shot (its best) | 1 | temperature 0 |

Phase 2's prompt, shots and parser (`bima.models.entailment_llm`), exactly as
in B2. Every example is asked in both versions, in the same batch.
Estimated cost: about $1.10 (measured rates from B2: Haiku 4.5 $0.0008 and
Haiku 5.5 about $0.0002 per call, batch); the reservation uses 1.5 × that.

## Primary analysis (fixed now)

Per model: accuracy on original minus accuracy on rewritten, over the same
examples (for Haiku 5.5, the mean over its 3 runs per example).
95% interval by cluster bootstrap over awards (10,000 resamples); exact
McNemar test on the discordant pairs (Haiku 5.5: run 0). Benjamini–Hochberg
over the 3 models. Macro-F1 difference reported beside it.

## What each result would mean

* **Original better by a significant margin** for a model: consistent with
  memorised surface details helping that model; reported as a contamination
  signal for that model, not proof.
* **No significant difference:** no evidence that surface memory helps;
  together with R5's small negative guided-completion gap, contamination is
  not shown for the Claude models. With 200 pairs and about 15% discordant
  pairs, a 5-point drop is detected with power of roughly 0.6, so a null is
  weak evidence of absence and will be stated so.
* **Rewritten better:** reported as is.

## Commands

```
BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py build
BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py run
python scripts/b8_counterfactual.py analyse
```

## Amendment before any call (16 Nov 2026)

Building the pairs exposed three defects in my rewriter; each was fixed and
the pairs rebuilt **before any model saw either version**:

1. Insurer names were replaced while the text was being scanned, so a name
   just inserted could be replaced again (71 of 200 failed the "insurer left"
   check). Now every insurer is found on the original text and all are
   replaced in one pass, never with an insurer already named in the award.
   Where an award names every insurer of its kind, an insurer of the other
   kind is used and recorded (`insurer_kind_changed`, 5 examples).
2. **Policy numbers** were left as published, an identifier a model could
   have memorised. Now rewritten like case numbers (digits replaced, shape
   kept), with a check that none is left.
3. Replacement names now follow the honorific (Shri/Mr: male list;
   Smt/Mrs/Ms/Kum: female list).

**Frozen sample:** 196 of 200 kept (3 case numbers and 1 name could not be
replaced cleanly and were dropped, not replaced); labels 51 contradicted, 33
entailed, 112 not mentioned; 124 awards. Pairs:
`data/benchmarks/b8_counterfactual/pairs.jsonl`, hash in
`results/b8_counterfactual_build.json`.
