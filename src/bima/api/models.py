"""Lazy access to the trained models, behind one interface.

The models themselves do not exist yet: `train_entailment.py` saves only the
ContractNLI-stage checkpoint, so the final ombudsman-stage encoder was
evaluated and discarded, and there is no fitted B2 estimator or BM25 index on
disk. Track B is producing them (see the artefact contract in `TASKS.md`).

So everything here is written against `ModelProvider`, and the shipped
implementation is `StubProvider`, which is **honest about being a stub**: it
returns `available=False` and a reason, and never invents a prediction. A demo
that silently shows a made-up probability is worse than one that says the model
is not loaded.

When the real artefacts land, `LocalProvider` reads `models/MANIFEST.json`,
verifies hashes and loads them. Nothing above this module changes.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .settings import SETTINGS


@dataclass(frozen=True)
class Prediction:
    """A model's answer, or an explicit refusal to give one."""

    available: bool
    value: object = None
    confidence: float | None = None
    reason: str = ""
    model_id: str = ""

    def as_dict(self) -> dict:
        return {"available": self.available, "value": self.value,
                "confidence": self.confidence, "reason": self.reason,
                "model_id": self.model_id}


class ModelProvider(Protocol):
    """What the API needs from the trained models."""

    def entailment(self, premise: str, hypothesis: str) -> Prediction: ...
    def outcome(self, features: dict) -> Prediction: ...
    def precedents(self, query: str, k: int = 5) -> Prediction: ...
    def status(self) -> dict: ...


class StubProvider:
    """No weights on disk. Says so, and refuses to guess."""

    REASON = ("the trained models are not on this machine. "
              "Run scripts/fetch_models.py, or see docs/LAPTOP_SETUP.md.")

    def __init__(self, detail: str = "") -> None:
        self._detail = detail or self.REASON

    def entailment(self, premise: str, hypothesis: str) -> Prediction:
        return Prediction(False, reason=self._detail)

    def outcome(self, features: dict) -> Prediction:
        return Prediction(False, reason=self._detail)

    def precedents(self, query: str, k: int = 5) -> Prediction:
        return Prediction(False, reason=self._detail)

    def status(self) -> dict:
        return {"loaded": [], "missing": ["entailment", "outcome", "bm25"],
                "reason": self._detail}


class LocalProvider:
    """Loads from `models/` against `MANIFEST.json`, lazily and once each.

    Lazy matters for the laptop: start-up must stay fast, and a demo that never
    opens the entailment screen should never pay 420 MB of RAM for it.
    """

    def __init__(self, models_dir: Path) -> None:
        self.dir = models_dir
        self._manifest: dict | None = None
        self._cache: dict[str, object] = {}

    # ---- manifest -------------------------------------------------------

    @property
    def manifest(self) -> dict:
        if self._manifest is None:
            path = self.dir / "MANIFEST.json"
            self._manifest = (json.loads(path.read_text(encoding="utf-8"))
                              if path.exists() else {})
        return self._manifest

    def verify(self, name: str) -> tuple[bool, str]:
        """Hash-check one artefact. A corrupted download must not look like a
        model that merely disagrees with the paper."""
        entry = self.manifest.get(name)
        if not entry:
            return False, f"{name} is not in models/MANIFEST.json"
        target = self.dir / entry["path"]
        if not target.exists():
            return False, f"{entry['path']} is missing"
        if target.is_dir():
            return True, ""          # directories are checked file-by-file on load
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != entry.get("sha256"):
            return False, (f"{entry['path']} failed its hash check: expected "
                           f"{entry['sha256'][:12]}, got {digest[:12]}")
        return True, ""

    def status(self) -> dict:
        loaded, missing, problems = [], [], []
        for name in ("entailment", "outcome", "bm25"):
            ok, why = self.verify(name)
            (loaded if ok else missing).append(name)
            if why:
                problems.append(why)
        return {"loaded": loaded, "missing": missing,
                "reason": "; ".join(problems)}

    # ---- the three models ------------------------------------------------
    # Each returns a refusal rather than raising, so one missing artefact
    # degrades one screen instead of taking the demo down.

    def entailment(self, premise: str, hypothesis: str) -> Prediction:
        ok, why = self.verify("entailment")
        if not ok:
            return Prediction(False, reason=why)
        raise NotImplementedError(
            "LocalProvider.entailment: wire up once Track B ships "
            "models/entailment/ (see TASKS.md artefact contract)")

    def outcome(self, features: dict) -> Prediction:
        ok, why = self.verify("outcome")
        if not ok:
            return Prediction(False, reason=why)
        raise NotImplementedError("LocalProvider.outcome: awaiting models/outcome/")

    def precedents(self, query: str, k: int = 5) -> Prediction:
        ok, why = self.verify("bm25")
        if not ok:
            return Prediction(False, reason=why)
        raise NotImplementedError("LocalProvider.precedents: awaiting models/bm25/")


def get_provider() -> ModelProvider:
    """`LocalProvider` when a manifest exists, `StubProvider` otherwise."""
    manifest = SETTINGS.models_dir / "MANIFEST.json"
    if manifest.exists():
        return LocalProvider(SETTINGS.models_dir)
    return StubProvider(
        "no models/MANIFEST.json on this machine, so the trained models are "
        "not loaded. The engine, the gate and every rupee figure are "
        "unaffected: they are deterministic code, not models.")


PROVIDER: ModelProvider = get_provider()
