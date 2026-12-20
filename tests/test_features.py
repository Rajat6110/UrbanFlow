import numpy as np
import pandas as pd
import pytest

from ml.features import build, spatial, temporal
from ml.preprocessing.clean import impute_past_only


@pytest.fixture
def parts(synthetic_speeds, synthetic_sensors, synthetic_distances):
    nbrs = spatial.nearest_neighbours(synthetic_distances, list(synthetic_speeds.columns), k=2)
    return synthetic_speeds, nbrs, synthetic_sensors


def test_no_future_leakage(parts):
    speeds, nbrs, sensors = parts
    speeds = speeds.copy()
    speeds.iloc[2990:3010, 1] = np.nan  # missing values around the cut-off
    t0 = speeds.index[3000]
    origins = speeds.index[speeds.index <= t0]
    X1, _, _ = build.build_supervised(speeds, nbrs, sensors, horizon_steps=3, timestamps=origins)
    future = speeds.copy()
    future.loc[future.index > t0] = 999.0
    X2, _, _ = build.build_supervised(future, nbrs, sensors, horizon_steps=3, timestamps=origins)
    pd.testing.assert_frame_equal(X1, X2)


def test_target_is_value_at_t_plus_h(parts):
    speeds, nbrs, sensors = parts
    X, y, meta = build.build_supervised(speeds, nbrs, sensors, horizon_steps=6)
    for i in [0, 500, 10_000]:
        t, s = meta.iloc[i]["timestamp"], meta.iloc[i]["sensor_id"]
        assert y.iloc[i] == speeds.loc[t + pd.Timedelta(minutes=30), s]


def test_target_never_imputed(parts):
    speeds, nbrs, sensors = parts
    s = speeds.copy()
    s.iloc[100:103, 0] = np.nan
    X, y, meta = build.build_supervised(s, nbrs, sensors, horizon_steps=3)
    assert not y.isna().any()
    bad = s.index[100:103]
    target_times = meta["timestamp"] + pd.Timedelta(minutes=15)
    assert not ((meta["sensor_id"] == "s0") & target_times.isin(bad)).any()


def test_serving_rows_keep_nan_target(parts):
    speeds, nbrs, sensors = parts
    last = speeds.index[-1]
    X, y, meta = build.build_supervised(speeds, nbrs, sensors, horizon_steps=3, timestamps=[last])
    assert len(X) == speeds.shape[1] and y.isna().all()
    assert list(X.columns) == build.FEATURE_COLUMNS


def test_rolling_window_ends_at_t():
    idx = pd.date_range("2012-03-01", periods=20, freq="5min", name="timestamp")
    s = pd.DataFrame({"a": np.arange(20, dtype="float32")}, index=idx)
    h = build.history_features(impute_past_only(s))
    assert h["roll_mean_3"].iloc[10, 0] == pytest.approx((8 + 9 + 10) / 3)
    assert h["lag_3"].iloc[10, 0] == 7
    assert h["diff_3"].iloc[10, 0] == 3


def test_neighbours_exclude_self_and_use_road_cost():
    d = pd.DataFrame({"from": ["a", "a", "a", "c", "a"], "to": ["a", "b", "c", "a", "d"],
                      "cost": [0.0, 500.0, 900.0, 100.0, 50.0]})
    n = spatial.nearest_neighbours(d, ["a", "b", "c"], k=2)
    assert n["a"] == ["c", "b"]  # c via reverse edge 100 m; d not in sensor list
    assert "a" in n["c"] and "c" not in n["c"]


def test_calendar_memorial_day_2012():
    idx = pd.DatetimeIndex(["2012-05-28 08:00", "2012-05-29 08:00"])
    cal = temporal.calendar_features(idx)
    assert cal["is_holiday"].tolist() == [1, 0]


def test_peak_flag_weekday_only():
    idx = pd.DatetimeIndex(["2012-03-05 08:00", "2012-03-10 08:00", "2012-03-05 12:00", "2012-03-05 18:55"])
    cal = temporal.calendar_features(idx)
    assert cal["is_peak"].tolist() == [1, 0, 0, 1]


def test_hist_avg_looks_up_target_slot(parts):
    speeds, nbrs, sensors = parts
    table = pd.DataFrame({"sensor_id": ["s0"], "is_weekend": [0], "slot": [9 * 12], "hist_avg": [42.0]})
    t = pd.Timestamp("2012-03-05 08:00")  # Monday
    X, _, meta = build.build_supervised(speeds, nbrs, sensors, horizon_steps=12, timestamps=[t], hist_avg=table)
    row = X[(meta["sensor_id"] == "s0").to_numpy()]
    assert row["hist_avg"].iloc[0] == 42.0


def test_pct_change_is_clipped():
    idx = pd.date_range("2012-03-01", periods=6, freq="5min", name="timestamp")
    s = pd.DataFrame({"a": [0.5, 0.5, 0.5, 60.0, 60.0, 60.0]}, index=idx, dtype="float32")
    h = build.history_features(s)
    assert h["pct_change_3"]["a"].max() <= 2.0
