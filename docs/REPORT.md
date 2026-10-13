# Bima Sahayak — full work report

Everything built, every result, and — at least as usefully — everything that
turned out to be wrong. Written 16 September 2026.

**~13,400 lines of Python across 84 files · 275 tests passing · 8.0 GB corpus.**

Every result here except A2 was produced with **no API key at all**. A2 cost
**$0.046** in total.

---

## 1. The headline result

**A transfer-learned 109M encoder matches a 396M one at a quarter of the cost.**

| Model | Params | macro-F1 | ms/example |
|---|---|---|---|
| ModernBERT-large | 396M | **0.839 ±0.011** | 17.8 |
| **InLegalBERT + ContractNLI** | **109M** | **0.828 ±0.014** | **4.5** |
| InLegalBERT | 109M | 0.794 ±0.013 | 4.4 |
| bert-base-uncased | 109M | 0.774 ±0.022 | 4.5 |
| legal-bert-base-uncased | 109M | 0.774 ±0.012 | 4.4 |

The plan's proposed transfer chain — InLegalBERT → ContractNLI → ombudsman —
is confirmed: **+0.034 macro-F1 over InLegalBERT alone, about 2.5 sd.** It
closes almost the entire gap to a model 3.6× its size, and McNemar finds no
significant difference between them (p = 1.0000).

Where the gain lands matters more than the average. ContractNLI transfer
lifts the **ENTAILED** class from 0.680 to 0.749 — the hardest class, the one
requiring a judgement that the insurer was *right*. ContractNLI teaches
exactly "does this document support this claim", so the gain arrives where
the theory says it should.

Two secondary findings from the same table:

- **LegalBERT gives no advantage over plain bert-base** (0.774 vs 0.774).
  Whatever InLegalBERT contributes is specific to *Indian* legal text, not
  legal register generally.
- **NOT_MENTIONED is flat at ~0.93 across the entire ladder.** bert-base is as
  good at it as a 396M encoder. The whole spread between models comes from the
  two hard classes — the best evidence the task measures adjudication rather
  than keyword detection.

---

## 2. Data acquired

| Corpus | Volume | Status |
|---|---|---|
| Ombudsman awards, parsed | **9,832** (3,525 health, 5,930 life) | working |
| Award PDFs | 346 monthly bundles + 123 book digests | 5.5 GB |
| Policy wordings, general | **400** (93 health by content) | working |
| **Policy documents, life** | **2,430** downloaded, 90% verified real contracts | complete |
| Archived PDFs, 23 life insurers | **43,891** | manifest complete |
| Customer Information Sheets | **243** (77 health by content) | working |
| e-Jagriti consumer cases | **1,242** judgments, all 54 commissions | complete |
| NCDRC (apex forum, ~24pp judgments) | reachable, undocumented id | route confirmed |
| CGHS rate list 2020 | **1,791 procedures** | extracted to CSV |
| PMJAY HBP 2.0 master | **1,594 codes** | extracted to CSV |
| IRDAI standard exclusions | 18/18 | hand-keyed |
| IRDAI non-payable items | 145/145 (67/37/23/18 split) | hand-keyed |
| ContractNLI | **10,319** examples | exact match to paper |
| CUAD / LEDGAR | 510 contracts / 60,000 provisions | downloaded |

### The day-one gate, and what it revealed

The plan called the Wayback CDX harvest "the single gate on the whole
project", with a 500-award escalation threshold. It cleared — but the
interesting part was what it exposed.

**The monthly ombudsman archive is ~99% life insurance.** Of 273 bundles:
78 maturity, 64 death claim, 59 mis-selling, 56 miscellaneous… and **one**
health PDF. Had the project relied on it for health ground truth, as the plan
implied, there would have been nothing.

**The recovery:** CDX had captured exactly one health file,
`Mediclaim-Book14.pdf`. That filename implies Books 1–13 exist, and the `LIC/`
captures confirmed the naming convention. Probing it directly recovered **19
mediclaim books the archive never indexed** → 3,525 health awards.

