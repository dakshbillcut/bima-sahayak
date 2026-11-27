"""B6 / C4: every human-label number again, with one command (no GPU, no API).

    python scripts/run_b6_human_eval.py

Use it after Daksh and Amey settle their disagreements: fill the blank label cells of
``tools/term_review/adjudication_queue.csv`` and save it as ``tools/term_review/adjudicated.csv``
(reports/B6_dicey_terms.md §1.1); the adjudicated labels then replace the interim gold. Steps:

1. ``import_term_review.py`` (kappa, gold, adjudication queue);
2. ``run_b6_rule_baselines.py`` (the four rule detectors per clause);
3. ``score_b6_on_gold.py`` (items 1, 2 and 4; the zero-shot rows are reused, never re-bought);
4. ``b6_thresholds_to_config.py`` (item 5: ``configs/term_flags.json``);
5. ``build_term_flags.py`` (the A3 library), then the A3 fixture (``web/fixtures/terms.json``
   only, as ``scripts/make_fixtures.py`` writes it; the other fixtures depend on what models a
   machine has, so they are left alone) and the API contract.

Then update the numbers in reports/B6_dicey_terms.md, reports/HEADLINE_NUMBERS.md and
docs/PAPER_FACTS.md §22 by hand, keeping the interim rows as superseded.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = [ROOT / "tools" / "term_review" / f"term_labels_{n}.csv" for n in ("Daksh", "Amey")]
STEPS = [
    ["import_term_review.py", *map(str, LABELS)],
    ["run_b6_rule_baselines.py"],
    ["score_b6_on_gold.py"],
    ["b6_thresholds_to_config.py"],
    ["build_term_flags.py"],
    ["make_api_contract.py"],
]


def terms_fixture() -> None:
    """The A3 fixture, exactly as scripts/make_fixtures.py writes it."""
    import json
    sys.path.insert(0, str(ROOT / "src"))
    from bima.api.router import dispatch
    status, body = dispatch("POST", "/api/terms", {"policy": {"doc_id": "a8c45d23cf55f1c0"}})
    if status != 200:
        raise SystemExit(f"/api/terms {status}: {body}")
    path = ROOT / "web" / "fixtures" / "terms.json"
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"  {path.relative_to(ROOT)}")


def main() -> None:
    for step in STEPS:
        print(f"== {' '.join(step)}", flush=True)
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / step[0]), *step[1:]], cwd=ROOT)
        if r.returncode:
            raise SystemExit(f"{step[0]} failed ({r.returncode})")
    terms_fixture()


if __name__ == "__main__":
    main()
