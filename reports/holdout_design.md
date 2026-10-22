# Fresh-claims holdout across Claude models: design fixed before running

Track B, 22 October 2026. Answers PAPER_FACTS finding 3: every LLM experiment
so far used one seed-11 claim sequence, and prompts were adjusted on claims
inside later test sets. The owner asked (14 Oct) for a fresh claim set and one
frozen re-run of the key A1 and B4 comparisons. On 22 Oct the owner gave an
Anthropic API key with $190 of credit for a thorough analysis and asked that
Fable, Sonnet and Opus be tested too. Ledger task `claude_direct`, cap $185.

The 14 Oct runner (`87a0f31`, 150 claims, Haiku 4.5 and Gemini only) was never
run. This design replaces it **before any call on the held-out claims**: more
claims for power, and the current Claude models added.

## Claims

`generate_corpus(300, seed=20261231)`: a seed that no file in the repository
used before (checked by grep on 14 Oct). Same synthetic policy as every A1/B4
experiment (`spec_for`, pharmacy/consumables/implants exempt). Ground truth:
the engine. No prompt, parser or setting was ever adjusted on these claims.

## Arms (each run once; nothing re-run after results are seen)

| Model | Route | Settings |
|---|---|---|
| Claude Haiku 4.5 (`claude-haiku-4-5`) | Anthropic API, Message Batches | as every earlier experiment: temperature 0, no thinking, A1 token limits |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | same | model defaults: adaptive thinking, default effort and sampling (the API rejects temperature 0 and disabling thinking on these models); max_tokens 16,000 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | same | as Haiku 5.5 |
| Claude Opus 5.5 (`claude-opus-5-5`) | same | as Haiku 5.5 |
| Claude Fable 5.1 (`claude-fable-5-1`) | same | as Haiku 5.5 |
| Gemini 2.5 Flash-Lite | OpenRouter (ledger task R5, owner: "shrink or drop R5") | as Phase 5: temperature 0, A1 token limits |

Per model and claim: the four A1 methods with their **v0** prompts (direct,
CoT, structured JSON, PAL) and one B4 draft (`COT_FOR_SAMPLING`, `COVE_SYSTEM`),
checked by the deterministic gate (`bima.eval.gate`, no API). Parsers are
unchanged (`parse_for`, `parse_cot`); PAL code runs in the existing
restricted sandbox. 300 claims × 5 calls × 6 models = 9,000 calls.

**Settings caveat, stated in advance.** The current models run with thinking
on and default sampling. "Direct" therefore means "answer with only the
number" after internal reasoning, not "no reasoning". Results are reported
as "each model at its defaults", and Haiku 4.5 is the only arm comparable
like-for-like with the seed-11 experiments.

## Analysis (fixed now)

1. **Exact-match rate** (within ₹1 of the engine) per model × method, Wilson
   95% interval over claims.
2. **The seed-11 conclusions, re-tested on fresh claims with Haiku 4.5 and
   Gemini:**
   * PAL − CoT on Claude (seed-11: +23.3 points);
   * structured JSON near zero;
   * direct near zero.

   Paired bootstrap over claims, 10,000 resamples. Each conclusion is reported
   as replicated or not.
3. **Gate detection per drafting model:** the share of wrong drafts flagged
   and the share of right drafts flagged, with Wilson intervals (the owner's
   framing of B4).
4. **Across models:** the same table for the current models, descriptive. If
   current models settle nearly every claim correctly, that is reported as
   the finding: the task is solved by current frontier models at default
   settings, at a stated cost per claim.
5. **Cost per claim and per correct answer**, by model, from the API's usage.

## Budget

Pilot (3 throwaway claims, seed 777001): $1.46. Estimated with the 50% batch
discount:
* Claude arms: about $0.24 per claim, so about $73 for 300 claims;
* Gemini: under $1.

Each batch reserves its estimate in the ledger before submission, and the
`claude_direct` cap ($185) refuses anything beyond it.

## Robustness against interruption

Batch ids are saved to `runs/holdout_v2/state.json` as soon as they are
submitted, so a rerun fetches results instead of paying again (bug 22).
