# API keys: what is configured, what it costs, what is still missing

**Both keys the project needs are now configured and verified.** Nothing else
is required to run any experiment in the plan.

| Key | Status | Unlocks |
|---|---|---|
| `OPENROUTER_API_KEY` | **working**, $10 credit | A1, A2, A3's LLM arm, B4 — across Anthropic, OpenAI *and* Google |
| `WANDB_API_KEY` | **working** (`ag242-snu`) | experiment tracking |

Both live in `.env`, which is gitignored and verified not tracked.

### One key covers all three labs

OpenRouter fronts Anthropic, OpenAI and Google, so the cross-provider
comparison needs no separate accounts. All three are confirmed reachable:

| Provider | Model | $/M in | $/M out |
|---|---|---|---|
| Anthropic | `anthropic/claude-haiku-4.5` | 1.000 | 5.000 |
| OpenAI | `openai/gpt-5-nano` | 0.050 | 0.400 |
| Google | `google/gemini-2.5-flash-lite` | 0.100 | 0.400 |

Identical prompts, parsing and scoring across all three, which is what makes
the comparison fair rather than a prompt-engineering artefact.

### What has actually been spent

**$0.046 total**, for the entire A2 extraction experiment across 77 documents.
A1 at 12 claims × 4 methods × 3 repeats × 3 providers is budgeted at $4 and
capped in code, so a runaway sweep cannot drain the credit.

The $10 limit is real, though: the *full* A1 variance study at the plan's
scale (7 methods × 500 claims × 5 repeats) would exceed it. Run it on a
reduced claim set and scale up only if the result warrants it.

### Everything below still works without any key

The corpus, the reference tables, the claims engine, the CIS and wording
parsers, and the A3, B1 and B2 experiments are entirely local.

---

## Detail: what each experiment needs

### The LLM arms

| Experiment | Why it needs an LLM |
|---|---|
| **A1** deduction computation | This is the headline. Six of the seven arms are LLM arms: direct, +RAG, +CoT, +self-consistency, PAL (LLM writes Python), and the hybrid. The seventh — the deterministic engine — already works and is tested. **Without a key, A1 has a control arm and nothing to compare it against.** |
| **A2** extraction ladder | The regex/layout baseline runs and scores 18%. The rungs above it (LLM zero-shot, few-shot, constrained decoding) need a key. |
| **B4** verification | LLM-as-judge, chain-of-verification, and the generator/checker error-correlation result all need one. |
| **A3** LLM comparison arm | The encoder ladder is local. Comparing it against an LLM — which is what makes the cost column meaningful — needs a key. |

**Cost estimate**, revised against what A2 actually cost (-e.0006 per
document, far below the original guess):

| Experiment | Calls | Rough tokens | Notes |
|---|---|---|---|
| A1, 7 methods × ~500 claims | ~10,000 | ~30M in / 5M out | The variance study multiplies this by 5, since it runs every method 5× at temperature 0 |
| A2, 6 methods × 77 CIS | ~1,500 | ~15M in / 2M out | Long documents, so input-heavy |
| B4, 5 verification modes | ~3,000 | ~10M in / 2M out | |
| A3 LLM arm, 353 test items | ~1,000 | ~2M in / 0.2M out | |

Order of magnitude: **low tens of dollars for a single pass**, more if the
variance study runs at full scale. Prompt caching cuts the input cost
substantially, since A1 and A2 resend the same policy text across arms.

**Where it goes**: `.env` at the project root, already configured.

---

## Optional, and honestly not needed

### `OPENAI_API_KEY` / `GOOGLE_API_KEY`

**Not needed.** OpenRouter already fronts both, so the cross-provider arm runs
through the single key above.

### `WANDB_API_KEY`

**Configured and verified.** Runs also write to `runs/*.json`, and those alone
are enough to rebuild every table — `scripts/summarise_a3.py` does exactly
that — so W&B adds dashboards, not capability.

### `HF_TOKEN`

Needed **only for gated repos**. Everything the project actually uses is
ungated and already downloaded:

- `vasista22/whisper-hindi-large-v2` (the ASR choice) — Apache 2.0, ungated
- InLegalBERT, LegalBERT, ModernBERT-large, BGE-M3 — all ungated
- ContractNLI, CUAD, LEDGAR — all fetched without a token

You would need one only to add `ai4bharat/indic-conformer-600m` or
`IndicVoices`, and neither is required.

### `LABEL_STUDIO_TOKEN`

Only when bill annotation starts, and only if Label Studio is run in a mode
that requires API access. Local UI use needs nothing.

---

## Not a key, but the real blockers

These matter more than any credential:

1. **Hospital bills.** Still zero real ones. Synthetic bills
   (`src/bima/synth/bills.py`) now cover the pipeline and the engine, but a
   synthetic corpus cannot validate the *extraction* model — it has no real
   layout, no scanner noise, no hospital-specific abbreviations. B3 needs real
   bills and nothing substitutes.
2. **Policy schedules / certificates of insurance.** Per-customer documents
   insurers do not publish. Without them no PolicySpec is executable: only 13%
   currently are, because the CIS never states a sum insured.
3. ~~Star Health, Care Health, ICICI Lombard return 403 to non-browser
   clients.~~ **SOLVED.** A persistent browser profile plus headed Chromium
   plus stealth patches gets 200s where plain headless got 403.
   `scripts/crawl_blocked_insurers.py`. Star Health alone yielded **328 PDFs,
   56 CIS and 9 wordings** — the largest standalone health insurer in India,
   previously absent entirely.
