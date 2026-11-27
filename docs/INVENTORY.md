# Inventory

The machine-readable companion to `docs/EXPLAINED.md`: every library, model
file, dataset and machine detail, with sizes and SHA-256 hashes. Generated
13 October 2026 by a read-only scan of the lab PC. The full per-file hash list
for `data/raw` (980 files over 1 MB) and `data/processed` per-document JSON
(152 files) is in `docs/INVENTORY_FILES.md`.

Sizes in bytes; MB = bytes ÷ 1,048,576. Hashes are SHA-256 over the whole
file (Python `hashlib`). Files over 500 MB in `data/raw` were not hashed.

---

## 0. Findings that change plans

1. **The final trained models were never saved.** Every `model.safetensors`
   under `runs/` is the *intermediate* ContractNLI-stage checkpoint
   (`*-cnli-s<seed>`). The ombudsman-stage models whose scores are reported
   (A3 health 0.839 / 0.828 / …, A3-life 0.676 / …) were evaluated and
   discarded: `train_one()` in `src/bima/models/train_entailment.py` is called
   with no `save_to` for that stage. **There is no deployable entailment model
   on disk.** Recreating one means re-running stage 2 from the saved
   ContractNLI checkpoint: ~386 s per seed for InLegalBERT on the RTX A4000
   (`reports/02` §4).
2. **No B2 model and no BM25 index are saved.** B2 has predictions only
   (`runs/b2/predictions.json`); BM25 is built in memory on each run. The
   build plan's "BM25 index as a release asset" does not exist yet; both are
   seconds-to-minutes to rebuild on CPU.
3. **No lock file, and `requirements.txt` does not match the code.** It lists
   38 packages as `>=` floors; 23 are never imported; **torch, scipy,
   playwright and huggingface_hub are imported but not declared.**
   `pyproject.toml` declares no dependencies. Versions below come from
   `pip freeze` of the environment the results were produced in.
4. **The demo needs only pydantic.** `prototype/app.py` reaches 12 modules
   of `src/bima`; its only third-party dependency is pydantic (2.13.5). It
   loads no weights and nothing from `data/`.
5. **`data/raw/_browser_profile/`** is a Chromium profile from the Playwright
   crawler, including `Login Data`, `Web Data` and cookie stores. It is
   gitignored (under `data/raw/`). It must never be zipped, committed or
   uploaded. Recommend deleting it once crawling is finished (asks the owner
   first: build plan §7, "delete data").
6. `docs/PERMISSIONS.md` (row 10) lists fine-tuned Qwen2.5-0.5B weights in
   `runs/`. There are none: Qwen2.5-0.5B is only a base model in the user's
   Hugging Face cache, used unmodified by the exchangeability probe.

---

## 1. Machine and environment

| Item | Value |
|---|---|
| Python | 3.11.16 (Anaconda build), conda env `C:\Users\dc163\.conda\envs\bima` |
| Activation | `activate.ps1`: prepends the env's `Library\bin` (OpenSSL DLLs) and sets `PYTHONPATH=src`. The project is **not** pip-installed |
| OS | Windows 11 Enterprise, build 26200 |
| CPU | Intel64 Family 6 Model 151, 24 logical CPUs |
| RAM | 31.7 GiB |
| GPU | NVIDIA RTX A4000, 16 GiB, compute 8.6, driver 596.71 |
| torch | 2.14.0+cu126, CUDA available |
| transformers | 5.16.1 (recorded in every checkpoint `config.json`) |
| Disk C: free | 116.1 GiB of 930 GiB (12.5%) |
| Repository footprint | `data/` 12 GB, `runs/` 11 GB, `results/` 0.9 MB |
| HF cache (outside repo) | `C:\Users\dc163\.cache\huggingface\hub`, ~9.0 GB |
| Tests | 537 collected in 23 files, 0 collection errors |

## 2. Libraries

Installed version is what produced the results (`pip freeze`, 115 packages).
"Floor" is the only constraint `requirements.txt` gives. "Demo" = needed by
`prototype/app.py`. The build plan asks for pins: `requirements-demo.txt`
(Track A) and a full lock file are to be generated from the "installed"
column, not by hand.