**The number that justifies the whole approach:** of 410 award PDFs
downloaded, only **4 came from the live site — 163 from Wayback snapshots**.
The archive is substantially gone from cioins.co.in.

---

## 3. Experiments

### A1 — deduction computation

The deterministic engine is **complete and tested** (24 tests). The six LLM
arms are now unblocked — the OpenRouter key works and A2 proved the client
end to end — but A1 has not been run yet.

`scripts/demo_adjudicate.py` on a realistic ₹2.61 L claim: a ₹20,000 room
upgrade triggers **₹71,750** of proportionate deduction. **The hidden penalty
is 3.6× the visible one**, and every rupee cites a clause and page.

### A2 — CIS extraction ✅

Same 77 health CIS, same product-rule fields, like-for-like.

| Arm | Mean rule fill | Schema valid | Cost |
|---|---|---|---|
| regex / layout baseline | 18.0% | n/a | free |
| **LLM (gemini-2.5-flash-lite)** | **53.6%** | **100%** | **$0.046 total** |

**+35.6 points at $0.0006 per document.** JSON mode gives schema validity by
construction: 77 of 77, no retries.

One **regression** worth keeping: co-pay fill drops 48% → 22%. The regex reads
any percentage in the co-pay row; the LLM returns null unless a co-pay is
actually stated. Some of that 48% was the baseline catching percentages that
were not co-pays — the same failure that once parsed a "125% of sum insured"
restoration clause as a 125% co-pay. **A lower fill rate here is probably a
better extraction**, which is precisely why fill rate cannot be the final
metric and gold PolicySpecs are needed.

**The cheapest model on the price list was unusable.**
`qwen/qwen3.7-flash` ($0.03/$0.13 per M tokens) is a *reasoning* model: it
spent its entire output budget on hidden reasoning and returned **empty
content** with `finish_reason: length`, while billing for the tokens.

```
qwen3.7-flash            3,000 out tokens, EMPTY content    $0.00042
gpt-5-nano               2,713 out tokens, correct JSON     $0.00128
gemini-2.5-flash-lite      186 out tokens, correct JSON     $0.00050
```

Headline per-token price is not cost. Check whether a model reasons before
budgeting from a price list.

### A3 — clause-denial entailment ✅

3,419 examples from 1,022 health awards. 3-way with a NotMentioned class,
split by document, zero train/test overlap. Results in §1.

### B2 — outcome prediction with calibration ✅

| Arm | Accuracy | macro-F1 | ECE | ECE (calibrated) |
|---|---|---|---|---|
| majority | 0.533 ±0.114 | 0.348 | 0.4672 | 0.4672 |
| logreg (metadata) | 0.799 ±0.084 | 0.799 | 0.0348 | 0.0407 |
| lightgbm (metadata) | 0.833 ±0.066 | 0.832 | 0.1008 | 0.0506 |
| **lightgbm (+tfidf)** | **0.852 ±0.076** | **0.852** | 0.1173 | **0.0736** |

**The real finding is calibration, not accuracy.** At stated confidence
**0.855 the model is right 50% of the time**, and 90% of its predictions sit
in the top bin. For a system telling someone whether to appeal a denial, that
gap *is* the result — accuracy alone hides it entirely.

### B1 — precedent retrieval ⚠️

| Arm | nDCG@10 | Recall@50 | MRR@10 |
|---|---|---|---|
| random | 0.2875 | 0.4103 | 0.5784 |
| BM25 | 0.3497 | 0.5150 | 0.6496 |

**Reported with a caveat that limits what it can claim.** 70% of awards plead
exactly one ground, so relevance density stays at 41% however the threshold is
set. The absolute nDCG is not meaningful; **the lift over random (+0.06) is**,
and it is modest. This benchmark needs annotated precedent-relevance
judgements; ground overlap is a stand-in, not a substitute.

