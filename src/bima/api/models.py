"""Lazy access to the trained models, behind one interface.

`ModelProvider` is what the API depends on. Two implementations:

- `LocalProvider` loads the artefacts in `models/`, hash-checked against
  `models/MANIFEST.json`, lazily and once each. Lazy matters on an 8 GB laptop:
  the claim screen never touches a model, and should not pay 418 MB of RAM for
  one it does not open.
- `StubProvider` is used when there is no manifest, and is **honest about being
  a stub**: `available=False` with a reason, never an invented prediction. A
  demo that silently shows a made-up probability is worse than one that says
  the model is not loaded.

Artefacts are built by `scripts/build_demo_models.py` (Track B) and are not in
git; `models/MANIFEST.json` carries path, sha256, base model and training data
for each.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .settings import SETTINGS

#: The order the classifier was trained with, taken from
#: `bima.models.train_entailment.LABELS`. **Not** from the saved config, whose
#: id2label is the generic LABEL_0/1/2 that transformers writes when a model is
#: built with `num_labels=3` and no explicit mapping. Reading the order off
#: that config would silently invert ENTAILED and CONTRADICTED.
ENTAILMENT_LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]

MAX_PREMISE_TOKENS = 512


@dataclass(frozen=True)
class Prediction:
    """A model's answer, or an explicit refusal to give one."""

    available: bool
    value: object = None
    confidence: float | None = None
    reason: str = ""
    model_id: str = ""
    extra: dict | None = None

    def as_dict(self) -> dict:
        return {"available": self.available, "value": self.value,
                "confidence": self.confidence, "reason": self.reason,
                "model_id": self.model_id, **(self.extra or {})}


class ModelProvider(Protocol):
    def entailment(self, premise: str, hypothesis: str) -> Prediction: ...
    def outcome(self, features: dict) -> Prediction: ...
    def precedents(self, query: str, k: int = 5) -> Prediction: ...
    def status(self) -> dict: ...


