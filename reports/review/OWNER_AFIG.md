# AFIG: report figures from the result files (owner, 28 Nov 2026, s. 4)

`scripts/make_report_figures.py` draws all twelve figures on report pages 7 to 23 and writes PNG (300 dpi) and
PDF to `docs/paper/end_sem/figures/`, with a generated `README.md` there giving, for each figure, the source file,
the JSON key path, the key set and the paper edits it implements. No API call, $0. Greyscale, DejaVu Serif,
Indian digit grouping (2,61,000) and "Rs" throughout. Two runs produce identical PNG and PDF bytes.

Key set: `--keys v1|v2_wait|v3`, default `v3`. No v3 result file exists yet (AV3 is producing them), so the
committed figures were drawn with the printed note "key set v3 requested ... Every keyed figure is drawn with
v2_wait instead". Once AV3 merges, the lead re-runs `python scripts/make_report_figures.py`. The script takes
the first `results/b3*v3*.json` that holds `grid.<v3>` (schema of `results/b3_review_grid.json`) and
`headline.<v3>.m3` (schema of `results/b3_rescore_medical.json`), or the reading `v3` added to those two files.
Accepted reading names: `v3`, `keys_v3`, `v3_wording`, `v3_wait`, `wording`. `--grid-file`, `--effort-file`
and `--gate-file` point it at other names. If either piece is missing, every keyed figure falls back together, so one
figure set never mixes key sets.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| Owner s. 4 Figures | CHANGE | Script, 24 figure files, README; tests | `scripts/make_report_figures.py`; `docs/paper/end_sem/figures/`; `tests/test_make_report_figures.py` (6 pass) | Done; re-run after AV3 |
| X1 (Fig 7.5) | CHANGE | Eight bars, y-axis capped at 100%: −100% to −1% 176/176; +1% 105/176; +10% 109/176; +50% 161/176; +100% 171/176 (HEADLINE G2) | `results/gate_interval_position_v1icu.json` → `summary.caught.<pct>.all` (fixed v1 gate, P2 and P2b fixes) | Done |
| H8 (Fig 7.3) | CHANGE | Bars name Haiku 4.5 and Gemini 2.5 Flash-Lite; engine bar "(defines the reference)"; axis "Agreement within Rs 1" | `results/paper_tables.json` → `A1_scaled.arms` | Done |
| G2 / O1a (Fig 7.4) | CHANGE | Full grid: 6 models × 4 methods with Wilson 95% intervals (23 run, Fable 5.2 structured JSON "not run"), plus panel (b) direct answers by effort (Opus 5.5, Sonnet 5.5, Haiku 5.5) | `results/b3_review_grid.json` → `grid.v2_wait`; `results/b3_rescore_medical.json` → `headline.v2_wait.m3` | Done (v2_wait until v3 lands) |
| P03 to P74 label edits | CHANGE | Every figure-label edit applied; see table below | README | Done |

## Figures

