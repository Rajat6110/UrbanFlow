import numpy as np
import pandas as pd
import pytest

from ml.analytics import congestion as c


def test_band_edges():
    ff = np.full(5, 100.0)
    lv = c.classify(np.array([85.0, 84.9, 45.0, 44.9, 65.0]), ff)
    assert lv.tolist() == [0, 1, 2, 3, 1]


def test_classify_nan_is_minus_one():
    assert c.classify(np.array([np.nan]), np.array([60.0])).tolist() == [-1]


def test_free_flow_is_85th_percentile_of_train(synthetic_speeds):
    ff = c.free_flow_speeds(synthetic_speeds)
    assert ff["s0"] == pytest.approx(synthetic_speeds["s0"].quantile(0.85))


def test_probabilities_sum_to_one():
    rng = np.random.default_rng(0)
    pools = {k: rng.normal(0, 5, 500) for k in range(4)}
    p = c.class_probabilities(np.array([30.0, 55.0, 64.0]), np.array([65.0, 65.0, 65.0]), pools)
    assert p.shape == (3, 4)
    np.testing.assert_allclose(p.sum(axis=1), 1.0)


def test_zero_residuals_gives_point_class():
    p = c.class_probabilities(np.array([30.0, 60.0]), np.array([65.0, 65.0]), np.zeros(10))
    assert p[0].tolist() == [0, 0, 1, 0] and p[1].tolist() == [1, 0, 0, 0]


def test_residual_pools_by_predicted_class():
    y = np.array([60.0, 62.0, 30.0, 20.0])
    p = np.array([61.0, 61.0, 32.0, 25.0])
    pools = c.residual_pools(y, p, np.full(4, 65.0), min_size=1)
    assert sorted(pools[0].tolist()) == [-1.0, 1.0]
    assert pools[2].tolist() == [-2.0] and pools[3].tolist() == [-5.0]
    assert pools[1].size > 0  # empty class falls back to the pooled residuals


def test_evaluate_classification_perfect():
    df = pd.DataFrame({"sensor_id": ["a"] * 4, "horizon": [15] * 4, "y_true": [60.0, 50.0, 35.0, 10.0],
                       "xgboost": [60.0, 50.0, 35.0, 10.0]})
    r = c.evaluate_classification(df, pd.Series({"a": 65.0}), models=["xgboost"])
    assert r["15"]["xgboost"]["accuracy"] == 1.0
    assert r["15"]["xgboost"]["confusion"] == [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