### Imported by the project

| Package | Installed | Floor | Used for | Demo |
|---|---|---|---|---|
| pydantic | 2.13.5 | >=2.9 | PolicySpec, claim and award schemas | **yes** |
| pydantic-core | 2.46.5 | (dep) | pydantic | **yes** |
| annotated-types | 0.8.0 | (dep) | pydantic | **yes** |
| typing-extensions | 4.16.0 | (dep) | pydantic | **yes** |
| typing-inspection | 0.4.4 | (dep) | pydantic | **yes** |
| pydantic-settings | 2.15.0 | >=2.5 | `bima/config.py` | no |
| httpx | 0.28.1 | >=0.27 | LLM client, crawlers, downloads | no |
| pdfplumber | 0.11.10 | >=0.11 | CIS parser, schedule binding | no |
| pymupdf | 1.28.2 | >=1.24 | award, wording and rate-table PDF text | no |
| numpy | 2.4.6 | >=1.26 | statistics, models | no |
| scipy | 1.17.1 | **not declared** | statistics (`eval/stats.py`) | no |
| scikit-learn | 1.9.0 | >=1.5 | B2 logistic regression, isotonic, folds | no |
| lightgbm | 4.7.0 | >=4.5 | B2 | no |
| torch | 2.14.0+cu126 | **not declared** | A3 training, BGE-M3, exchangeability | no |
| transformers | 5.16.1 | >=4.46 | A3 encoders, exchangeability | no |
| tokenizers | 0.23.2 | (dep) | transformers | no |
| safetensors | 0.8.0 | (dep) | weights | no |
| sentence-transformers | 6.0.1 | >=3.2 | B1 BGE-M3 | no |
| rank-bm25 | 0.2.2 | >=0.2.2 | B1 BM25 | no |
| datasets | 5.0.1 | >=3.0 | fetching ContractNLI / LEDGAR | no |
| huggingface-hub | 1.29.0 | **not declared** | fetching transfer corpora | no |
| duckdb | 1.5.5 | >=1.1 | award database, corpus stats | no |
| playwright | 1.63.0 | **not declared** | browser crawler for insurer sites | no |
| uharfbuzz | 0.57.0 | ==0.57.0 | HarfBuzz text shaping for the appeal-letter PDF (₹ and Devanagari, `bima/appeal/pdftext.py`); one wheel, Apache-2.0 (HarfBuzz itself MIT); added 27 Nov (A5) | **yes** |
| pytest | 9.1.1 | >=8.3 | tests | no (dev) |
| ruff | 0.16.5 | >=0.7 | lint | no (dev) |
| pytest-cov | 7.1.0 | >=5.0 | coverage plugin | no (dev) |

### Fonts embedded in the appeal-letter PDF (committed, `src/bima/appeal/fonts/`)

Added 27 Nov 2026 (A5). Both **SIL Open Font License 1.1** (`fonts/OFL.txt`,
copied unchanged from the Noto repository); the OFL allows embedding and
redistribution with the licence, and subsetting (a "Modified Version" keeps the
licence; the Reserved Font Name rule does not apply to "Noto"). Pinned to
`notofonts/notofonts.github.io` commit `92d2ea74`, unhinted static Regular TTFs,
subset by `scripts/build_pdf_fonts.py` (fontTools 4.69.1, a build-time tool only,
installed with `pip install --target`, not in the demo). Hashes and the exact
subset ranges: `fonts/fonts.json`; the PDF writer refuses a font whose hash differs.

| File | From (sha256) | Size | Covers |
|---|---|---:|---|
| `NotoSans-Regular-subset.ttf` | NotoSans-Regular.ttf (`f3961a9c…`, 431,364 B) | 27,808 B | Basic Latin, Latin-1, Latin Ext-A, general punctuation, ₹ |
| `NotoSansDevanagari-Regular-subset.ttf` | NotoSansDevanagari-Regular.ttf (`9c7d9351…`, 184,228 B) | 160,992 B | Devanagari, Devanagari Ext, Vedic Ext, joiners; every layout feature kept |

