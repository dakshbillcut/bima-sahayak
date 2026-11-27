"""The "My policy" screen's worked example is the demo's worked example.

`web/src/features/mypolicy/api.ts` carries its own copy of the invented
schedule (the screen's "Load the worked example" button). When the demo's
first inception moved to 15/03/2024 for the Excl02 switch (8453681), the
screen's copy kept 15/03/2025, so the live screen and DEMO_SCRIPT.md gave
different answers. Every line of the demo schedule must be in the screen's.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_screen_schedule_matches_the_demo_schedule():
    demo = json.loads((ROOT / "prototype" / "mypolicy_demo.json").read_text(encoding="utf-8"))
    screen = (ROOT / "web" / "src" / "features" / "mypolicy" / "api.ts").read_text(encoding="utf-8")
    missing = [ln for ln in demo["schedule_text"].replace("\f", "\n").splitlines()
               if ln.strip() and ln not in screen]
    assert not missing, missing


def test_the_claim_screens_icu_example_is_the_demo_icu_example():
    demo = json.loads((ROOT / "prototype" / "claim_demo.json").read_text(encoding="utf-8"))
    icu = demo["icu_example"]
    screen = (ROOT / "web" / "src" / "features" / "claim" / "api.ts").read_text(encoding="utf-8")
    missing = [ln for ln in icu["bill_text"].splitlines() if ln.strip() and ln not in screen]
    assert not missing, missing
    for value in (icu["policy"]["doc_id"], icu["bill"]["admission_date"],
                  icu["bill"]["discharge_date"], icu["bill"]["diagnosis"]):
        assert value in screen, value
