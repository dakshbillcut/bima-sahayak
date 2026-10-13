# Bima Sahayak

Grounded claim adjudication for Indian health insurance: extract a policy into a
machine-readable spec, read a hospital bill, and compute the settled amount
deterministically rather than asking a language model to do arithmetic.

See [data_and_execution_plan.md](data_and_execution_plan.md) for the research
plan and [docs/STATUS.md](docs/STATUS.md) for what has actually been built and
verified so far, including the corrections that the acquisition sprint forced
on the plan's assumptions.

## Setup

The Python environment lives at `C:\Users\dc163\.conda\envs\bima` (Python
3.11). Activate it from the project root:

```powershell
. .\activate.ps1
```

That script exists because of a real trap on this machine: Anaconda keeps its
OpenSSL DLLs in `Library\bin`, and launching `python.exe` without that
directory on `PATH` makes the `ssl` module fail to import. Every HTTPS request
then dies with `unknown url type: https`, which reads like a network outage but
is a `PATH` problem. `conda` itself fails the same way.

Then:

```powershell
copy .env.example .env      # optional, see "Credentials" below
python -m pytest tests/ -q
```

## Pipeline

Run in order. Each stage is resumable and safe to re-run.

```powershell
# 1. Discover what exists. The Ombudsman publishes no index, so the archive
#    has to be reconstructed from the Wayback CDX index plus URL probing.
python -m src.bima.acquisition.cdx          # Wayback CDX sweep -> manifests
python src/bima/acquisition/cio_probe.py    # probe URL-derivable Book digests
python scripts/dedupe_books.py              # the server is case-insensitive

# 2. Download. Live first, Wayback snapshot as fallback.
python -m src.bima.acquisition.download --manifest data/manifests/cio_books_dedup.csv --dest data/raw/cio_books --url-col url --wayback-col _none
python -m src.bima.acquisition.download --manifest data/manifests/cio_manifest.csv --dest data/raw/cio_awards

# 3. Build the structured award corpus (DuckDB + JSONL).
python scripts/build_award_db.py

# 4. Emit the IRDAI reference tables.
python -m src.bima.reference.exclusions
python -m src.bima.reference.non_payable

# 5. Insurer policy wordings and Customer Information Sheets.
python scripts/probe_insurers.py            # find each insurer's document index
python -m src.bima.acquisition.insurer_crawler

# 6. Download the CIS and classify them by READING them. Filename-based
#    health detection misses ~53% of health CIS, because public-sector
#    insurers name products by acronym (ASP-N, NMPP, NYIMP, UHIP).
python scripts/fetch_and_classify_cis.py
python scripts/test_cis_extraction.py       # the A2 extraction baseline

# 7. Consumer-commission judgments, live from January 2025.
python -m src.bima.acquisition.ejagriti
python scripts/check_ejagriti_pdfs.py

# See the claims engine produce an audit trail on a realistic claim.
python scripts/demo_adjudicate.py
```

## Layout

```
src/bima/
  acquisition/    cdx.py, cio_probe.py, download.py, insurer_crawler.py
  parsing/        award_parser.py      split bundled PDFs into single awards
  engine/         claims.py            the deterministic claims engine
  schemas/        policy_spec.py, bill.py, claim.py, award.py, provenance.py
  reference/      exclusions.py (Excl01-18), non_payable.py (145 items)
  config.py       settings, all credentials optional

data/
  manifests/      what exists and where (versioned, small, reproducible)
  raw/            downloaded PDFs (gitignored)
  processed/      awards.duckdb, awards.jsonl
  reference/      the IRDAI tables as CSV
  gold/           hand-built gold PolicySpecs

scripts/          one-off surveys, diagnostics and corpus builders
tests/            pytest suite
```

## What the data turned out to be

Three things measured during acquisition that contradict the plan, and that
anyone working on this needs to know before they start:

1. **The monthly ombudsman archive is ~99% life insurance** — one health PDF
   in 273 bundles. The health corpus comes from the `GIC/mediclaim` Book
   digests, whose URLs are derivable but which the Wayback index barely
   captured. 3,338 health awards, recovered by probing.
2. **The CIS does not contain the sum insured.** It is a product template that
   says "Kindly refer to Your Policy schedule". A `PolicySpec` therefore needs
   *two* documents: the CIS or wording for the rules, and the policy schedule
   for the per-customer values.
3. **Filename-based classification is systematically biased.** Public-sector
   insurers name products by acronym (`ASP-N`, `NMPP`, `UHIP`), so filtering
   on filenames silently drops most of the New India / United India /
   National / Oriental catalogue — a large share of India's health cover.
   Classify by content.

## The two design commitments

**Provenance is enforced by the type system.** A `Sourced[T]` value cannot be
constructed without an `Evidence` span naming a page and quoting the text. A
value of `None` means "the document does not state this", which is a different
claim from "extraction failed" and different again from a default. Insurers
routinely deny on grounds a policy does not contain, so "the policy is silent"
has to be representable — the same distinction ContractNLI models with its
`NotMentioned` class.

**The claims engine is ordered, and the order is the point.** Applying co-pay
before the sum-insured cap, or the deductible after co-pay, changes the answer
by thousands of rupees on a single claim. The order is stated once in
`engine/claims.py`, tested, and every step emits a `DeductionStep` naming the
rule, the clause and the rupees. The output is not a number, it is an audit
trail. This is the control arm that the A1 experiment measures LLMs against.

## Credentials

**Nothing here requires an API key.** Data acquisition, PDF parsing, the award
corpus, the reference tables, the claims engine and the encoder experiments
(A3, B1, B2) all run offline. Keys unlock specific experiment arms only; see
`.env.example` and `Settings.missing_for()` in `src/bima/config.py`.

| Variable | Unlocks | Needed? |
|---|---|---|
| `ANTHROPIC_API_KEY` | A1 LLM arms, A2 extraction ladder, B4 LLM-as-judge | Yes, for those arms |
| `WANDB_API_KEY` | experiment dashboard | Optional, falls back to local logs |
| `HF_TOKEN` | gated HF repos only | Not needed for the chosen models |
| `OPENAI_API_KEY` / `GOOGLE_API_KEY` | cross-provider comparison | Optional |

The ASR model (`vasista22/whisper-hindi-large-v2`, Apache 2.0) and the transfer
corpora (InLegalBERT, ContractNLI, CUAD, LEDGAR) are all ungated.

## Licensing

The transfer-learning stack is deliberately kept to CC-BY and MIT sources:
InLegalBERT (MIT) → LEDGAR → CUAD → ContractNLI (all CC BY 4.0). Adding ILDC or
IL-TUR would make any derived model non-commercial, so that choice is left
explicit rather than made by accident.

Nothing on the Ombudsman site, the GI Council site, or any insurer site carries
an affirmative licence statement. Redistribution rights for the corpus need
clearing before release; see the open questions in `docs/STATUS.md`.
