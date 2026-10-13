# 05 — Scaling A1 and B4

Phase 5. 24 September 2026. **$10.46 of API spend**, 6,892 calls, 0 failures.
Runners: `scripts/run_a1_scaled.py`, `scripts/run_b4_scaled.py`.
Results: `runs/a1_scaled/`, `runs/b4_scaled/results.json`.

**Everything Phase 2 withdrew for lack of power now holds, and several results
are far stronger than the underpowered versions suggested.** A1's minimum
detectable effect falls from 70 points to 16; B4's from 23 to 10.7. Two new
findings emerged that the small runs could not have produced: prompt
paraphrasing moves one method by 16 points, and the line-item gate is a
reject-everything instrument rather than a discriminating checker.

---

## 1. What was run, and what it cost

| Run | Claims | Grid | Calls | Cost | Wall clock |
|---|---|---|---|---|---|
| A1 main | 150 | 4 methods × 2 repeats × 2 providers | 2,400 | $5.83 | 37.6 min |
| A1 variation | 150 | 4 methods × 5 paraphrases × 1 repeat, Google | 2,992 | $1.25 | 22 min |
| B4 | 100 | 6 rungs × 2 generators | 1,500 | $3.38 | 37.3 min |
| **Total** | | | **6,892** | **$10.46** | **1.6 h** |

Every estimate was made before sending and came within 4% of actual. The runner
refuses to start if the estimate exceeds either the budget cap or the remaining
credit.

**Concurrency was the enabling change.** These calls are independent and the
endpoint is the bottleneck; eight workers turned an estimated ten hours of
sequential waiting into ninety-six minutes. `Usage` is now lock-guarded,
because a lost update under concurrency is exactly the accounting bug that
produced bug 12.

**What could not be afforded:** the paraphrase study on Anthropic (5 × 4 × 150
= 3,000 Anthropic calls ≈ $12.93, against $8.65 remaining at the time), and
the recency contamination contrast on Anthropic. Both are recorded as gaps
rather than quietly dropped. $3.80 of the $20 remains.

---

## 2. A1 at n = 150 — the comparisons now resolve

**MDE at 150 claims: 16.0%** (was 70.0% at n = 12).

| Arm | Exact | 95% CI (Wilson over claims) | Unparsed |
|---|---|---|---|
| **deterministic** | **100.0%** | [97.5%, 100.0%] | 0% |
| **PAL @ anthropic** | **82.3%** | [75.8%, 87.9%] | 0% |
| chain-of-thought @ google | 62.0% | [54.0%, 69.4%] | 0% |
| chain-of-thought @ anthropic | 59.0% | [50.7%, 66.2%] | 0% |
| PAL @ google | 39.0% | [31.2%, 46.7%] | 10% |
| structured JSON @ google | 6.0% | [3.2%, 11.0%] | 1% |
| direct @ google | 2.7% | [1.0%, 6.7%] | 0% |
| direct @ anthropic | 2.0% | [0.7%, 5.7%] | 0% |
| **structured JSON @ anthropic** | **0.0%** | [0.0%, 2.5%] | 0% |

Paired differences, bootstrap over claims:

| Comparison | Difference | 95% CI | Resolves |
|---|---|---|---|
| **PAL@anthropic − CoT@anthropic** | **+23.3%** | [+15.0%, +31.3%] | **yes** |
| **CoT@anthropic − structured@google** | **+53.0%** | [+44.0%, +61.7%] | **yes** |
| CoT@google − PAL@google | +23.0% | [+13.3%, +32.7%] | yes |
| PAL@google − direct@google | +36.3% | [+28.3%, +44.3%] | yes |
| CoT@google − CoT@anthropic | +3.0% | [−4.7%, +10.3%] | **no** |
| structured@google − direct@google | +3.3% | [−1.3%, +8.0%] | **no** |

### Restored from Phase 2's withdrawal

**"PAL beats chain-of-thought"** — withdrawn at n = 12, now **+23.3 points
[+15.0, +31.3]** at Anthropic. Holds.

**"Constrained structured output actively hurts"** — withdrawn at n = 12, now
the strongest effect in the experiment. Structured JSON at Anthropic scores
**0.0% [0.0%, 2.5%]** on 150 claims against 59.0% for the same model reasoning
in prose: a 53-point gap with an interval nowhere near zero. Unparsed rate is
0%, so this is not a format artefact — the model returns valid JSON containing
the wrong number.

