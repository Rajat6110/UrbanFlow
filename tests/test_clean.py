import numpy as np
import pandas as pd

from ml.preprocessing import clean


def _frame(values, start="2012-03-01", freq="5min", cols=("a",)):
    idx = pd.date_range(start, periods=len(values), freq=freq, name="timestamp")
    return pd.DataFrame(np.asarray(values, dtype="float32").reshape(len(values), -1), index=idx, columns=list(cols))


def test_zeros_become_nan():
    df = _frame([50, 0, 60])
    out = clean.zeros_to_nan(df)
    assert np.isnan(out.iloc[1, 0]) and out.iloc[0, 0] == 50
    assert df.iloc[1, 0] == 0  # input untouched


def test_regularize_drops_duplicates_and_fills_grid():
    idx = pd.DatetimeIndex(["2012-03-01 00:00", "2012-03-01 00:05", "2012-03-01 00:05", "2012-03-01 00:15"], name="timestamp")
    df = pd.DataFrame({"a": [1.0, 2.0, 99.0, 4.0]}, index=idx)
    out = clean.regularize(df)
    assert len(out) == 4
    assert out.loc["2012-03-01 00:05", "a"] == 2.0  # first duplicate kept
    assert np.isnan(out.loc["2012-03-01 00:10", "a"])  # inserted slot


def test_impute_uses_only_past():
    df = _frame([50, np.nan, np.nan, 60])
    out = clean.impute_past_only(df, limit=6)
    assert out["a"].tolist() == [50, 50, 50, 60]


def test_impute_respects_limit():
    df = _frame([50] + [np.nan] * 8 + [60])
    out = clean.impute_past_only(df, limit=6)
    assert out["a"].iloc[1:7].tolist() == [50] * 6
    assert out["a"].iloc[7:9].isna().all()


def test_impute_leading_nan_stays_nan():
    out = clean.impute_past_only(_frame([np.nan, 50]), limit=6)
    assert np.isnan(out.iloc[0, 0])


def test_outage_mask():
    df = _frame([[np.nan, np.nan], [50, np.nan], [50, 60]], cols=("a", "b"))
    m = clean.outage_mask(df, min_fraction=0.9)
    assert m.tolist() == [True, False, False]


def test_stuck_run_counted():
    vals = [50.0] * 30 + [51, 52] + [70.0] * 40
    report = clean.quality_report(_frame(vals), _frame(vals))
    assert report["stuck_runs_by_sensor"]["a"] == 1  # 70-mph cap run is not "stuck"
    assert report["n_timestamps"] == 72
