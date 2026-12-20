import math

import numpy as np
import pytest

from ml.evaluation import metrics as m


def test_mae_rmse_hand_values():
    y, p = np.array([50.0, 60.0]), np.array([40.0, 60.0])
    assert m.mae(y, p) == 5.0
    assert m.rmse(y, p) == pytest.approx(math.sqrt(50))


def test_masked_mape_excludes_low_speeds():
    mape, excluded = m.masked_mape(np.array([2.0, 50.0]), np.array([20.0, 40.0]), min_true=5.0)
    assert mape == pytest.approx(20.0) and excluded == 0.5


def test_metrics_ignore_nan():
    y, p = np.array([50.0, np.nan, 60.0]), np.array([40.0, 10.0, np.nan])
    r = m.evaluate(y, p)
    assert r["n"] == 1 and r["mae"] == 10.0


def test_smape_and_r2():
    y = np.array([10.0, 20.0, 30.0])
    assert m.smape(y, y) == 0.0
    assert m.r2(y, y) == 1.0
    assert m.r2(y, np.full(3, 20.0)) == pytest.approx(0.0)


def test_evaluate_keys():
    r = m.evaluate(np.array([50.0, 60.0]), np.array([40.0, 60.0]))
    assert set(r) == {"mae", "rmse", "mape", "mape_excluded_frac", "smape", "r2", "n"}
