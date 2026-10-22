# The Claude model ladder on A1: design, fixed before the run

Written 22 October 2026, **before any held-out call was made**, and committed in
its own commit so the git history shows the design preceded the numbers. The
pilot (3 claims) had been run; it is not part of any reported result and its
only purpose was to measure tokens and find harness bugs. It found two, both
recorded in §6.

## 1. The question

A1 already shows that an LLM asked to settle a claim gets the arithmetic wrong
often enough to be unusable, and that a hundred lines of deterministic code gets
it exactly right. The obvious objection is *"you used a cheap model."*

So: run the same task, unchanged, on the best models available, including the
newest generation, and see whether the gap closes.

The task is the existing A1 deduction task. Ground truth is the engine, so the
answer is exact and scoring needs no judgement. Claims are the same synthetic
corpus `run_a1_scaled` uses, same seed (20261022), same `spec_for`, so the
populations are identical and the figures are comparable *within* this study.

## 2. What would change the paper's claim

Stated now, so the result cannot be reinterpreted after the fact.

- **If the frontier models score below 100% exact**, the claim stands as written:
  tools decide, the model explains.
- **If any model scores 100% on all 60 claims**, the claim about *capability*
  weakens and must be rewritten. The engineering argument survives on different
  grounds — cost, latency, auditability, determinism — and the report must say
  plainly that the capability argument did not survive, rather than quietly
  leaning on the remaining three.
- A 100% cell on 60 claims has a Wilson 95% lower bound of about 0.94, so it
  does not establish that the model is exactly right; it establishes that its
  error rate is under roughly 6%. The engine's is 0 by construction, verified by
  21 revert-tested silent-bug cases.

## 3. The arms

Three runs. Each writes its own `results/model_ladder*.json`.

**M1 — the ladder.** 7 models x 4 methods x 60 claims, `--effort low`.
Models: haiku-4-5, haiku-5-5, sonnet-4-6, sonnet-5-5, opus-4-5, opus-5-5,
fable-5-1. Methods: the published four — `llm_direct`, `llm_cot`,
`llm_structured`, `pal`.

**M2 — hidden reasoning, direct arm only.** The four 5-generation models x
`llm_direct` x 60 claims, `--effort default`. Compared against the same cells in
M1. This exists because of the discovery in §4.

**M3 — the effort dial.** opus-5-5 x `llm_direct` x 60 claims at effort medium,
high and max, against M1's low. Asks whether paying for more reasoning buys
arithmetic correctness, and at what token cost.

Each is a single invocation with a fixed `--out-label`. **No arm is re-run after
its numbers are seen.** If a cell fails for an infrastructure reason, the re-run
is noted in the report with the reason.

## 4. Why M2 exists: the direct arm was not direct

The 5-generation models reason by default. On a prompt that says *"reply with
only the number in rupees, no explanation"*, `claude-opus-5-5` returned a
`thinking` block of 150 tokens and a 5-character answer. The reasoning is
**billed as output tokens** and **returned with empty content**, so it is paid
for and cannot be read.

Two consequences:

1. Without pinning effort, `llm_direct` is a reasoning arm on the newest models
   and a genuinely direct arm on the older ones. The direct-versus-CoT contrast
   would then measure the model generation rather than the manipulation. M1
   pins effort to `low`, which drives thinking tokens to zero, so the four arms
   mean the same thing on every model.
2. "Can this system show its working?" is a live question for claim settlement,
   not a technicality. On the newest models the working is not available at any
   price. That belongs in the report regardless of how the accuracy table lands.

The off-switch is not uniform, probed live on 22 October 2026:

| lever | haiku-5-5 | sonnet-5-5 | opus-5-5 | fable-5-1 |
|---|---|---|---|---|
| `thinking: {"type": "disabled"}` | accepted | refused | refused | refused |
| `thinking: {"type": "between_tools"}` | — | accepted | refused | refused |
| `thinking: {"type": "adaptive"}` + `output_config.effort` | accepted | accepted | accepted | accepted |

`adaptive` + `effort` is the only uniform lever, so it is the one used. There is
no `effort: "none"`; the accepted values are low, medium, high, xhigh, max.

## 5. Confounds, carried into the report

1. **The structured arm is prompt-only.** The Messages API has no
   `response_format`. The earlier Google A1 runs used OpenRouter's native JSON
   mode, which constrains the decoder. A low structured score here may be the
   missing constraint, not the model.