Fetched 27 Nov 2026 from `raw.githubusercontent.com` (the release-asset host
refused the connection), one file at a time with a 2-second gap: the two TTFs
above and `fonts/LICENSE`. An English letter's PDF embeds only the Latin font
(about 20 KB a letter); a letter with Hindi embeds both (about 90 KB).

### Vendored for R7 only (`vendor/r7`, gitignored, not in the conda env)

`pip install --target vendor/r7 --no-deps`: rapidocr-onnxruntime 1.4.4,
onnxruntime 1.20.1, pyclipper 1.3.0.post6, shapely 2.0.6. They are used only by
`scripts/r7_synthetic_bill_reading.py`, which also imports pillow (listed
below as never imported, which is no longer true). Reinstall with the same
command; nothing in `src/` depends on them.

### Declared in `requirements.txt` but never imported

python-dotenv 1.2.3, typer 0.27.2, rich 15.0.0, pyyaml 6.0.3, tenacity 9.1.4,
requests 2.34.2, beautifulsoup4 4.15.0, lxml 6.1.3, tqdm 4.70.0, pypdf 6.16.2,
camelot-py 2.0.0, pdf2image 1.17.0, pillow 12.3.0, pandas 3.0.5,
sqlalchemy 2.0.52, psycopg 3.3.5, accelerate 1.14.0, peft 0.20.0,
evaluate 0.4.6, jiwer 4.0.0, wandb 0.29.0. Candidates for removal; no code
depends on them.

### Everything else installed (transitive or tooling)

aiohappyeyeballs 2.7.1, aiohttp 3.14.3, aiosignal 1.4.0, annotated-doc 0.0.5,
anyio 4.15.0, attrs 26.1.0, certifi 2026.7.22, cffi 2.1.1,
charset-normalizer 3.5.1, click 8.5.0, cloudpickle 3.1.2, colorama 0.4.6,
coverage 7.16.0, cryptography 50.0.1, dill 0.4.1, et-xmlfile 2.0.0,
filelock 3.32.5, frozenlist 1.8.0, fsspec 2026.6.0, greenlet 3.5.5, h11 0.16.0,
hf-xet 1.6.0, httpcore 1.0.9, idna 3.19, iniconfig 2.3.0, jinja2 3.1.6,
joblib 1.6.0, markdown-it-py 4.2.0, markupsafe 3.0.3, mdurl 0.1.2,
mpmath 1.3.0, multidict 6.7.1, multiprocess 0.70.19, mypy-extensions 1.1.0,
narwhals 2.25.0, networkx 3.6.1, opencv-python-headless 5.0.0.93,
openpyxl 3.1.5, opentelemetry-api 1.44.0, packaging 26.3,
pdfminer-six 20260107, platformdirs 4.11.7, playa-pdf 1.1.0, pluggy 1.6.0,
propcache 0.5.2, protobuf 7.36.1, psutil 7.2.2, psycopg-binary 3.3.5,
pyarrow 25.0.1, pycparser 3.0, pyee 13.0.1, pygments 2.21.0,
pypdfium2 5.13.0, python-dateutil 2.9.0.post0, rapidfuzz 3.14.6,
regex 2026.9.3, sentry-sdk 2.68.1, shellingham 1.5.4, six 1.17.0,
soupsieve 2.9.2, sympy 1.14.0, tabulate 0.10.0, threadpoolctl 3.6.0,
torchvision 0.29.0+cu126, tzdata 2026.3, urllib3 2.7.0, xxhash 4.0.1,
yarl 1.24.5.

## 3. Models

### 3a. Base models (downloaded, not trained here)

All from Hugging Face, loaded from the user cache (outside the repository).
Sizes from the cache; not hashed here (upstream artefacts with published
hashes). The in-repo copy of ModernBERT-large was hashed and **matches** the
`lfs_sha256` Hugging Face records for that revision.

