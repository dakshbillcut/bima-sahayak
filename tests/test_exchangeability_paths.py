"""Each exchangeability model writes its own results file (bugs 15/16 pattern)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "run_exchangeability", ROOT / "scripts" / "run_exchangeability.py")
rx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rx)


def test_the_original_model_keeps_its_published_path():
    assert rx.out_path("Qwen/Qwen2.5-0.5B").name == "exchangeability.json"


def test_another_model_cannot_replace_the_published_result():
    a, b = rx.out_path("Qwen/Qwen2.5-3B"), rx.out_path("Qwen/Qwen2.5-7B")
    assert a.name != "exchangeability.json" and a != b