class StubProvider:
    """No weights on disk. Says so, and refuses to guess."""

    def __init__(self, detail: str) -> None:
        self._detail = detail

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
    """Loads from `models/`, verified against `MANIFEST.json`."""

    def __init__(self, models_dir: Path) -> None:
        self.dir = models_dir
        self._manifest: dict[str, list[dict]] | None = None
        self._cache: dict[str, object] = {}
        self._failed: dict[str, str] = {}

    # ---- manifest -------------------------------------------------------

    @property
    def manifest(self) -> dict[str, list[dict]]:
        """{artefact name: [file entries]}.

        The manifest lists one entry per *file*; several share a name, because
        a transformers directory is four files that are useless apart.
        """
        if self._manifest is None:
            path = self.dir / "MANIFEST.json"
            grouped: dict[str, list[dict]] = defaultdict(list)
            if path.exists():
                body = json.loads(path.read_text(encoding="utf-8"))
                for entry in body.get("artefacts", []):
                    grouped[entry["name"]].append(entry)
            self._manifest = dict(grouped)
        return self._manifest

    def verify(self, name: str) -> tuple[bool, str]:
        """Hash-check every file of one artefact.

        A truncated download must not look like a model that merely disagrees
        with the paper, so this is a real hash check and not an existence test.
        """
        entries = self.manifest.get(name)
        if not entries:
            return False, f"{name} is not listed in models/MANIFEST.json"
        for entry in entries:
            target = self.dir / entry["path"]
            if not target.exists():
                return False, f"{entry['path']} is missing"
            if target.stat().st_size != entry.get("bytes", -1):
                return False, (f"{entry['path']} is {target.stat().st_size:,} "
                               f"bytes, expected {entry['bytes']:,}")
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if digest != entry.get("sha256"):
                return False, (f"{entry['path']} failed its hash check "
                               f"(expected {entry['sha256'][:12]}…, "
                               f"got {digest[:12]}…)")
        return True, ""

    def describe(self, name: str) -> dict:
        entries = self.manifest.get(name) or [{}]
        first = entries[0]
        return {"base_model": first.get("base_model"),
                "trained_on": first.get("trained_on"),
                "created": first.get("created"),
                "git_commit": first.get("git_commit")}

    def status(self) -> dict:
        loaded, missing, problems = [], [], []
        for name in ("entailment", "outcome", "bm25"):
            ok, why = self.verify(name)
            (loaded if ok else missing).append(name)
            if why:
                problems.append(why)
        return {"loaded": loaded, "missing": missing,
                "reason": "; ".join(problems)}

    # ---- loading ---------------------------------------------------------

    def _load(self, name: str, loader) -> tuple[object | None, str]:
        """Verify, load once, cache. A failure is remembered, not retried on
        every request: a demo must not stall for 400 MB of hashing per click."""
        if name in self._cache:
            return self._cache[name], ""
        if name in self._failed:
            return None, self._failed[name]
        ok, why = self.verify(name)
        if not ok:
            self._failed[name] = why
            return None, why
        try:
            obj = loader()
        except Exception as exc:                                 # noqa: BLE001
            why = (f"{name} is on disk and intact but would not load: "
                   f"{type(exc).__name__}: {exc}")
            self._failed[name] = why
            return None, why
        self._cache[name] = obj
        return obj, ""

    # ---- the three models ------------------------------------------------

    def entailment(self, premise: str, hypothesis: str) -> Prediction:
        def load():
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            path = str(self.dir / "entailment")
            tok = AutoTokenizer.from_pretrained(path)
            model = AutoModelForSequenceClassification.from_pretrained(path)
            model.eval()
            return tok, model, torch

        loaded, why = self._load("entailment", load)
        if loaded is None:
            return Prediction(False, reason=why)
        tok, model, torch = loaded

        with torch.no_grad():
            enc = tok(premise, hypothesis, truncation=True,
                      max_length=MAX_PREMISE_TOKENS, return_tensors="pt")
            probs = torch.softmax(model(**enc).logits[0], dim=-1).tolist()
        best = max(range(len(probs)), key=lambda i: probs[i])
        return Prediction(
            True, value=ENTAILMENT_LABELS[best], confidence=probs[best],
            model_id=self.describe("entailment").get("base_model", "entailment"),
            extra={"probabilities": dict(zip(ENTAILMENT_LABELS, probs,
                                             strict=True)),
                   "truncated_at_tokens": MAX_PREMISE_TOKENS})

    def outcome(self, features: dict) -> Prediction:
        loaded, why = self._load("outcome", self._outcome_loader)
        if loaded is None:
            return Prediction(False, reason=why)
        if not hasattr(loaded, "predict_facts"):
            return Prediction(
                False,
                reason=(f"the outcome artefact is a {type(loaded).__name__} "
                        f"with no predict_facts; the API does not know how to "
                        f"call it"))

        facts = str(features.get("facts") or "").strip()
        if not facts:
            return Prediction(
                False, reason="no facts given to predict an outcome from")

        out = loaded.predict_facts(
            facts,
            insurer=features.get("insurer"), centre=features.get("centre"),
            year=features.get("year"), sum_insured=features.get("sum_insured"))
        p = float(out["p_allowed"])
        return Prediction(
            True, value=("allowed" if p >= 0.5 else "dismissed"),
            confidence=p, model_id="lightgbm+isotonic",
            extra={
                "p_allowed": p,
                "p_allowed_uncalibrated": out.get("p_allowed_uncalibrated"),
                "grounds": out.get("grounds", []),
                "calibrated": True,
                # Said plainly because a probability on screen invites more
                # trust than this one has earned: the clustered interval on the
                # arm's accuracy is [0.739, 0.899] with an effective n of about
                # 111 documents, not 2,308 awards.
                "note": ("probability that the ombudsman allows the complaint, "
                         "from award metadata and the grounds found in the "
                         "text. Calibrated on held-out documents. It is not a "
                         "prediction about this policy's wording."),
            })

    def outcome_insurers(self) -> list[str]:
        """The insurers the outcome model has a feature for (its vocabulary),
        so a caller can pass an insurer only in the model's own spelling."""
        loaded, _ = self._load("outcome", self._outcome_loader)
        return list(getattr(loaded, "insurers", []) or [])

    def _outcome_loader(self):
        import joblib
        return joblib.load(self.dir / "outcome" / "model.joblib")

    def precedents(self, query: str, k: int = 5) -> Prediction:
        def load():
            import pickle
            with open(self.dir / "bm25" / "index.pkl", "rb") as fh:
                return pickle.load(fh)                           # noqa: S301

        loaded, why = self._load("bm25", load)
        if loaded is None:
            return Prediction(False, reason=why)
        index, awards = loaded["bm25"], loaded["awards"]
        chars = loaded.get("query_chars") or 2000
        scores = index.get_scores(query[:chars].lower().split())
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        hits = [{**awards[i], "score": float(scores[i])} for i in order
                if scores[i] > 0]
        return Prediction(
            True, value=hits, model_id="bm25-okapi",
            extra={"indexed_awards": len(awards),
                   "note": ("every hit is a real award id from the corpus; "
                            "nothing is generated")})


def get_provider() -> ModelProvider:
    manifest = SETTINGS.models_dir / "MANIFEST.json"
    if manifest.exists():
        return LocalProvider(SETTINGS.models_dir)
    return StubProvider(
        "no models/MANIFEST.json on this machine, so the trained models are "
        "not loaded. The engine, the gate and every rupee figure are "
        "unaffected: they are deterministic code, not models. "
        "Run scripts/fetch_models.py, or see docs/LAPTOP_SETUP.md.")


PROVIDER: ModelProvider = get_provider()
