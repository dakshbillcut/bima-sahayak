# B8 item 4: counterfactual contamination (result)

Pre-registered in `reports/B8_counterfactual_design.md` (`5ba4240`, before any
call; amendment for three rewriter defects fixed before any call). Pairs:
`data/benchmarks/b8_counterfactual/pairs.jsonl` (gitignored: it holds award
text), SHA-256 `b1e92621…af3f85` in `results/b8_counterfactual_build.json`.
Results: `results/b8_counterfactual.json`. Spend $0.81 of the $4 cap.

## Result

196 A3 health v3 test examples from 124 awards, each asked as published and
with names, insurer, case and policy numbers, dates (shifted by one offset per
award) and amounts (scaled by one factor per award) rewritten.

| Model (prompt, runs) | Accuracy, published | Accuracy, rewritten | Published − rewritten [95%, award-clustered] | Discordant pairs (run 0) | p (McNemar) | p (BH) |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 (3-shot, 3 runs) | 0.806 | 0.799 | **+0.007** [−0.007, +0.022] | 4 v. 3 | 1.00 | 1.00 |
| Claude Haiku 4.5 (3-shot, 1 run) | 0.760 | 0.745 | **+0.015** [−0.010, +0.043] | 5 v. 2 | 0.45 | 0.97 |
| Gemini 2.5 Flash-Lite (zero-shot, 1 run) | 0.735 | 0.719 | **+0.015** [−0.027, +0.058] | 11 v. 8 | 0.65 | 0.97 |

**No model shows a significant advantage on the published text.** All three
point estimates lean the same way (published slightly better, by 0.7 to 1.5
points), but every interval includes zero.

## What it means (as fixed in the design)

* No evidence that memorised surface details (names, insurers, dates,
  amounts, case and policy numbers) help these models on this task. With R5's
  small negative guided-completion gap and the null exchangeability
  replication (B8 item 5), contamination is **not shown** for these models.
* **The test had less power than planned.** The design assumed about 15%
  discordant pairs; there were 2–10%. Effects of about 2 points cannot be
  excluded for Haiku 4.5 or Gemini (upper bounds +4.3 and +5.8 points). A
  null here is weak evidence of absence and is reported as such.
* The models tested are small and cheap ones, which fit the cap. Larger
  models, which would be likelier to memorise, were not tested.

## Notes

* Gemini returned 9 unparseable answers of 392 (counted wrong, as in B2).
* Haiku 5.5's accuracy per example is its mean over 3 runs; McNemar uses run 0.

## Reproduce

```
BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py build
BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py run
python scripts/b8_counterfactual.py analyse
```
