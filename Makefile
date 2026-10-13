# Convenience targets. On Windows run the python commands directly, or use
# `. .\activate.ps1` first so `python` resolves to the project environment.

PY := python

.PHONY: test lint harvest download parse cis insurers ejagriti reference demo all

test:
	$(PY) -m pytest tests/ -q

lint:
	$(PY) -m ruff check src tests scripts

## Stage 1: discover what exists. Run this before anything else.
## The Ombudsman publishes no index, so the archive is reconstructed from the
## Wayback CDX index plus direct URL probing.
harvest:
	$(PY) -m src.bima.acquisition.cdx
	$(PY) src/bima/acquisition/cio_probe.py
	$(PY) scripts/dedupe_books.py

## Stage 2: pull the PDFs down. Resumable; safe to re-run.
## Most of this comes from Wayback, not the live site.
download:
	$(PY) -m src.bima.acquisition.download --manifest data/manifests/cio_books_dedup.csv --dest data/raw/cio_books --url-col url --wayback-col _none
	$(PY) -m src.bima.acquisition.download --manifest data/manifests/cio_manifest.csv --dest data/raw/cio_awards

## Stage 3: build the structured award corpus (DuckDB + JSONL).
parse:
	$(PY) scripts/build_award_db.py

## Insurer documents: find the index pages, crawl them, then classify the
## CIS by CONTENT. Filename-based health detection misses ~53% of health CIS
## because public insurers name products by acronym.
insurers:
	$(PY) scripts/probe_insurers.py
	$(PY) -m src.bima.acquisition.insurer_crawler

cis:
	$(PY) scripts/fetch_and_classify_cis.py
	$(PY) scripts/test_cis_extraction.py

## Consumer-commission judgments, live from Jan 2025. Schema was recovered
## from the API's own validator; see docs/STATUS.md.
ejagriti:
	$(PY) -m src.bima.acquisition.ejagriti
	$(PY) scripts/check_ejagriti_pdfs.py

reference:
	$(PY) -m src.bima.reference.exclusions
	$(PY) -m src.bima.reference.non_payable

## The deterministic claims engine, on a realistic claim, with the audit trail.
demo:
	$(PY) scripts/demo_adjudicate.py

all: harvest download parse reference insurers cis test
