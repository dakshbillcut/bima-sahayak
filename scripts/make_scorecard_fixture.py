"""Regenerate ``web/fixtures/scorecard.json`` from the real W1 endpoint.

    python scripts/build_scorecard.py && python scripts/make_scorecard_fixture.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.scorecard import scorecard  # noqa: E402


def main() -> None:
    status, body = scorecard({})
    assert status == 200, body
    out = ROOT / "web" / "fixtures" / "scorecard.json"
    out.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"wrote {out.relative_to(ROOT)} ({len(body['insurers'])} insurers)")


if __name__ == "__main__":
    main()
