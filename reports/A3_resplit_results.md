# A3 health on the re-split: results

Track B, 14 October 2026. Design fixed before any result:
`reports/A3_resplit_design.md`. Split: `results/a3_v2_split.json` (locked by
`tests/test_locked_splits_v2.py`). Results: `results/a3_v2.json`
(`scripts/analyse_a3_v2.py`). 15 encoder runs on the GPU (about 1.2 hours)
and four prompted arms. The prompted arms cost $1.53 from the owner-approved
reserve: $0.65, plus $0.88 to re-run one arm that the runner had cut short
(bug 27).

## Main result (the new split)

Test: 351 examples, 107 awards, 2 books. No award or premise is shared with
train or dev. Seed-mean macro-F1, award-clustered bootstrap, 10,000 resamples.

| Arm | Macro-F1 | 95% interval | Minus zero-shot Claude (pre-registered) |
|---|---|---|---|
| InLegalBERT + ContractNLI | **0.837** | [0.784, 0.884] | **+0.135** [+0.056, +0.217] |
| InLegalBERT | 0.836 | [0.776, 0.889] | **+0.134** [+0.049, +0.222] |
| ModernBERT-large | 0.836 | [0.773, 0.892] | **+0.134** [+0.048, +0.223] |
| legal-bert-base-uncased | 0.831 | [0.766, 0.888] | **+0.129** [+0.036, +0.222] |
| bert-base-uncased | 0.814 | [0.754, 0.868] | **+0.112** [+0.030, +0.197] |
| 3-shot Claude Haiku 4.5 | **0.828** | [0.767, 0.878] | **+0.126** [+0.072, +0.183] |
| zero-shot Gemini 2.5 Flash-Lite | 0.763 | [0.692, 0.822] | +0.061 [−0.007, +0.126] |
| zero-shot Claude Haiku 4.5 | 0.702 | [0.637, 0.760] | — |
| 3-shot Gemini | 0.693 | [0.627, 0.758] | −0.009 [−0.093, +0.079] |

* **Every fine-tuned encoder beats zero-shot Claude**, all five intervals clear
  of zero.
* **3-shot Claude is level with the encoders.** At 0.828 it sits within 0.01
  of four of them, and its own gain over zero-shot is as large. Encoders
  against 3-shot Claude was not pre-registered; on these points no encoder is
  ahead by more than 0.009.
* ContractNLI pretraining adds nothing measurable for InLegalBERT here
  (0.837 against 0.836).

## By book: the two test books disagree

| Arm | Book 17 (282 examples, 86 awards) | Book 3 (69 examples, 21 awards) |
|---|---|---|
| fine-tuned encoders | **0.864–0.891** | 0.649–0.691 |
| 3-shot Claude | 0.772 | **0.952** |
| zero-shot Gemini | 0.701 | **0.922** |
| zero-shot Claude | 0.685 | 0.713 |
| 3-shot Gemini | 0.678 | 0.713 |

The encoders win clearly on Book 17, and prompting wins clearly on Book 3.
Book 17 holds 80% of the test examples, so it decides the overall table.
**With two books, which approach is better depends on the book. Neither
"fine-tuning beats prompting" nor the reverse can be generalised from this
split.** That limitation was recorded in the design before any result.

## Robustness: the clean-141 subset of the old split

On the 141 examples of the Phase 1 test set that do not overlap train, a
different set of books (`results/a3_leakage_audit.json`):
* encoders score 0.668–0.755;
* zero-shot Claude scores 0.705 and 3-shot Claude 0.669;
* none of the 10 encoder-against-Claude differences excludes zero.

The robustness check therefore does not support an encoder advantage over
Claude either.

## What the paper can say

* "On a test set with no document overlap, fine-tuned encoders (macro-F1
  0.81–0.84) beat zero-shot Claude (0.70) by 0.11–0.14, all intervals clear of
  zero. **Three-shot Claude (0.83) matches them.**"
* "The comparison is driven by the test books: encoders lead on one, prompting
  on the other, and on the old split's clean subset no encoder beat Claude.
  A claim that fine-tuning beats prompting on this task is not supported."
* Withdrawn in this form: "fine-tuning beats prompting decisively"
  (Phase 2).
* The cheap arm still wins on cost and latency. An encoder labels an example
  in about 4.5 ms on a GPU, offline and free, against about 1.3 s and
  $2.50 per 1,000 examples for 3-shot Claude (`runs/a3_v2_llm*/results.json`).