2. **Direct API, not OpenRouter.** Model ids and routing differ from the
   published A1 figures. Compare within this study only.
3. **Temperature cannot be pinned on the 5-generation models.** They reject the
   parameter outright (`HTTP 400: temperature is deprecated for this model`), so
   they carry sampling variance the 4-generation models do not. Every cell
   records `temperature_sent`.
4. **Input tokens are not comparable across generations.** The identical prompt
   bills 35 input tokens on opus-4-5 and 44 on opus-5-5 — a different tokeniser.
   Token counts are reported per model and never summed across generations as if
   they were one unit.
5. **Cost is reported in tokens, never dollars.** No price table is stored in
   this repository; a stale one produces a confident wrong spend figure.

## 6. Harness bugs the pilot found

Both are the project's standard failure shape: a plausible number, nothing
raised.

- **Refusals scored as wrong answers.** The first pilot table showed every
  5-generation model at 0.0% exact across all four methods. They had not scored
  0 — every call was refused over `temperature`, and the harness counted a
  refusal as an unparsed answer. The tell was **zero input tokens**: a call that
  reaches a model always bills for its prompt. Publishing that table would have
  claimed the newest models cannot do arithmetic. `run_cell` now refuses to emit
  a score for a cell with no input tokens, and prints `DID NOT RUN` with the
  reason.
- **Per-worker renegotiation.** Each parallel worker independently discovered a
  refused parameter, so a cell wasted one 400 per worker and `thinking_mode`
  depended on which thread lost the race. `run_cell` now settles the
  negotiation on one 16-token warm-up call before fanning out.

## 7. A probe that is not a result

While diagnosing the above, a throwaway prompt — *"A bill is 100000. Co-pay is
10%. What is payable?"* — drew the answer `10000` from five of six models. That
looks like a dramatic finding and is not one: **"what is payable" is ambiguous**
between the patient's share and the insurer's. Re-asked as *"how many rupees
does the insurer pay"*, every model answered `90000`. The probe is recorded here
only so that nobody later mistakes it for evidence. The A1 prompts use the
unambiguous wording.

## 8. Amendment, 22 October 2026: `effort=low` is a dial, not an off-switch

Recorded here, in its own commit, before the run it affects — the same
discipline the V1 basket amendment followed.

§4 claimed that `adaptive` + `effort=low` "drives thinking tokens to zero, so
the four arms mean the same thing on every model." That was measured on a
one-line toy prompt (a single co-payment). On the real A1 prompt — a full policy
wording plus an itemised bill — `claude-opus-5-5` at `effort=low` still spent
**458 thinking tokens over 3 calls**, about 150 a call. `claude-fable-5-1` at
the same setting spent 0.

So the premise does not hold. Stated correctly:

- **On `claude-opus-5-5`, reasoning cannot be switched off at any setting this
  API exposes.** `disabled` is refused, `between_tools` is refused, and the
  lowest `adaptive` effort still reasons when the input is hard. The quantity
  of reasoning is demand-driven, not caller-driven.
- Therefore **`llm_direct` is not implementable on that model.** The cell is
  still run and still reported, but it is *not* the same treatment as
  `llm_direct` on a 4-generation model, and the direct-versus-CoT contrast is
  not computed across generations. Reporting it as one contrast would attribute
  to the prompt a difference produced by the model's floor on reasoning.
- `effort` remains a meaningful dial, so M3 (the effort sweep) is unaffected and
  becomes more interesting: it measures what buying more reasoning buys.

This also sharpens the auditability point, which no accuracy table can soften:
on the newest frontier model, the reasoning behind a settlement figure is
**billed to the caller as output tokens and returned with empty content.** For
a claim decision that must be explainable to a policyholder or an Ombudsman,
the working is unavailable at any price.

A second fix the smoke test forced, before any scored call: `temperature` and
adaptive thinking are mutually exclusive, and reacting to the first refusal
dropped the wrong one, leaving `claude-opus-4-5` — which *can* be pinned —
running unpinned. The two are now never sent together, and each cell records
`temperature_pinned` (was one actually in the request) separately from
`temperature_ever_refused` (did the API reject one). The earlier field
`temperature_sent` conflated the two and read `True` for models that were never
pinned at all.
