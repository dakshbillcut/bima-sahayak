"""The shipped B2 object builds exactly the features the evaluated model saw."""
from __future__ import annotations

import numpy as np
import pytest

from bima.models.outcome_artifact import OutcomePredictor
from bima.models.outcome_prediction import Example, featurise


def _ex(i, insurer, centre, grounds, year=2010, si=None):
    return Example(award_id=str(i), source_doc="d", y=i % 2, premise="x" * (100 + i),
                   grounds=grounds, insurer=insurer, centre=centre, year=year,
                   line="health", sum_insured=si, premise_chars=100 + i)


TRAIN = [_ex(0, "National Insurance", "Delhi", ["pre_existing_disease"]),
         _ex(1, "United India", "Chennai", [], si=300000.0),
         _ex(2, None, None, ["waiting_period"], year=None)]
QUERY = [_ex(3, "United India", "Pune", ["pre_existing_disease"], si=500000.0),
         _ex(4, "Star", "Delhi", [], year=None)]


class _Const:
    def predict_proba(self, x):
        return np.tile([0.2, 0.8], (len(x), 1))


class _Identity:
    def predict(self, p):
        return np.asarray(p) * 0.5


def test_frozen_features_equal_featurise_including_unseen_values():
    xtr, xq, names = featurise(TRAIN, QUERY)
    p = OutcomePredictor(insurers=sorted({e.insurer for e in TRAIN if e.insurer}),
                         centres=sorted({e.centre for e in TRAIN if e.centre}),
                         model=_Const(), calibrator=_Identity(), feature_names=names)
    for row, e in zip(xq, QUERY, strict=True):
        assert np.array_equal(p.features(e)[0], row)
    for row, e in zip(xtr, TRAIN, strict=True):
        assert np.array_equal(p.features(e)[0], row)


def test_predict_returns_the_calibrated_probability_first():
    p = OutcomePredictor(insurers=[], centres=[], model=_Const(),
                         calibrator=_Identity(), feature_names=[])
    out = p.predict(QUERY[0])
    assert out["p_allowed_uncalibrated"] == pytest.approx(0.8)
    assert out["p_allowed"] == pytest.approx(0.4)
