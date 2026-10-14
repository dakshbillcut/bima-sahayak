# R5: prompt sensitivity on Claude, and guided completion at n = 200

Track B, 14 October 2026. Design fixed before running: `reports/R5_design.md`
(§3 is a post-hoc amendment, labelled as such). Model:
`anthropic/claude-haiku-4.5` through OpenRouter, temperature 0. Spend is under
the R5 cap of $14 (see the end).

## 1. Prompt sensitivity

The 150 seed-11 synthetic claims and the four methods are the same as Phase 5.
v0 is the original wording, run in Phase 5. v1–v4 are four paraphrases of the
instruction only. Each figure is exact-match accuracy (within ₹1 of the engine).

| Method | v0 (Phase 5) | v1 | v2 | v3 | v4 | Median | Range |
|---|---|---|---|---|---|---|---|
| direct | 2.0% | 55% | 59% | 51% | 60% | 55% | **58 points** |
| CoT | 59.0% | 54% | 65% | 59% | 61% | 59% | 11 points |
| structured JSON | 0.0% | 0% | 1% | 0% | 0% | 0% | 1 point |
| PAL | 82.3% | 83.3% | 84.7% | 82.0% | 86.0% | 83.3% | 4 points |

The v1–v4 figures for direct, CoT and structured come from the run's console
log (`results/logs/r5_paraphrase.log`). That run was killed at 01:43 before writing its file, and the runner never
wrote per-claim rows (bug 22, now fixed), so they are rounded to whole percent
and cannot be compared claim by claim. PAL's v1–v4 come from saved per-claim
rows (`runs/a1_scaled/*_pal.rows.jsonl`).

### What moves "direct" by 58 points: whether the model obeys the format

* **Not drift.** v0 "direct", re-run today on the same 150 claims, scores
  **2.0% [0.7%, 5.7%]**, exactly as in Phase 5 (`run_r5.py control`).
* **The paraphrases stop being direct.** v0 answers in about 9 output tokens
  (1,360 for 150 calls). A v1 answer costs as much as about 500 tokens. A
  10-claim inspection of v1 (`run_r5.py inspect_direct`) shows why: although
  v1 says "Answer with the rupee figure alone -- digits only, no commas, no
  symbol, no words", all 10 answers begin "Let me work through this claim
  step by step" and average 451 output tokens. The parser takes the last
  number, so these are scored as answers, and they score like CoT (8 of
  10 exact).
* So "direct" v1–v4 are chain-of-thought in practice. The 58-point range is
  not an accuracy-for-the-same-method effect: the wording decides whether
  the model obeys the answer-only instruction. On Gemini, Phase 5 found
  direct moving 16 points (1.3–17.3%) and CoT 4.

### Structured JSON stays at zero

0–1% on every wording. A 10-claim inspection of v4
(`run_r5.py inspect_structured`) parses all 10 (0% unparsed) and gets none
exact. The fields are filled, but the arithmetic inside them is wrong. The
original v4 run's 41% unparsed (v3: 15%) cannot be explained from what
survives, because its raw outputs were not saved.

### PAL

PAL is stable across all five wordings: 82.0–86.0%, a 4-point range. v4 scored 86.0% [79.5%, 90.7%]. The first v4 run printed 39% exact
and 54% unparsed. That was not a result: 81 of its 150 calls were never sent,
because my `--budget 3.0` for the PAL job was too low (bug 23, now fixed).
The figure in the table is the v4 re-run with all 150 calls sent.

### Answer to the design's question

The Phase 5 claim "the ordering CoT > PAL > direct ≈ structured survives
paraphrasing" was about Gemini. On Claude:
* **PAL leads on every wording**, so on the methods that keep their format
  (PAL, CoT, structured) the ordering holds;
* **"direct" does not keep its format** under four of five wordings.

## 2. Guided completion on Claude at n = 200

Same probe as Phase 4: a 1,200-character prefix, ROUGE-L against the true
continuation, award sample seed 20260924, n = 200.

| | n | guided | control | gap (guided − control) | 95% interval |
|---|---|---|---|---|---|
| Claude, Phase 4 | 115 | 0.2235 | 0.2265 | −0.0030 | [−0.0074, +0.0013] |
| **Claude, R5** | **200** | **0.2202** | **0.2252** | **−0.0051** | **[−0.0084, −0.0018]** |
| Gemini, Phase 4 | 200 | 0.2042 | 0.1969 | +0.0073 | [+0.0002, +0.0143] |

Telling Claude it is continuing a real award makes its continuation slightly
*less* like the true text, not more. **There is no sign that Claude has
memorised the awards.** Gemini's small positive gap stands as before.

**Provenance.** The run completed all 400 calls and printed this line. It
then crashed while writing its file: `src.relative_to(ROOT)` failed once the
data had moved under `BIMA_DATA_ROOT`, a change I made earlier the same day.
The figures above are from the console log
(`results/logs/r5_guided.log`). The per-award rows are lost, the same
provenance as Phase 5's console-log figures. The bug is fixed and pinned by a
test (`91b6b70`).

## Spend

Ledger task R5 (`results/spend.jsonl`): **$12.96** settled over 3,105 calls,
plus $0.33 still reserved for calls in flight when the 01:43 interruption
killed the run. Those may have been billed, so they are kept counted. $0.71
of the $14 cap is left, and nothing was drawn from the reserve. Of the
spend:
* about $7.83 (direct, CoT and structured v1–v4) survives only as
  console-log rates;
* the guided-completion run survives only as its console summary;
* 69 PAL v4 calls from the first PAL run were superseded by the full re-run.

## Reproduce

```
python scripts/run_r5.py paraphrase   # v1-v4 x 4 methods (interrupted; see above)
python scripts/run_r5.py pal          # PAL v1-v4
python scripts/run_r5.py pal_v4       # PAL v4 again, all calls sent
python scripts/run_r5.py control      # v0 direct, drift control
python scripts/run_r5.py inspect_direct
python scripts/run_r5.py inspect_structured
python scripts/run_r5.py guided
```
