# R5: designs fixed before running

Committed 14 October 2026 before any call. Budget: task `R5`, cap **$14**,
enforced by `src/bima/llm/budget.py` through `src/bima/llm/ledgered.py`
(every call reserved before sending, settled at the provider's reported cost).
Key state at start: OpenRouter usage $17.98 of a $45 key limit.

## 1. Claude prompt-paraphrase study

**Question.** Phase 5 found prompt sensitivity is a property of the method on
Gemini: rewording moved "direct" by 16 points (1.3–17.3%) and CoT by 4. Does
the same hold on Claude Haiku 4.5, the model behind the paper's best arm
(PAL 82.3%)?

**Design.** Exactly the Phase 5 Gemini study, on `anthropic/claude-haiku-4.5`:
the same 150 seed-11 claims, 4 methods (direct, CoT, structured JSON, PAL),
temperature 0, the same token limits, 1 repeat. **Paraphrases v1–v4 only**:
v0 (the original wording) already ran on Claude at n = 150 in Phase 5, so
re-running it would spend ~$2.6 to reproduce a known number. The v0 exact rates
used in the range are the Phase 5 figures (`results/paper_tables.json` →
`A1_scaled`, from the preserved console log); per-claim v0 records do not
exist (bug 15), so paired v0-vs-vN comparisons are not possible and are not
claimed. 2,400 calls, runner estimate $10.34.

**Primary result:** per method, median, min, max and range of exact rate
across the five wordings (v0 from Phase 5, v1–v4 new), beside Gemini's. The
Phase 5 claim "the ordering CoT > PAL > direct ≈ structured survives
paraphrasing" is re-tested on Claude, where PAL leads.

## 2. Guided completion on Claude at n = 200

**Question.** Claude's guided-completion null rests on n = 115 (−0.0030
[−0.0074, +0.0013]); Gemini's positive gap on n = 200. Same n for both.

**Design.** `scripts/run_contamination.py --guided 200 --providers anthropic`,
unchanged: 1,200-character prefix, ROUGE-L F against the true continuation,
gap = guided − control, award sample seed 20260924. Appended to
`guided_completion_runs` in `results/contamination.json` (the runner merges,
bug 16 fix). ~400 calls, estimate ~$1.1.

**Primary result:** the gap with its paired bootstrap interval, n = 200.

Run order: paraphrase study, then guided completion. If the ledger refuses a
call, the run stops spending and the partial result is reported as partial.

## 3. Amendment, 14 October (post-hoc, after v1–v4 "direct" results were seen)

v1–v4 "direct" on Claude scored 51–60% exact, against 2.0% for v0 in Phase 5.
A 50-point gap from rewording alone is far larger than anything Gemini
showed, so before it is reported as prompt sensitivity, v0 "direct" is run
again on the same 150 claims (`run_r5.py control`, 150 calls, ~$0.5, under
the R5 cap). If v0 now scores near v1–v4, the Phase 5 2.0% is stale (model
update or a since-fixed parsing problem) and the range is reported with the
re-run v0, with both figures shown. If v0 still scores ~2%, the gap is a
wording effect. This control was added after seeing results and is labelled so.