| Model | Revision | File | Bytes | Used by |
|---|---|---|---|---|
| answerdotai/ModernBERT-large | 45bb4654a4d5 | model.safetensors | 1,583,544,840 | A3, A3-life |
| law-ai/InLegalBERT | 451113b6e004 | model.safetensors | 534,217,728 | A3, A3-life |
| google-bert/bert-base-uncased | 86b5e0934494 | model.safetensors | 440,449,768 | A3, A3-life |
| nlpaueb/legal-bert-base-uncased | 418b58a010be | model.safetensors | 440,449,796 | A3, A3-life |
| BAAI/bge-m3 | 9a0624b896d8 | model.safetensors | 2,271,064,456 | B1 dense retrieval (zero-shot) |
| Qwen/Qwen2.5-0.5B | 060db6499f32 | model.safetensors | 988,097,824 | exchangeability probe (unmodified) |

In-repo duplicate: `data/raw/transfer/models/models--answerdotai--ModernBERT-large/snapshots/45bb4654…/model.safetensors`, 1,583,544,840 bytes, `44510fec5d3a81a1877f225637b869495f18e55f6f23a09abb9be0acc030295f`.

### 3b. Weights trained in this project (ContractNLI stage only)

All 3-way sequence classifiers, float32, produced by
`src/bima/models/train_entailment.py --pretrain-contractnli` (lr 2e-5, batch 8,
max length 512, 2 ContractNLI epochs, fp16 autocast, gradient clip 1.0). Metric
columns are macro-F1 / accuracy on ContractNLI dev, from the sibling
`*-contractnli-s<seed>.json`. **These are not the models behind the A3
results** (finding 1).

| Path under `runs/` | Bytes | SHA-256 | CNLI dev F1 / acc |
|---|---|---|---|
| `a3/checkpoints/law-ai__InLegalBERT-cnli-s0` | 437,961,724 | `f0529c5412fbf17e3e4142d7b16bc7c9a287028ca58884b54381f43ce74edaf1` | 0.6437 / 0.6885 |
| `a3/checkpoints/law-ai__InLegalBERT-cnli-s1` | 437,961,724 | `39a08c6fddd89758ad2d25090a2175b4f7342c71a6fbc2330912cf4666dadced` | 0.6342 / 0.6741 |
| `a3/checkpoints/law-ai__InLegalBERT-cnli-s2` | 437,961,724 | `8ff06048cc95365cc91b683b41d7b2a83d63fc1a53392af0eb8a85b5ca0bc221` | 0.6529 / 0.6924 |
| `a3_life/checkpoints/answerdotai__ModernBERT-large-cnli-s0` | 1,583,355,740 | `d65a7e033dcd40b5b838071971d45b37c3af6e7f757c424ad0001c5bca1e677a` | 0.6694 / 0.7078 |
| `a3_life/checkpoints/answerdotai__ModernBERT-large-cnli-s1` | 1,583,355,740 | `bdb92cc01df72ebe8511b1017be3f41826a6378d523de7c019af3e3cdae9b3cf` | 0.6704 / 0.7078 |
| `a3_life/checkpoints/answerdotai__ModernBERT-large-cnli-s2` | 1,583,355,740 | `70199e895ba7b4c9f736aa1e43a18fcf1b609b03e423620c46869bf8b495f3b0` | 0.6652 / 0.7020 |
| `a3_life/checkpoints/google-bert__bert-base-uncased-cnli-s0` | 437,961,700 | `0ef81435623505053070a74a06221992eabbe3fa19eb010b31ad66ada7911233` | 0.6552 / 0.6914 |
| `a3_life/checkpoints/google-bert__bert-base-uncased-cnli-s1` | 437,961,700 | `da1a829ae5bd5bab79da3cb89cd46eaa1b65882f91e522013e04233a6e131570` | 0.6481 / 0.6866 |
| `a3_life/checkpoints/google-bert__bert-base-uncased-cnli-s2` | 437,961,700 | `d77f273f8a22bd740dea7e62357c5c798039ee6ebdb2ade8534ce2b48091e84c` | 0.6489 / 0.6827 |
| `a3_life/checkpoints/law-ai__InLegalBERT-cnli-s0` | 437,961,724 | `3b664341693c193a7c9e7e9a68990a368c733ccccc992be1066a9d29db63ea64` | 0.6600 / 0.6972 |
| `a3_life/checkpoints/law-ai__InLegalBERT-cnli-s1` | 437,961,724 | `c14ffbaaf76809a9348a85e779fdf1cd74f2d57fbf8bcdca324476bb2ee19eae` | 0.6392 / 0.6779 |
| `a3_life/checkpoints/law-ai__InLegalBERT-cnli-s2` | 437,961,724 | `9fa08032a07c9253c314c36c2e2496641db30a6a2ecdac5ccb24dee6f1392b33` | 0.6516 / 0.6933 |
| `a3_life/checkpoints/nlpaueb__legal-bert-base-uncased-cnli-s0` | 437,961,724 | `8927f3b5e4db4e3c9b1d3eff326c14afe81e2b4a99e80d5ee079b695d007e211` | 0.6756 / 0.7184 |
| `a3_life/checkpoints/nlpaueb__legal-bert-base-uncased-cnli-s1` | 437,961,724 | `8be703056fbaff24e92103e5db8f9396a79fc6c37d4868cde74205fa75e0eb2c` | 0.6578 / 0.7001 |
| `a3_life/checkpoints/nlpaueb__legal-bert-base-uncased-cnli-s2` | 437,961,724 | `c7f43306ee113b493d3ccc39f96fb9ee65033b1d8012f9dad4865b060c6cc0a8` | 0.6554 / 0.6991 |
| `a3_life_preBug18/checkpoints/law-ai__InLegalBERT-cnli-s0` (superseded) | 437,961,724 | `bbe082739abe44d7ed0da07f6250e4361b3d454045ef8b2f42de8552948aa8f9` | 0.6593 / 0.7020 |
| `a3_life_preBug18/checkpoints/law-ai__InLegalBERT-cnli-s1` (superseded) | 437,961,724 | `7367d86b0ef4a062354a156f5e34f1b6dbb2e07439c175aec9fe9c769f1e4f96` | 0.6112 / 0.6490 |
| `a3_life_preBug18/checkpoints/law-ai__InLegalBERT-cnli-s2` (superseded) | 437,961,724 | `c4f99de4e0fea9c861e5cf66fa1153b538ea55d9512b972478e5367c022b0555` | 0.6446 / 0.6808 |

