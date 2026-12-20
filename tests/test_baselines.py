import numpy as np
import pandas as pd
import pytest

from ml.features import build, spatial
from ml.training import baselines as b


@pytest.fixture
def data(synthetic_speeds, synthetic_sensors, synthetic_distances):
    nbrs = spatial.nearest_neighbours(synthetic_distances, list(synthetic_speeds.columns), k=2)
    table = b.historical_average_table(synthetic_speeds.iloc[: 288 * 14])
    X, y, meta = build.build_supervised(synthetic_speeds, nbrs, synthetic_sensors, 12, hist_avg=table)
    return X, y, meta, table


def test_persistence_returns_lag0(data):
    X, y, meta, _ = data
    p = b.PersistenceForecaster().fit(X, y, meta).predict(X, meta)
    np.testing.assert_array_equal(p, X["lag_0"].to_numpy())


def test_moving_average_returns_roll_mean_12(data):
    X, y, meta, _ = data
    p = b.MovingAverageForecaster().fit(X, y, meta).predict(X, meta)
    np.testing.assert_array_equal(p, X["roll_mean_12"].to_numpy())


def test_historical_average_table_values():
    idx = pd.date_range("2012-03-05", periods=288 * 14, freq="5min", name="timestamp")  # Mon, 2 weeks
    s = pd.DataFrame({"a": np.where(idx.day_of_week < 5, 40.0, 60.0)}, index=idx)
    s.iloc[0, 0] = 30.0  # Monday 00:00 week 1
    t = b.historical_average_table(s).set_index(["sensor_id", "is_weekend", "slot"])["hist_avg"]
    assert t[("a", 0, 0)] == pytest.approx((30 + 40 * 4 + 40 * 5) / 10)
    assert t[("a", 1, 100)] == 60.0
    assert len(t) == 2 * 288


def test_historical_average_uses_target_slot(data):
    X, y, meta, table = data
    t = pd.Timestamp("2012-03-05 08:00")  # Monday; 60 min ahead -> 09:00 slot
    row = (meta["timestamp"] == t) & (meta["sensor_id"] == "s0")
    expected = table.set_index(["sensor_id", "is_weekend", "slot"]).loc[("s0", 0, 108), "hist_avg"]
    p = b.HistoricalAverageForecaster().fit(X, y, meta).predict(X, meta)
    assert p[row.to_numpy()][0] == pytest.approx(expected)


def test_historical_average_fit_ignores_val_test(synthetic_speeds):
    train = synthetic_speeds.iloc[: 288 * 14]
    t1 = b.historical_average_table(train)
    changed = synthetic_speeds.copy()
    changed.iloc[288 * 14:] = 5.0
    t2 = b.historical_average_table(changed.iloc[: 288 * 14])
    pd.testing.assert_frame_equal(t1, t2)


def test_historical_average_falls_back_to_sensor_mean(data):
    X, y, meta, _ = data
    X2 = X.copy()
    X2.loc[0, "hist_avg"] = np.nan
    f = b.HistoricalAverageForecaster().fit(X, y, meta)
    p = f.predict(X2, meta)
    assert p[0] == pytest.approx(y[meta["sensor_id"] == meta.loc[0, "sensor_id"]].mean())
