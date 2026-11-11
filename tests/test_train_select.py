"""Dev-based epoch selection with early stopping (B2 design)."""
from __future__ import annotations

import pytest

from bima.models.train_select import EarlyStopping, choose_lr


def test_keeps_the_best_epoch_and_stops_after_patience():
    es = EarlyStopping(patience=2)
    seq = [0.60, 0.70, 0.68, 0.69, 0.75]
    stops = [es.update(epoch, f1) for epoch, f1 in enumerate(seq[:4], start=1)]
    # 0.68 and 0.69 do not beat 0.70: two epochs without improvement -> stop at 4
    assert stops == [False, False, False, True]
    assert (es.best_epoch, es.best) == (2, 0.70)


def test_improvement_resets_patience():
    es = EarlyStopping(patience=2)
    assert not es.update(1, 0.5)
    assert not es.update(2, 0.4)
    assert not es.update(3, 0.6)      # improvement
    assert not es.update(4, 0.6)      # equal is not an improvement
    assert es.update(5, 0.59)
    assert es.best_epoch == 3


def test_first_epoch_is_always_kept():
    es = EarlyStopping(patience=1)
    assert es.update(1, 0.0) is False
    assert es.best_epoch == 1


def test_lr_choice_is_the_highest_mean_dev_score_and_ties_go_to_the_lower_lr():
    runs = [{"lr": 1e-5, "best_dev_f1": 0.70}, {"lr": 1e-5, "best_dev_f1": 0.72},
            {"lr": 2e-5, "best_dev_f1": 0.74}, {"lr": 2e-5, "best_dev_f1": 0.70},
            {"lr": 3e-5, "best_dev_f1": 0.60}, {"lr": 3e-5, "best_dev_f1": 0.82}]
    assert choose_lr(runs) == 2e-5          # means 0.71, 0.72, 0.71
    runs[2]["best_dev_f1"] = 0.72           # now 0.71, 0.71, 0.71: tie -> lowest lr
    assert choose_lr(runs) == 1e-5


def test_lr_choice_refuses_unequal_seed_counts():
    with pytest.raises(ValueError):
        choose_lr([{"lr": 1e-5, "best_dev_f1": 0.7}, {"lr": 1e-5, "best_dev_f1": 0.7},
                   {"lr": 2e-5, "best_dev_f1": 0.7}])
