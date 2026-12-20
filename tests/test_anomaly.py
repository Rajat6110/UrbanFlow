import numpy as np
import pandas as pd
import pytest

from ml.anomaly_detection import detect as d
from ml.features import spatial

TRAIN_END = pd.Timestamp("2012-03-14 23:55")


@pytest.fixture
def nbrs(synthetic_speeds, synthetic_distances):
    return spatial.nearest_neighbours(synthetic_distances, list(synthetic_speeds.columns), k=2)


def _hour(df, sensor, t):
    return df[(df.sensor_id == sensor) & (df.timestamp == pd.Timestamp(t).floor("h"))]


def test_spike_is_sensor_fault(synthetic_speeds, nbrs):
    s = synthetic_speeds.copy()
    t = pd.Timestamp("2012-03-16 12:30")  # Friday midday, test region
    s.loc[t, "s2"] = 5.0  # one-reading collapse and recovery
    flags = d.fault_flags(s, d.robust_zscores(s, d.reference_profile(s[s.index <= TRAIN_END])), nbrs)
    assert ((flags.sensor_id == "s2") & (flags.timestamp == t) & (flags.fault_type == "spike")).any()
    out = d.detect_frame(s, nbrs, TRAIN_END)
    assert _hour(out, "s2", t).category.iloc[0] == "sensor_fault"


def test_coordinated_slowdown_is_traffic(synthetic_speeds, nbrs):
    s = synthetic_speeds.copy()
    win = (s.index >= "2012-03-16 12:00") & (s.index < "2012-03-16 13:00")
    s.loc[win, ["s1", "s2", "s3"]] -= 30.0
    out = d.detect_frame(s, nbrs, TRAIN_END)
    row = _hour(out, "s2", "2012-03-16 12:00")
    assert len(row) == 1 and row.category.iloc[0] == "traffic" and row.direction.iloc[0] == "slowdown"
    assert row.methods_flagged.iloc[0] >= 2


def test_stuck_detected(synthetic_speeds, nbrs):
    s = synthetic_speeds.copy()
    s.loc["2012-03-17 01:00":"2012-03-17 04:00", "s4"] = 41.5
    z = d.robust_zscores(s, d.reference_profile(s[s.index <= TRAIN_END]))
    flags = d.fault_flags(s, z, nbrs)
    assert (flags[flags.sensor_id == "s4"].fault_type == "stuck").sum() >= 24


def test_profile_fitted_on_train_only(synthetic_speeds):
    a = d.reference_profile(synthetic_speeds[synthetic_speeds.index <= TRAIN_END])
    changed = synthetic_speeds.copy()
    changed[changed.index > TRAIN_END] = 1.0
    b = d.reference_profile(changed[changed.index <= TRAIN_END])
    pd.testing.assert_frame_equal(a.median, b.median)


def test_normal_data_rarely_flagged(synthetic_speeds, nbrs):
    out = d.detect_frame(synthetic_speeds, nbrs, TRAIN_END)
    hours = len(synthetic_speeds.resample("1h").mean()) * synthetic_speeds.shape[1]
    assert (out.methods_flagged >= 2).sum() / hours < 0.02


def test_statistical_detector_calibrated_to_one_percent_of_training_hours(synthetic_speeds, nbrs):
    rng = np.random.default_rng(1)
    s = synthetic_speeds.copy()
    hours = s.index.floor("h")
    shift = pd.Series(rng.normal(0, 8, hours.nunique()), index=hours.unique())
    s = (s.add(shift.reindex(hours).to_numpy(), axis=0)).clip(3, 70)
    out = d.detect_frame(s, nbrs, TRAIN_END)
    n_train_hours = len(s[s.index <= TRAIN_END].resample("1h").mean()) * s.shape[1]
    flagged = out[(out.period == "train") & out.stat_flag]
    assert len(flagged) / n_train_hours <= 0.015
