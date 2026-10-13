"""The shipped B2 outcome model: features, estimator and calibrator in one object.

Built by ``scripts/build_demo_models.py outcome`` and saved with joblib to
``models/outcome/model.joblib``. Everything needed to turn an award's facts
into a calibrated probability travels together, so the demo cannot pair the
estimator with a feature vocabulary or a calibrator from a different fit.

The probability shown to a user must be the **calibrated** one. Uncalibrated,
this model family is overconfident in every bin (ECE 0.12; the 0.8-0.9 bin is
50% accurate), which is the B2 finding.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..parsing.award_parser import classify_grounds
from .outcome_prediction import GROUNDS, Example


@dataclass
class OutcomePredictor:
    insurers: list[str]
    centres: list[str]
    model: object                      # fitted lightgbm.LGBMClassifier
    calibrator: object                 # fitted sklearn IsotonicRegression
    feature_names: list[str]
    meta: dict = field(default_factory=dict)

    def features(self, e: Example) -> np.ndarray:
        """The same row ``outcome_prediction.featurise`` builds, frozen vocab."""
        vec = [1.0 if g.value in e.grounds else 0.0 for g in GROUNDS]
        vec += [1.0 if e.insurer == i else 0.0 for i in self.insurers]
        vec += [1.0 if e.centre == c else 0.0 for c in self.centres]
        vec += [float(e.year or 2010), float(len(e.grounds)),
                float(np.log1p(e.premise_chars)),
                1.0 if e.sum_insured else 0.0,
                float(np.log1p(e.sum_insured or 0.0))]
        return np.array([vec], dtype=np.float32)

    def predict(self, e: Example) -> dict:
        raw = float(self.model.predict_proba(self.features(e))[0, 1])
        calibrated = float(self.calibrator.predict([raw])[0])
        return {"p_allowed": calibrated, "p_allowed_uncalibrated": raw,
                "grounds": list(e.grounds)}

    def predict_facts(self, facts: str, *, insurer: str | None = None,
                      centre: str | None = None, year: int | None = None,
                      sum_insured: float | None = None) -> dict:
        """From a plain description of a dispute, as the demo receives it.

        Grounds are read from the text with the same rules used in training.
        """
        e = Example(award_id="query", source_doc="query", y=-1, premise=facts,
                    grounds=[g.value for g in classify_grounds(facts)],
                    insurer=insurer, centre=centre, year=year, line="health",
                    sum_insured=sum_insured, premise_chars=len(facts))
        return self.predict(e)
