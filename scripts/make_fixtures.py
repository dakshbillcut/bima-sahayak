"""Record every endpoint's real response into `web/fixtures/`.

Two jobs:

1. **`npm run dev:fixtures`** serves these with no backend, so the owner can
   redesign the UI without Python running.
2. **The contract test** (`tests/test_api_contract.py`) checks that every live
   response still has the shape its fixture has, so a redesign cannot silently
   drift from the API, and an API change cannot silently break the redesign.

Run after any change to a response shape, and commit the result:

    python scripts/make_fixtures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import dispatch  # noqa: E402
from bima.runprov import stamp  # noqa: E402

OUT = ROOT / "web" / "fixtures"
SCENARIOS = json.loads(
    (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))


def write(name: str, body: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"  {path.relative_to(ROOT)}  ({path.stat().st_size:,} bytes)")


def main() -> None:
    print("Recording fixtures from the live router\n")

    status, health = dispatch("GET", "/api/health")
    assert status == 200, health
    # The recorded capabilities are whatever this machine has. The UI must not
    # depend on them being any particular value, so fixture mode always reports
    # offline: that is the mode the demo is rehearsed in, and the harder case
    # for the UI to render.
    health["capabilities"]["mode"] = "offline"
    health["capabilities"]["llm"] = False
    health["capabilities"]["voice"] = False
    health["capabilities"]["explanations"] = "template"
    health["capabilities"]["reason"] = (
        "fixture mode: recorded responses, no backend running.")
    write("health", health)

    status, scen = dispatch("GET", "/api/scenarios")
    assert status == 200, scen
    write("scenarios", scen)

    status, langs = dispatch("GET", "/api/languages")
    assert status == 200, langs
    langs["available"] = False      # fixture mode is always offline
    write("languages", langs)

    for s in SCENARIOS:
        status, body = dispatch(
            "POST", "/api/adjudicate",
            {"policy": s["policy"], "claim": s["claim"]})
        assert status == 200, body
        write(f"adjudicate_{s['id']}", body)

    (OUT / "_PROVENANCE.json").write_text(
        json.dumps({"_provenance": stamp(script=__file__, seed=None,
                                         inputs=[ROOT / "prototype" / "scenarios.json"]),
                    "note": "Regenerate with: python scripts/make_fixtures.py"},
                   indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\n  {len(SCENARIOS) + 2} fixtures + provenance -> web/fixtures/")


if __name__ == "__main__":
    main()