Total: 11,319,493,008 bytes (10.54 GiB), all gitignored. Each folder also has
`config.json` and tokenizer files.

### 3b-2. Demo models built 14 October (`models/`, gitignored)

Built by `scripts/build_demo_models.py`; every file's sha256 and size is in
`models/MANIFEST.json`, and each artefact's check against its reported number
is in `models/build_records/`. Total 421.7 MB.

| Artefact | Files | Bytes | Check |
|---|---|---|---|
| `entailment/` (InLegalBERT + CNLI, seed 0) | config, model.safetensors, tokenizer, tokenizer_config | 437,961,724 (weights) | test macro-F1 0.8192 (reported seed 0: 0.8232); clean 0.6818; CPU reload 32/32 |
| `outcome/model.joblib` | one `OutcomePredictor` | 555,852 | grouped 5-fold 0.819 |
| `bm25/index.pkl` | BM25Okapi + citation fields | 2,976,996 | B1 nDCG@10 0.3489 (reported 0.3497) |

Finding 1 above still holds for the *evaluated* models; these are rebuilt to
the same recipe and checked against the reported numbers.

### 3c. API models (no weights)

Provider and exact model IDs per experiment are in `docs/PAPER_FACTS.md`
item 7. The client's model map (`src/bima/models/llm.py`):
`anthropic/claude-haiku-4.5`, `google/gemini-2.5-flash-lite`,
`openai/gpt-5-nano` (A1 n = 12 only), `anthropic/claude-sonnet-4.5` (declared
as "strong"; use not recorded), all through OpenRouter.

## 4. Datasets

The 67-dataset register is `docs/data_catalogue.html` (built by
`scripts/build_data_catalogue.py`, 24 September). This section lists what is
on disk now and flags changes since the register was built.

### 4a. `data/raw` (gitignored; 9,270 files, 11.43 GB)

