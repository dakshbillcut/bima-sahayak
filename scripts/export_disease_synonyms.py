"""Publish the disease-synonym table as data.

    python scripts/export_disease_synonyms.py

Writes ``data/reference/disease_synonyms_table.json`` from
``bima.engine.disease_synonyms.table_data()``. Checkers that must stay
independent of the engine's code (the A4 reference calculator in
``scripts/eval_a4_claims.py``) read the rule's specification from this file,
as they read a policy wording, and do their own matching.
``tests/test_disease_synonyms.py`` fails if the file and the module differ.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.engine.disease_synonyms import table_data  # noqa: E402

OUT = ROOT / "data" / "reference" / "disease_synonyms_table.json"


def main() -> None:
    OUT.write_text(json.dumps(table_data(), indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
