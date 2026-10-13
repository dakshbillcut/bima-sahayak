"""Runtime settings for the demo backend.

Read once at import from the environment (and `.env` if present). The one rule
that matters here: **a missing key is never an error**. The demo is rehearsed
and smoke-tested in offline mode, and a room with no internet is the expected
case, not the exceptional one.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

#: Every outbound call gets this, so a dead network degrades to a template in
#: ten seconds rather than hanging the demo in front of an audience.
EXTERNAL_TIMEOUT_SECONDS = 10.0


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader. No dependency, no surprises, no export of blanks."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        # Never clobber something already set in the real environment, and
        # never set an empty value: "present but empty" must read as absent.
        if value and key not in os.environ:
            os.environ[key] = value


_load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    """What the backend knows about its own capabilities."""

    mode: str = "offline"
    anthropic_key: str = ""
    gemini_key: str = ""
    sarvam_key: str = ""
    models_dir: Path = field(default_factory=lambda: ROOT / "models")

    # ---- capability questions the API answers to the UI ------------------

    @property
    def online(self) -> bool:
        """True only when explicitly asked for *and* something is configured.

        `BIMA_MODE=online` with no keys is still offline in practice, and
        saying so up front is better than failing on the first call.
        """
        return self.mode == "online" and bool(self.anthropic_key or self.gemini_key)

    @property
    def llm_available(self) -> bool:
        return self.online

    @property
    def voice_available(self) -> bool:
        """Voice needs its own key and the network; it does not ride on the
        LLM keys."""
        return self.mode == "online" and bool(self.sarvam_key)

    def capabilities(self) -> dict:
        """What the UI uses to decide which banners and buttons to show."""
        return {
            "mode": "online" if self.online else "offline",
            "requested_mode": self.mode,
            "llm": self.llm_available,
            "voice": self.voice_available,
            "explanations": "model" if self.llm_available else "template",
            "reason": self._reason(),
        }

    def _reason(self) -> str:
        if self.mode != "online":
            return "BIMA_MODE is offline; every figure still comes from the engine."
        if not (self.anthropic_key or self.gemini_key):
            return "BIMA_MODE=online but no LLM key is set; using templates."
        return ""


def load() -> Settings:
    return Settings(
        mode=(os.environ.get("BIMA_MODE") or "offline").strip().lower(),
        anthropic_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
        gemini_key=(os.environ.get("GEMINI_API_KEY")
                    or os.environ.get("GOOGLE_API_KEY") or "").strip(),
        sarvam_key=os.environ.get("SARVAM_API_KEY", "").strip(),
    )


SETTINGS = load()