| Folder | Files | MB | Contents |
|---|---|---|---|
| `cio_awards/` | 347 | 5,078.6 | Ombudsman monthly award PDFs (346) + download log |
| `transfer/` | 669 | 1,769.1 | ContractNLI, CUAD, LEDGAR, LegalBench caches; ModernBERT base copy |
| `life_wordings/` | 2,526 | 1,595.3 | life policy documents (2,525 PDFs) |
| `ejagriti/` | 1,242 | 916.9 | consumer-commission judgments |
| `wordings/` | 403 | 508.9 | general-line policy wordings (402) |
| `cis/` | 252 | 210.8 | Customer Information Sheets (251) |
| `_browser_profile/` | 2,536 | 206.7 | crawler browser profile: **sensitive, see finding 5** |
| `health_wordings/` | 215 | 181.3 | the health policy documents for V1 step 1 (214 PDFs; manifest lists 223 rows) |
| `_superseded/` | 592 | 169.0 | first e-Jagriti harvest (orderType=1), kept for comparison |
| `schedules/` | 353 | 165.9 | specimen policy schedules (352) |
| `cio_books/` | 124 | 81.6 | Ombudsman bound books (123) |
| `reference/` | 11 | 20.4 | CGHS / PMJAY rate PDFs |
| `cio_reports/`, `gi_council/` | 0 | 0 | empty |

Change against the plan: the plan says "211 health wordings". On disk:
`data/manifests/health_policy_docs.csv` has 223 rows and
`data/raw/health_wordings/` holds 214 PDFs. V1 step 1 will report against
what is on disk and explain the difference.

### 4b. `data/processed` (gitignored; 172 files, 468 MB)

| File | Bytes | Rows | SHA-256 |
|---|---|---|---|
| `awards.jsonl` | 57,423,320 | 9,832 | `34647c33651b26ea501b08e50151c9218d586cf59ed1a9f8976971e04198cca4` |
| `awards.jsonl.bak` (pre-reclassification) | 57,406,014 | 9,832 | `c92391f7c5ccb25120e7ab7aa9477923a2cbc21e9bc3c52ecf41366d300e79b5` |
| `awards_recent.jsonl` | 84,389,941 | 8,612 | `17ce2a78bafd07a38e2182d6bd5cce0c01bb4370aa4726b86b25176c73056196` |
| `awards.duckdb` | 56,373,248 | — | `553c5273e63bda7c78eeacdcbb5117d822488ff1eb0530045733b63c52dba25b` |
| `awards_recent.duckdb` | 79,441,920 | — | `44c8325613705c5415952d770e117836672282c9c297f482cd54f867cb44372b` |
| `a3_entailment/train.jsonl` | 6,444,645 | 2,812 | `ddab9cfc9b84db8e5403bdc60d686a8951eb623c747ba292ec5386d2cf01deb4` |
| `a3_entailment/dev.jsonl` | 890,339 | 254 | `ab2bc8797ea6b9f45cf86016c80402c6a67d0fce7e3fd2b107319ce866500335` |
| `a3_entailment/test.jsonl` | 1,259,073 | 353 | `5b9f40ebf2822d53e64459c07350ac7620878d0164cf7bc0c314beeb1e6783c6` |
| `a3_life_entailment/train.jsonl` | 6,450,854 | 1,870 | `baf33e695d6ca90a44479cd18ca6407ca1e6fdd0e25e36fa9ee391a543b527ab` |
| `a3_life_entailment/dev.jsonl` | 217,009 | 29 | `b905962a831a7da9d1c6b64df352282953823f69e8c5da5fcf27c039f04b0d87` |
| `a3_life_entailment/test.jsonl` | 1,891,977 | 415 | `f1ef1168f0a2f41f53b5a1e2ec8ec3ea9fa4b68a5934158995b615fb3502da10` |
| `a3_life_entailment/manifest.json` | 2,630 | — | `416c6bace263a9dd1703d18e8380df1bf1d1d8988bde2ade1a6da2e73b0c1374` |
| `contractnli/train.jsonl` | 77,823,783 | 7,191 | `bd9d4be610f534ff9aac39f6764cb17bc44c3d4848af6772fd47a4a483d07d33` |
| `contractnli/dev.jsonl` | 12,096,270 | 1,037 | `6dc453d66f1805450af91de805076c7c3e32ee231d3d84ea8b5e9baac3ad6b5a` |
| `contractnli/test.jsonl` | 22,568,584 | 2,091 | `a95a6f99428194741cb4b43fb56e7b913aa1faf403186e01b31f9de8d4abef52` |
| `ejagriti_cases.jsonl` | 1,135,490 | 1,242 | `08a781485a66c08dda5cf49df069e3fc3e316a6a7a888ca94fbfe7bf5e524887` |
| `life_corpus_verified.csv` | 482,440 | 2,428 | `00fe6b47664f68c426278c6a8e64357541e12dd6b146baf2efa9a88a2079ed3b` |
| `wording_findings.jsonl` | 314,125 | 402 | `331725e6fb00fe5ae6c960969b4f4c2ef9990e709f51f4defb5b6399cc086c48` |
| `_superseded/ejagriti_cases_ordertype1.jsonl` | 558,236 | 590 | `d4e9d698f5d1314f4d1c61580767316d062e4e747a42623f14f200c621c19fc2` |
| `cis_extracted/` (76 JSON) | 380,998 total | 76 | per file in `INVENTORY_FILES.md` |
| `policy_specs_bound/` (76 JSON) | 403,072 total | 76 | per file in `INVENTORY_FILES.md` |

