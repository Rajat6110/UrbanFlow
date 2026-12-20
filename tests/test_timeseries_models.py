import numpy as np
import pandas as pd

from ml.training import timeseries_models as tsm


def _sine(days=16, seed=0):
    idx = pd.date_range("2012-03-01", periods=days * 288, freq="5min", name="timestamp")
    t = np.arange(len(idx))
    rng = np.random.default_rng(seed)
    # daily cycle + AR(1) noise
    e = np.zeros(len(idx))
    for i in range(1, len(idx)):
        e[i] = 0.9 * e[i - 1] + rng.normal(0, 1)
    return pd.Series(55 + 8 * np.sin(2 * np.pi * t / 288) + e, index=idx)


def test_sarima_tracks_sinusoid():
    s = _sine()
    train, test = s.iloc[: 14 * 288], s.iloc[14 * 288:]
    out = tsm.sarima_rolling_forecast(train, test, {15: 3, 60: 12}, origin_every=24, train_weeks=2)
    assert set(out.columns) == {"origin", "horizon", "y_true", "y_pred"}
    sub = out[out.horizon == 15]
    mae = (sub.y_true - sub.y_pred).abs().mean()
    mae_mean = (sub.y_true - train.mean()).abs().mean()
    assert mae < 0.5 * mae_mean


def test_rolling_forecast_uses_only_data_up_to_origin():
    s = _sine()
    train, test = s.iloc[: 14 * 288], s.iloc[14 * 288:]
    a = tsm.sarima_rolling_forecast(train, test, {30: 6}, origin_every=48, train_weeks=2)
    origin = a.origin.iloc[3]
    corrupted = test.copy()
    corrupted[corrupted.index > origin] = 999.0
    b = tsm.sarima_rolling_forecast(train, corrupted, {30: 6}, origin_every=48, train_weeks=2)
    pa = a[a.origin == origin].y_pred.iloc[0]
    pb = b[b.origin == origin].y_pred.iloc[0]
    assert abs(pa - pb) < 1e-6


def test_prophet_forecast_shape():
    s = _sine(days=10)
    train, test = s.iloc[: 8 * 288], s.iloc[8 * 288:]
    out = tsm.prophet_rolling_forecast(train, test, {15: 3}, origin_every=48)
    assert len(out) > 0 and out.y_pred.notna().all()


def test_select_sample_sensors_is_stratified():
    idx = pd.date_range("2012-03-05", periods=288 * 14, freq="5min", name="timestamp")
    speeds = pd.DataFrame({f"s{i}": np.full(len(idx), 20.0 + 5 * i) for i in range(10)}, index=idx)
    speeds.iloc[-500:, 0] = np.nan  # s0 has >10% missing in the "test" tail
    chosen = tsm.select_sample_sensors(speeds, test_start=idx[-2000], n=3)
    assert len(chosen) == 3 and "s0" not in chosen
    assert chosen[0] == "s1" and chosen[-1] == "s9"  # spans slowest to fastest
