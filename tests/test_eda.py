import numpy as np
import pandas as pd

from ml.eda import aggregates as agg


def test_hourly_profile_shape_and_means(synthetic_speeds):
    hp = agg.hourly_profile(synthetic_speeds)
    assert list(hp.columns) == ["hour", "mean", "p10", "p90"]
    assert len(hp) == 24
    m = hp.set_index("hour")["mean"]
    assert m[8] < m[3] - 10  # synthetic weekday peak dip


def test_weekday_weekend_split(synthetic_speeds):
    ww = agg.weekday_weekend_profile(synthetic_speeds)
    assert list(ww.columns) == ["time_of_day", "weekday", "weekend"]
    assert len(ww) == 288
    row = ww.set_index("time_of_day").loc["08:00"]
    assert row["weekend"] > 55 and row["weekday"] < 45  # weekends have no synthetic dip


def test_day_hour_matrix_shape(synthetic_speeds):
    m = agg.day_hour_matrix(synthetic_speeds)
    assert m.shape == (7, 24)
    assert m.loc[5, 8] > m.loc[0, 8]  # Saturday 08h faster than Monday 08h


def test_neighbour_correlation_ignores_nan(synthetic_speeds, synthetic_distances):
    s = synthetic_speeds.copy()
    s.iloc[:100, 0] = np.nan
    nc = agg.neighbour_correlation(s, synthetic_distances, k=2)
    assert {"from", "to", "distance_m", "corr", "corr_level"} <= set(nc.columns)
    assert (nc["corr_level"] > nc["corr"]).all()  # levels share the daily cycle; changes are noisier
    assert nc["corr"].notna().all()
    assert (nc["from"] != nc["to"]).all()


def test_sensor_summary_columns(synthetic_speeds, synthetic_sensors):
    ss = agg.sensor_summary(synthetic_speeds, synthetic_sensors)
    assert len(ss) == 6
    assert {"sensor_id", "mean", "missing_pct", "peak_mean", "offpeak_mean", "latitude"} <= set(ss.columns)
    assert (ss["peak_mean"] < ss["offpeak_mean"]).all()


def test_daily_series(synthetic_speeds):
    d = agg.daily_series(synthetic_speeds)
    assert len(d) == 21 and list(d.columns) == ["date", "mean", "min_hourly"]