### B3 — bill extraction ❌

Blocked on real hospital bills. Synthetic bills exist and exercise the engine
(§5) but **cannot** train or evaluate extraction.

---

## 4. Findings about the data itself

These are contributions in their own right, since the plan's premise is that
no such corpus has been characterised before.

### Most policies don't say what proportionate deduction spares

Of 93 health wordings:

| | Count |
|---|---|
| Impose proportionate deduction | 38 (41%) |
| ...and name which heads it spares | **9 (24% of those)** |

**76% of policies imposing proportionate deduction never state what it
spares.** Not a parsing shortfall — the contractual ambiguity the ombudsman
awards litigate, and why the engine warns rather than silently defaulting.
Where wordings do specify they disagree: ICU in 5, diagnostics in 4,
pharmacy/consumables/implants in 1 each. There is no convention.

### The CIS does not contain the sum insured

Across 77 health CIS the sum-insured row reads "Kindly refer to Your Policy
schedule" or leaves `Rs. ____` blank. **A CIS is a product template, not a
policy document.** PolicySpec therefore needs *two* sources, and the policy
schedule is a third document type the plan never mentions. Only **13%** of
CIS-derived specs are executable.

### NCDRC — the plan's open question 4, answered

**ncdrc.nic.in publishes no judgments at all** — circulars, tenders and
vacancy adverts only; every historical judgment URL 404s.

But the National Commission **is** reachable through e-Jagriti at an
**undocumented commission id, `11000000`**, absent from the published
54-commission list, with every endpoint that would list it returning 500.
Found by probing ids; verified by case numbers (`NC/CC/…`) and document
headers. Its judgments run **24 pages** against a State Commission median of
11 — the richest adjudication source found.

### e-Jagriti's premise partly failed

Harvested expecting modern proportionate-deduction disputes. Measured: **2
cases in 578**. Two causes, both diagnosed — searching by insurer returns
mostly motor claims (7% health), and `orderType=1` returns procedural orders
(median 1,655 chars) not judgments. Switched to `orderType=2` (11.3 pages vs
6.8) and restarted.

Even fixed, the mechanisms this project models are **under-represented in
every public adjudication corpus found so far**, which is itself a finding
about why the problem is unsolved.

### The API schema nobody documented

e-Jagriti's POST schema was recovered from the endpoint's own validator, not a
browser session: send an incomplete body and it names the missing field. Two
field names are the server's misspellings and must not be "corrected":
`serchType` and `serchTypeValue`. Sending the correct spelling returns 400.

---

## 5. What was built

```
src/bima/
  acquisition/   cdx, cio_probe, download, insurer_crawler, browser_crawler,
                 insurer_registry (53 insurers), ejagriti
  parsing/       award_parser, cis_parser, wording_parser
  engine/        claims.py  — the deterministic engine, 24 tests
  models/        train_entailment, outcome_prediction, retrieval
  eval/          entailment, contractnli, metrics
  reference/     exclusions (18), non_payable (145), rate_tables
  synth/         bills.py — synthetic bill generator
  schemas/       policy_spec, bill, claim, award, provenance
```

**Synthetic bills**: 300-bill corpus, 91% partially payable, median payout
70.7% of gross, 150 breach the room cap, 142 trigger proportionate deduction,
273 match real IRDAI non-payable strings. Room billed per *day* because the
engine deducts per day; totals reconcile by construction.

**They cannot train B3.** No scanner noise, no hospital abbreviations, no
misaligned columns. A VLM scored on these would produce a number that says
nothing about real bills.

---

## 6. What did not work