ContractNLI: 7,191 + 1,037 + 2,091 = 10,319 examples, matching the published
dataset.

### 4c. `data/reference` (committed)

| File | Rows | SHA-256 |
|---|---|---|
| `cghs__New_CGHS_rate_list_2020.csv` | 1,791 | `b14dd0049cc45ed25324fae6720c68544d10f7031b89588fa6ff6c05b3062467` |
| `cghs__Rate_List_Delhi_NCR.csv` | 1,776 | `49b3e2db4d95526396f22ca48be0e4648976ceac7e4e039aa7dc2af2e2b46d96` |
| `cghs__Rate_list_Delhi_NCR_2014.csv` | 1,776 | `74d4d8e82354996675ba3a053388c3003bbffa94b29f72e4493e32ce022ba78b` |
| `cghs__Bhopal_CGHS_Rate_List_2014.csv` | 1,776 | `0edd0f26fec8bb5433bca52a1deebc006ca3a26517883f5057695defcad1e741` |
| `pmjay__HBP-2.0-Package-master.csv` | 1,594 | `91c3ddce79a929dd8751e6549825b98268c912048693814f7d97836645fa9f04` |
| `pmjay__National-Master-for-Website_0.csv` | 960 | `f2d6d674dbb83d8b0bd4d9d876ce7392ac301062dd64b66725ce4c5d1b15083c` |
| `irdai_non_payable_items.csv` | 145 | `5dc480c49978f183a1c1fc3089751ac1d8a5338b5b0e2edbcf918c4083614a8c` |
| `irdai_standard_exclusions.csv` | 18 | `b3979e72ad9ee40e7606150ab0b8d558e86c10cc782720a1ae40700caf4ddcd5` |
| `proportionate_deduction_exemptions.csv` | 9 | `de0d9f55f5a51d009944ae4cd757f1c9a2de535ec1d2560b33fb51514b00be69` |
| `policy_schedule_layout.json` | — | `bae68a8756555813654fe6f1b771b611e0c4bb829bfa7d20178abe7a66f0a5e8` |

### 4d. `data/manifests` (committed)