| Fig | File stem | Source (file → keys) | Key set | Paper edits implemented |
|---|---|---|---|---|
| 1.1 | `fig_1_1_health_complaints` | `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json` → `boxes[].value` (transcribed from the CIO Annual Report 2024-25, Statement H2, p. 40, PDF p. 49; sha256 `d88e53db…`) | n/a | P03 superseded by owner s. 4 (one box: 32,655 health complaints received) |
| 4.1 | `fig_4_1_award_corpus` | `results/review_award_lines.json` → `total.health`, `total.life`, `other_total`, `distinct_awards` | n/a | P22 (Other lines 610; grouped axis) |
| 5.1 | `fig_5_1_architecture` | diagram | n/a | terminology row 22 ("Consistency gate (interval check)"); greyscale encoding |
| 5.2 | `fig_5_2_engine_stages` | diagram; stage order follows the key set | v2_wait (cap first); v3 draws 6 Deductible, 7 Co-payment, 8 Sum-insured cap | P31 ("(Annexure I)") |
| 5.3 | `fig_5_3_consistency_gate` | diagram | n/a | P36 ("Policy specification + bill") |
| 6.1 | `fig_6_1_workflow` | diagram | n/a | P44 (all five labels) |
| 7.1 | `fig_7_1_worked_example_deductions` | `results/review_rd.json` → `d2_d3_d4_demo_claim.differential_billing.unknown.{steps,payable}`, `.fig_7_2.variants.above_cap_as_billed.billed` | n/a | P50 ("Amount (Rs)") |
| 7.2 | `fig_7_2_room_choice` | `results/review_rd.json` → `d2_d3_d4_demo_claim.fig_7_2.variants.{eligible_room_same_associated_charges,above_cap_as_billed}`; room rates from `prototype/scenarios.json` → `room_upgrade` | n/a | P51 ("Rs" in axis and labels) |
| 7.3 | `fig_7_3_prompting_methods_150` | `results/paper_tables.json` → `A1_scaled.arms.<method@provider>.exact`; provider → model from `docs/PAPER_FACTS.md` §7 and `reports/review/model_ids_table.md` | n/a | P55 (all eight labels, engine label, axis), H8 |
| 7.4 | `fig_7_4_test_set_grid` | `results/b3_review_grid.json` → `grid.<keys>.<model|method>.{rate,ci,n}`; `results/b3_rescore_medical.json` → `headline.<keys>.m3.<model>.<effort>` | v2_wait now; v3 default | P60 (axis, Wilson intervals, post hoc and pass^3 bars dropped); owner s. 4 full grid |
| 7.5 | `fig_7_5_gate_perturbations` | `results/gate_interval_position_v1icu.json` → `summary.caught.<pct>.all.{caught,n}`, `summary.payable_gt_0` | n/a (gate study, October generator) | P68, X1 |
| 7.6 | `fig_7_6_checkers` | `results/paper_tables.json` → `B4_scaled.summaries[arm]` (committed copy of the gitignored `runs/b4_scaled/results.json` → `summaries`) | n/a | P74 (model names, added Gemini-judge-on-Gemini bar, panel b axis, both axes to 100%), P73 row |

## What could not be drawn from result files, and why

1. **Figure 1.1** has no result file. Its one number comes from a scanned report with no text layer. I read
   it from the page image of PDF p. 49 (Statement H2, row Total: received 32,655) and stored it with page and
   SHA-256 in `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json`. It is the same value as RF (I4)
   and HEADLINE R-I4. Dropped, following owner s. 4: 3.26 crore and 8% (the IRDAI Annual Report is not on disk)
   and 53,184 (not in the CIO report). 71% was not found in Statement H2. From that table's totals,
   (recommendations 9,418 + awards for the complainant 6,129) / (those + awards for the insurer 4,898) is
   76.0%, so 71% is not that ratio. With one box left, the owner may prefer a sentence in Section 1 to a figure.
2. **Figures 5.1, 5.2, 5.3 and 6.1** are diagrams with no data. Their labels are typed in the script, from
   P31, P36, P44 and terminology row 22.
3. **The provider-to-model mapping** in Figures 7.3 and 7.6 (anthropic → Haiku 4.5, google → Gemini 2.5
   Flash-Lite) is a constant in the script. The result files name only the provider; the mapping is recorded in
   `docs/PAPER_FACTS.md` §7 and `reports/review/model_ids_table.md`.
4. **Figures 7.3 and 7.6 cannot follow the key set.** The A1 run's per-claim rows were lost (bug 15), and B4
   has its own September reference answers. Figure 7.5 uses the fixed v1 gate on the cap-first engine. If AV3
   re-runs the gate study under the wording order and writes `results/gate_interval_position*v3*.json`, a v3
   run picks it up; until then the script prints a note and uses `_v1icu`. Figures 7.1 and 7.2 are unchanged
   by the wording order, because the sum-insured cap does not bind on that claim (payable 1,48,275 against a
   sum insured of 5,00,000).

## Changes the owner or lead must make in the text to match the figures

- **Number format conflict.** Owner s. 4 asks for Indian grouping "matching the text". The assembled paper
  edits use international grouping (P46 "Rs 261,000", P47 "Rs 148,275", P49 "Rs 212,850", P51 "Rs 169,250",
  the REVIEW_BRIEF house style). The figures use Indian grouping, as the owner asked, so the text must switch
  to Indian. Numbers under 1,00,000 are written the same either way.