| Attempt | Outcome |
|---|---|
| Live crawl of cioins.co.in awards | Archive mostly gone; only 4 of 410 files still live |
| `pmjay.gov.in`, `cghs.gov.in` direct | Connection reset; `nha.gov.in` serves a 3.8 KB JS shell |
| **Playwright on Star Health / Care** | **403 "Access Denied" even headless Chromium — enterprise WAF detects automation** |
| Wayback for those same insurers | CDX returned HTTPError — rate-limited after heavy use; needs retry with backoff |
| `pdfplumber` table detection on rate PDFs | Found nothing; neither document draws cell borders |
| Row-major parser on PMJAY | Correctly returned zero — the document is column-major |
| e-Jagriti `orderType=1` | Wrong document type; procedural orders, not judgments |
| HF Hub for ContractNLI | Only LegalBench's 8-train probe slice; real set came from Stanford |

---

## 7. Every result that was wrong the first time

The most useful section. **Four experiments, four plausible-looking first
results, all wrong.** None threw an error.

| Experiment | First result | What it actually was |
|---|---|---|
| B2 accuracy | 0.917 | A 4-document test split that was 81% one class — **plus a majority baseline I had written inverted** |
| B2 calibration | ECE 0.0000 | Isotonic fitted on the predictions it was scored against |
| B1 retrieval | nDCG 0.72 | Relevance proxy marking 52.7% of the corpus relevant |
| A3 ladder | InLegalBERT > bert-base | Seed variance ±0.022 vs a between-model gap of 0.021 |

The calibration bug gave itself away because the **majority baseline** also
reached ECE 0.0000 — a constant predictor cannot be recalibrated, so the
number was impossible.

### Bugs that failed silently

1. **Catastrophic regex backtracking.** The trailing-noise stripper was one
   alternation under a `+` whose branches overlapped on whitespace. On real
   input it did not fail, it *hung*. Now has a timing regression test.
2. **Amount roles by rule order, not proximity.** Awards state billed, sum
   insured and awarded amounts within a sentence or two, so a fixed-priority
   scan labelled everything "billed". Fixing it doubled A1-usable awards
   from 79 to 167.
3. **`\b` defeated by percent-encoding.** `%20UIIHLIP23214V012223` — the `0`
   of `%20` is a word character, so the UIN pattern matched nothing across
   3,497 documents. 2 UINs → 65.
4. **`\b` defeated by underscores.** `\bcis\b` never matched
   `Arogya-Sanjeevani_CIS.pdf`. CIS haul 97 → 269, wordings 228 → 419.
5. **Filename classification is systematically biased — found three times.**
   (a) Content classification showed the filename heuristic missed **53% of
   health CIS**, and not randomly: public insurers name products by acronym
   (`ASP-N`, `NMPP`, `UHIP`), so the entire National Insurance health
   catalogue was invisible. United India went from 1 health CIS to 22.
   (b) Of 402 files *named* "policy wording", only 23% were health policies.
   (c) Life insurers say "policy **document**", not "policy wording" — so a
   health-tuned pattern found **1 wording in 3,873** archived SBI Life PDFs.
   Adding the life vocabulary found **88**.

Bugs 3 and 4 are the same mistake twice, which is why both now have
regression tests: **`\b` is the wrong tool whenever the neighbouring
character might be `_` or a digit**, and filenames and URLs are full of both.

6. **A 190-character filename aborted a 2,528-file download at file 2,387.**
   Flattening a deep CDN path exceeded the Windows 260-char limit; `fetch_one`
   caught only `httpx.HTTPError`, so an `OSError` escaped the worker thread
   and killed everything still queued. Names are now hash-truncated and
   filesystem errors cost one file, not the run.

7. **Scanner-probe URLs silently corrupted a 44,162-row manifest to 28,308.**
   Wayback had archived a penetration test of kotaklife.com — XSS payloads,
   Java deserialization strings, SQL injection — all indexed as URLs ending
   `.pdf`. Their embedded quotes broke CSV round-tripping on the next read.
   271 such rows are now filtered, and a round-trip check verifies the
   manifest survives being written and read back.

8. **A checkpoint that rewrote the whole manifest would have erased two
   hours of work.** Running `--line general` would have wiped the 44,162 life
   rows. Caught before the first checkpoint fired; the merge is now extracted
   and has 7 tests, including that a fully throttled run must be a no-op
   rather than a truncation.

