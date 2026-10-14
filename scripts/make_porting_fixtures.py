"""Regenerate the W4 web fixtures from the real endpoint.

``porting_policies.json`` is ``/api/porting/policies``; ``porting_example.json``
is ``/api/porting`` for the screen's default request (the first two policies
whose portability clause was found and that have a V1 coverage score, 30
months, ₹5L kept, renewal 31 Dec 2026),
with ``today`` fixed so the fixture does not change by the day.

    python scripts/make_porting_fixtures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.porting import policies, porting  # noqa: E402

FIXTURES = ROOT / "web" / "fixtures"
TODAY = "2026-11-15"


def main() -> None:
    _, listing = policies({})
    # The screen's default pair: clause found and a coverage score, if two exist.
    full = [p["spec"] for p in listing["policies"]
            if p["portability_clause_found"] and (p["scores"] or {}).get("coverage") is not None]
    with_clause = full if len(full) >= 2 else [
        p["spec"] for p in listing["policies"] if p["portability_clause_found"]]
    status, example = porting({"current_spec": with_clause[0], "target_spec": with_clause[1],
                               "continuous_months": 30, "old_sum_insured": 500000,
                               "new_sum_insured": 500000, "renewal_date": "2026-12-31",
                               "today": TODAY})
    assert status == 200, example
    for name, body in (("porting_policies", listing), ("porting_example", example)):
        (FIXTURES / f"{name}.json").write_text(
            json.dumps(body, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8", newline="\n")
        print(f"wrote web/fixtures/{name}.json")


if __name__ == "__main__":
    main()