- **Figure 1.1 caption:** "Health-insurance complaints received by the Insurance Ombudsmen in 2024-25
  (Council for Insurance Ombudsmen, Annual Report 2024-25, Statement H2, p. 40)." The introduction sentence
  that cites [1, 2] for the figure should cite only the CIO report.
- **Figure 5.1 caption** (greyscale): OLD "Dark: deterministic code; orange: language-model steps; green:
  verification." NEW "Dark: deterministic code; dashed outline: language-model steps; grey with a heavy
  outline: verification." (The figure has its own legend as well.)
- **Figure 5.2 and Table 5.2 under v3.** With v3 the figure shows 6 Deductible, 7 Co-payment, 8 Sum-insured
  cap (+ bonus), which is AV3's engine docstring order. Table 5.2 rows 6 to 8 and P30, P33 and P34 ("For other
  policies it keeps the order above") then need AV3's wording. The lead should check this before the v3 re-run.
- **Figure 7.4 caption** (full grid replaces P60's eight bars). NEW: "Figure 7.4: Agreement within Rs 1 with
  the reference answers on the 300-claim test set, with Wilson 95% intervals. (a) Every model and prompting
  method at default effort; Fable 5.2 was not run with structured JSON. (b) Direct answers at each reasoning
  effort. Reference answers: [medical match / wording order]; Table 7.1 gives the other key sets."
- **Figure 7.6 labels.** P74 leaves "Self-consistency" and "Chain-of-verification" without a draft source,
  while P73's table names them (Gemini 2.5 Flash-Lite drafts and Haiku 4.5 drafts). The figure follows P74
  exactly. Adding the draft source is a one-line change in `B4_ROWS`.

## New evidence

| Path | Provenance | Cost |
|---|---|---|
| `docs/paper/end_sem/figures/*.png`, `*.pdf`, `README.md` | `scripts/make_report_figures.py` (default `--keys v3`, fell back to v2_wait); input SHA-256 values are listed in the README | $0 |
| `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json` | read from the page image, PDF p. 49 of `data/raw/cio_awards/annualreports__AnnualReport2024-2025.pdf` (sha256 `d88e53dbca0e2a3d…`) | $0 |

Environment: matplotlib was not installed in the `bima` env. I installed `matplotlib==3.11.2` from PyPI
(new packages only: contourpy, cycler, fonttools, kiwisolver, pyparsing; nothing upgraded) and added
`matplotlib>=3.9` to `requirements.txt`. `.gitignore` now excepts `docs/paper/end_sem/figures/*.pdf`
from `*.pdf`.

## Records

- PROGRESS: "28 Nov, AFIG: `scripts/make_report_figures.py` draws all 12 report figures (pages 7 to 23) from the
  result files into `docs/paper/end_sem/figures/` (PNG 300 dpi + PDF, greyscale, Indian grouping, Rs); key set
  `--keys`, default v3 with a v2_wait fallback; committed set drawn on v2_wait pending AV3. Figure 7.5 eight bars
  (161/176, 171/176); 7.3 and 7.4 name every model; 7.4 is the full grid."
- TASKS: Done row: "Report figures script (owner s. 4)". Open row: "Re-run `python scripts/make_report_figures.py`
  after AV3 merges the v3 result files; check Fig 5.2 / Table 5.2 stage order and the 7.4 caption key-set wording."
- REPORT_REVIEW_RESPONSE §6 Blocked item 5 (figure sources): resolved by this script. Blocked item 6
  (Figure 1.1 sources): 32,655 drawn with its page; 71% not found in Statement H2; the other three dropped.
- PAPER_FACTS §19 (house style): add "Figures: Indian digit grouping and 'Rs' (owner, 28 Nov s. 4); text to match."
- HEADLINE: none (no new number).

## Blocked

1. The v3 result files from AV3. After they merge, the lead runs the script once and commits the regenerated
   figures and README.
2. Owner: whether Figure 1.1 stays as one box or becomes a sentence, and the page for 71% if it should be kept.
