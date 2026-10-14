# R3: the exchangeability test on Qwen2.5-3B

Track B, 14 October 2026. Design fixed before running: `reports/R2_R3_design.md`.
Result: `results/exchangeability__Qwen-Qwen2-5-3B.json`. Command:
`python scripts/run_exchangeability.py --model Qwen/Qwen2.5-3B --sequences 60
--shuffles 100 --run-length 12` (GPU, about 40 minutes).

## Question

Phase 4 ran this test on Qwen2.5-0.5B: does the model assign higher likelihood
to Ombudsman awards in their published order than to shuffled orders, beyond
what topical coherence alone explains? The canonical order was favoured, but
so was an insurer-sorted order that was never published. Their difference was
null: t = +1.26, p = 0.21. R3 changes only the model, to one six times larger.

## Result

| | Phase 4: Qwen2.5-0.5B | **R3: Qwen2.5-3B** |
|---|---|---|
| Parameters | 494 M | 3,086 M |
| Sequences with canonical p < 0.05 | 30 / 60 | 29 / 60 |
| Mean z, canonical vs shuffled | +1.58 | +1.78 |
| Mean z, insurer-sorted control vs shuffled | +1.35 | +1.24 |
| Mean excess, canonical − control (n = 56 non-identical controls) | +0.25 | **+0.58** |
| **Excess t-test, two-sided (pre-registered primary)** | t = +1.26, p = 0.21 | **t = +2.65, p = 0.0105** |
| Fisher combined p, canonical (uncontrolled) | 2.2 × 10⁻²¹ | 4.0 × 10⁻²³ |

**On the pre-registered test, the larger model favours the published order
beyond what the topical-coherence control explains (p = 0.0105). This is
consistent with the 3B model having seen these award documents in training;
the 0.5B model showed no such excess.**

## Checks

* **Reproducible.** The run was killed at sequence 58 by the 01:43
  interruption and restarted from zero. All 58 sequences the two runs share
  are identical, line for line.
* **Duplicated awards: a post-hoc sensitivity check.** The design recorded
  in advance that `awards.jsonl` contains duplicated books. If a sequence
  holds the same award twice, a model can predict the second copy from its
  context without having memorised anything. Larger models do that better,
  which alone could raise the excess at 3B.
  * 5 of the 60 sequences contain a duplicate excerpt, 2 of them adjacent.
  * Their mean excess is +1.22, larger than the rest.
  * **With those 5 removed, the excess holds: mean +0.52, t = +2.31,
    p = 0.025 (n = 51).**
  * This check was chosen after seeing the result, and is labelled post-hoc
    (`scripts/r3_duplicate_sensitivity.py` → `results/r3_duplicate_sensitivity.json`).

## Limits

* **One test, one model pair.** p = 0.0105 is one pre-registered test. It
  is not corrected for the other contamination probes in the project, and it
  needs a replication (another family, or 7B quantised) before it carries
  weight.
* **What it shows.** The 3B model finds the published order more likely than
  an equally coherent order. That fits training exposure to these documents,
  which are public PDFs, but the test does not show which documents were
  seen, or when.
* **The models this project uses for its LLM experiments are Claude and
  Gemini, not Qwen.** R3 says nothing directly about them. Their own probe
  is guided completion (R5): Claude at n = 200 gives a negative gap,
  guided − control = −0.0051 [−0.0084, −0.0018], meaning no sign of
  memorisation (`reports/R5_prompt_sensitivity.md`).
* Sequences come from `awards.jsonl` with the same seed as Phase 4, so only
  the model differs; the duplicated-book caveat above applies to both runs.

## For the paper

Replace "the exchangeability test found no evidence of contamination" with:
"On Qwen2.5-0.5B the canonical-order excess over an equally coherent control
was null (t = +1.26, p = 0.21). On Qwen2.5-3B it was not (t = +2.65,
p = 0.0105, 56 sequences), and the excess survived removing sequences with
duplicated awards (p = 0.025, n = 51, post-hoc). Larger open models show
signs of having seen the award corpus; the API models are probed separately."