| File | Rows | SHA-256 |
|---|---|---|
| `insurer_docs_wayback.csv` | 44,474 | `00b708c0c0053b619b564b768ab8b4a2836371bdf5698d491d7a04fc81ca254c` |
| `_backup_insurer_docs_wayback_life.csv` | 44,162 | `c2fefdeaaa41ae542b7b027a2b26de55a1b94c66b75f64853338177d18f3c929` |
| `insurer_docs_all.csv` | 3,497 | `1bcec80914915c7b26acd7e69321c07d19182cc946044c60cecaad03b481e43a` |
| `insurer_docs_manifest.csv` | 3,497 | `f3fe005388eac445875c6618089cfe39cf9c3e3aa1aad050f8720be895fd645b` |
| `life_policy_docs.csv` | 2,523 | `bd5520460b3c8687c25a721a1f0594bed28bc24c40a816c2fa92b5d59d391a94` |
| `insurer_docs_browser.csv` | 635 | `1688868ccea56ad456fedf470d2b640587fe5a893a4937c8febae175c5cc9eca` |
| `cio_manifest.csv` | 437 | `da8594bee8f96746aa6ad652df6ba489339a87bc4fa258e57bf2a66e35f60d87` |
| `wordings_manifest.csv` | 419 | `d4e15963db397919bc8db5cae84287d00df2b0916cefea4da2079f4061a6cd0d` |
| `policy_schedules.csv` | 358 | `fb48e514d424037b6c604406555bec923a0514c683502583425c0e47f21a0a05` |
| `cis_manifest.csv` | 269 | `e665e61076c3a155025f7c6485b557b923760a9e136f40d7e74b685d9bde197c` |
| `cis_classified.csv` | 251 | `bd09e5a55c8d88bd12dbbe22879b1ac1ea8167db5dd9da49bac63fcc218fe036` |
| `health_policy_docs.csv` | 223 | `c1983546351f3674d4b1d31c3bf2d1cba8279c4cf2ea4a62cc8629444bba15ec` |
| `cio_books_manifest.csv` | 142 | `d76a5f47b95af4085940f78bcaee1388e9f2853379801175f78bea79b7784eea` |
| `cio_books_dedup.csv` | 123 | `408cc3e6880bd8f251391fa98a4bd887344a14667f346892b101c0870d717066` |
| `cio_domain_sweep.jsonl` | 1,532 | `4cde4e516090325cf281365a0d34a982eb50ed268b8f6963d566f56ab7086f1a` |
| `cdx_raw.jsonl` | 659 | `64fdcefb5959db124c90d3dd1ab9c45010c1f8500e4aa30ac1e446ca41efc59d` |
| `ejagriti_discovery.json` | 175 | `348ea1c30c466d5882840ee3043c39459d4f876080c8742c2b5f2e23cf9f3ff6` |
| `ejagriti_commissions.json` | 54 | `50b690455494d5c908c6b2de6b2954e2a88bfb0cb2db1b8188be91ee04d4f886` |
| `robots_positions.json` | 53 | `be5385e2afe0dddaae11b71d19b780da7daaff9d893a1ad657553a6db3fbb38b` |
| `insurer_index_probe.json` | 45 | `83453d08022850b6f97f095b9b309ad3d1915476ed4f22e7d6d42f5d829e8722` |
| other probes (`ejagriti_probe`, `ejagriti_schema`, `irdai_probe`, `ncdrc_probe`, `rate_tables`, `rate_tables_wayback`, `transfer_corpora`, `contractnli_cuad`) | small | per file in `INVENTORY_FILES.md` |

### 4e. Results and run files

`results/*.json` (committed) and `runs/*/*.json` (per-run results;
checkpoints gitignored). See `docs/PAPER_FACTS.md` for which run produced
which number. `runs/a1_scaled/` holds the paraphrase-study JSON and the
**console log** that is the only record of the 150-claim A1 main run
(bug 15).

## 5. Large files (> 50 MB), all outside git

18 checkpoints (12.6 GB); the in-repo ModernBERT base copy (1.5 GB); six
`data/processed` files (the two award JSONL files, the backup, two DuckDB
databases, ContractNLI train); 24 raw Ombudsman PDFs, three over 500 MB
(largest 691.4 MB, unhashed). Covered by `.gitignore` (`runs/`,
`*.safetensors`, `data/raw/`, `data/processed/`, `*.jsonl`, `*.duckdb`).

## 6. Regenerating this file

The scan is read-only and took ~8 minutes. A script to regenerate it
(`scripts/build_inventory.py`) is a Track B follow-up. Until then, this file is
a dated snapshot, and the hashes are the reference for `scripts/fetch_models.py`.