### Still does not resolve

**Provider comparisons within a method.** CoT at Google and Anthropic differ by
3.0 points [−4.7, +10.3]. At an MDE of 16 points this experiment cannot
separate them, and the paper should say the two are indistinguishable on this
task rather than ranking them.

---

## 3. Prompt paraphrasing — one method moves 16 points

Five paraphrases per method, 150 claims each, Google. Every paraphrase states
the same task and requests the same output format; none adds a hint about which
deductions apply.

| Method | Median | Min | Max | **Range** |
|---|---|---|---|---|
| chain-of-thought | 60.0% | 58.0% | 62.0% | **4.0%** |
| PAL | 40.0% | 36.0% | 43.3% | 7.3% |
| structured JSON | 5.3% | 4.0% | 6.0% | 2.0% |
| **direct** | **5.3%** | **1.3%** | **17.3%** | **16.0%** |

**Prompt sensitivity is a property of the method, not a constant.**
Chain-of-thought is stable to within 4 points across rewordings.
Direct answering swings from 1.3% to 17.3% — a thirteen-fold relative range —
on paraphrases that a careful reader would call equivalent. The two best
direct variants ("how many rupees does the insurer pay? Give the number and
nothing else", "your entire reply must be one number") outscore the worst by
16 points.

Paired comparisons *between paraphrases of the same method* all include zero
for chain-of-thought (largest +2.0% [−6.0%, +9.3%]), confirming the stability
is real and not an artefact of one lucky draw.

**What this licenses and forbids.** The spread between method medians is 54.7
points and the largest within-method spread is 16, so the ordering
chain-of-thought > PAL > direct ≈ structured survives paraphrasing. But any
claim resting on a gap smaller than 16 points — and that includes every
direct-versus-structured comparison — is a claim about one prompt, not about a
method. A single-prompt evaluation of `llm_direct` could have reported anything
from 1% to 17%.

---

## 4. B4 at n = 100 — the gate result is now unambiguous

**MDE at 100 claims: 10.7%** (was 23.0% at n = 26).

| Rung | Exact before → after | Δ | 95% CI | Miss rate | **False alarms** |
|---|---|---|---|---|---|
| google / **line-item gate** | 52% → 100% | +48.0% | [+38.0, +58.0] | 0% [0, 7] | **100%** |
| google / **deterministic gate** | 52% → 94% | **+42.0%** | [+32.0, +52.0] | 12% [6, 25] | **0%** |
| anthropic / line-item gate | 47% → 88% | +41.0% | [+31.0, +51.0] | 21% [12, 33] | **98%** |
| anthropic / **deterministic gate** | 47% → 85% | **+38.0%** | [+29.0, +47.0] | 28% [18, 42] | **0%** |
| google / self-consistency | 52% → 62% | +10.0% | [−2.0, +22.0] | 40% | 52% |
| anthropic / chain-of-verification | 47% → 55% | +8.0% | [−3.0, +19.0] | 13% | 26% |
| anthropic / self-consistency | 47% → 53% | +6.0% | [−2.0, +14.0] | 58% | 28% |
| anthropic / **judge @ claude-haiku** | 47% → 47% | 0.0% | [0.0, 0.0] | **100% [93, 100]** | 0% |
| google / judge @ claude-haiku | 52% → 52% | 0.0% | [0.0, 0.0] | **98% [89, 100]** | 0% |
| google / chain-of-verification | 52% → 43% | −9.0% | [−19.0, +1.0] | 19% | 37% |
| anthropic / **judge @ gemini** | 47% → 20% | **−27.0%** | [−36.0, −18.0] | 68% | 60% |
| google / **judge @ gemini** | 52% → 23% | **−29.0%** | [−38.0, −20.0] | 67% | 58% |

### The three results that now hold

**The rebuilt deterministic gate improves accuracy by 38–42 points with zero
false alarms.** At n = 26 this was +11.5 points with an interval touching zero
and an adjusted p of 0.625; Phase 2 withdrew it. At n = 100 the interval is
[+29, +52] and the soundness property holds exactly: **0 false alarms in 200
gate checks**, consistent with the 560-claim property test in Phase 3.

**Claude-Haiku as a judge is a rubber stamp, and this is now beyond doubt.** It
flagged **0 of 100** drafts from its own family and **1 of 100** from the other.
Miss rates 100% [93, 100] and 98% [89, 100]. It changed nothing, caught
nothing, and cost $0.42.

**Gemini as a judge is actively harmful.** −27 and −29 points, both intervals
clear of zero, adjusted p < 0.0001. It flags 58–60% of *correct* drafts and
replaces them with its own worse figure. An LLM checker acted upon is worse
than no checker here — which is the strongest form of the brief's rule against
using an LLM as the primary checker of another LLM's arithmetic.

### The line-item gate: a true signal, wrongly framed as a better gate

The line-item rung has the largest headline improvement (+48). **It also has a
98–100% false-alarm rate.** It flags essentially every answer, correct ones
included, and its improvement comes from falling back to the engine on almost
every claim. That is not a checker; it is a decision not to trust the model at
all, and it would score +48 against any generator whatsoever.

Reporting "+48 points from line-item reconciliation" would be badly
misleading. The honest statements are these:

**Models cannot transcribe a bill.** Reconciliation fails because
`sum(billed_h) == B` fails: the models' own restatement of the bill is off by
₹20 to ₹870 on nearly every claim.

**Models' stated totals contradict their own working.** On one claim the stated
payable was ₹41,555 while its own allowed heads summed to ₹58,525 — a ₹16,970
internal contradiction, detected without knowing the right answer.

**Self-consistency of the working differs sharply by model.** Anthropic's
line-item output reconciles on **43 of 100** claims; Google's on **0 of 98**.
That is a real and large model difference, and it is invisible to any
bottom-line metric: both models produce plausible-looking totals.

So the reconciliation is doing exactly what Phase 3 built it to do — catching
errors a bottom-line check cannot see — while being too strict to serve as a
gate whose flags you act on. Making it useful means separating "this answer is
wrong" from "this answer's working does not reconcile", and only acting on the
first.

### Still does not resolve

Self-consistency (+6, +10) and chain-of-verification (+8, −9) both have
intervals spanning zero at n = 100. Neither is established as helping or
hurting.

---

## 5. A results file destroyed by its own successor

The A1 variation study overwrote the 150-claim run's `results.json`. Both wrote
to `runs/a1_scaled/results.json`; the second replaced the first with no error
and no warning, and the only surviving record of a $5.83 run is its console
log.

That is **silent bug 15**, and it is the same shape as the rest: a plausible
file at a plausible path, containing the wrong run.

Fixed by deriving the filename from the configuration —
`n150_r2_v1_anthropic-google.json` against `n150_r1_v5_google.json` — and
refusing to overwrite an existing file without `--overwrite`. Six tests pin the
naming rule and the guard, and the harness reverts the rule to a constant
`"results"` and confirms they fail. **15 verified, 0 not.**

The console log was preserved as
`runs/a1_scaled/n150_r2_v1_anthropic-google.console.log`, so every figure in §2
is traceable. The per-claim records from that run are gone and re-running would
cost $5.83 against $3.80 remaining, so they stay gone. Recorded rather than
papered over.

---

## 6. What changed in the paper's claims

**Restored, having been withdrawn in Phase 2 for lack of power (4):**

1. PAL beats chain-of-thought: **+23.3 points [+15.0, +31.3]** at Anthropic.
2. Constrained structured output actively hurts: **0.0% [0.0, 2.5]** against
   59.0%, a 53-point gap.
3. The deterministic gate improves accuracy: **+38 to +42 points**, zero false
   alarms.
4. The Gemini judge is harmful: **−27 and −29 points**, intervals clear of zero.

**Strengthened (1):**

5. Claude-Haiku as judge is a rubber stamp: 0 of 100 flagged, miss rate
   100% [93, 100].

**New (3):**

6. Prompt paraphrasing moves `llm_direct` by 16 points (1.3%–17.3%) and
   `llm_cot` by 4. Prompt sensitivity is a property of the method.
7. Models mis-transcribe the bill they are given, by ₹20–870, on nearly every
   claim; their stated totals contradict their own per-head working by up to
   ₹16,970.
8. Line-item reconciliation succeeds on 43% of Anthropic's answers and **0%**
   of Google's — a large model difference invisible to bottom-line accuracy.

**Still unresolved, and stated as such (2):**

9. Provider differences within a method (CoT: +3.0 [−4.7, +10.3]).
10. Self-consistency and chain-of-verification, both spanning zero at n = 100.

**Must not be claimed:** that the line-item gate improves accuracy by 48
points. It flags ~100% of answers and its gain is an artefact of always falling
back to the engine.