### A methodological trap, seen in both directions

| Comparison | Single-seed McNemar | Across 3 seeds |
|---|---|---|
| InLegalBERT vs bert-base | **significant**, p = 0.0062 | +0.020, ~1.5 sd — weak |
| ModernBERT vs InLegalBERT | **not** significant, p = 1.0000 | +0.045, ~4 sd — clear |

Both computed correctly. McNemar asks whether two *specific trained models*
differ; it says nothing about whether retraining reproduces the gap. On one
seed it over-claimed, on another it under-claimed. Report significance
**alongside** variance, never instead of it.

---

## 8. Corrections to the plan

| Claim | Correction |
|---|---|
| Archive latest = March 2022 | Runs to **April 2023** |
| Monthly bundles give health ground truth | **~99% life**; one health PDF in 273 |
| CIS supplies sum insured and deductibles | It supplies **neither**; both are on the policy schedule |
| NCDRC judgments unverified | Site has **none**; reachable via e-Jagriti id `11000000` |
| e-Jagriti POST schema needs DevTools | Recovered from the endpoint's own validator |
| Excl01–Excl30 | **Excl01–Excl18** (already noted in the plan; confirmed) |

---

## 9. What is still blocked

**Not keys — data.**

1. **Hospital bills.** Zero real ones. Nothing substitutes; synthetic cannot
   validate extraction.
2. **Policy schedules.** Per-customer documents insurers do not publish.
   Without them no PolicySpec is executable.
3. **Star Health, Care Health, ICICI Lombard.** WAF blocks httpx *and*
   headless Chromium. Options in §10.
5. **LIC.** India largest insurer, and the one life insurer still missing.
   Wayback throttles every attempt; correctly recorded as throttled rather
   than empty. Needs a retry once the archive quiets down.
4. **`ANTHROPIC_API_KEY`** (or the OpenRouter key, now configured) for A1's
   six LLM arms, the A2 ladder above its 18% baseline, and B4.

---

## 10. Scraping: the access position, settled

Playwright headless is refused by the WAF. Before escalating, two questions
were worth answering properly — what the sites actually permit, and whether
the regulator is a way round.

### IRDAI is off the table, on policy not technical grounds

The plan proposed `old.irdai.gov.in` as the authoritative UIN registry. Two
findings:

- `old.irdai.gov.in` and `policyholder.gov.in` do not resolve at all from
  here (ConnectError).
- `irdai.gov.in` is reachable, and its **robots.txt is a blanket
  `User-Agent: * / Disallow: /`**.

That is an explicit instruction not to crawl, so IRDAI will not be harvested —
including indirectly. This closes the option the previous report called "the
best remaining"; the reason is worth recording so nobody re-opens it.

### The insurers, by contrast, permit this

Checking robots.txt across all 53 registered insurers
(`scripts/check_robots.py`):

| Position | Domains |
|---|---|
| allow_all | 14 |
| partial (specific paths disallowed) | 38 |
| **disallow_all** | **0** |
| unreachable | 1 |

**52 of 53 are harvestable.** Star Health and Care Health — the two that
return 403 to everything — disallow only campaign and proposal paths, not
their document areas. So their 403 is an aggressive WAF, not a stated policy
against automated access, and the Wayback archive is a legitimate route to
documents those sites themselves permit.

### Current approach

1. **Wayback CDX, patiently.** The earlier "nothing archived" result for four
   insurers was impatience, not absence: four tries at six-second intervals
   against an archive that answers 429/503 under load. Backoff now runs to
   ~10 minutes per domain, treats 429/503 as "slow down" rather than "no
   data", and checkpoints after every insurer.
2. Playwright headed with a persistent profile, if Wayback leaves gaps.
3. `playwright-stealth` after that.
4. Manual download for a handful of flagship products if only a few gold
   PolicySpecs are needed.
