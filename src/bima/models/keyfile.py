"""The OpenRouter key lookup, with no third-party imports.

Kept apart from ``bima.models.llm`` (which imports ``httpx`` at module level)
so that checking whether a key is set works on a laptop with only
``requirements-demo.txt`` installed. A8 part 2 found the doctor crashing there.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load_key() -> str:
    """Read the key from the environment, falling back to .env."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        return key.strip()
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            if name.strip() == "OPENROUTER_API_KEY" and value.strip():
                return value.strip()
    raise RuntimeError("OPENROUTER_API_KEY not set; see docs/API_KEYS.md")
