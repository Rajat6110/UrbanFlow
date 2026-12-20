"""Supervised (long-format) dataset: one row per (origin time t, sensor), target speed at t+h.

Leakage rules:
* every feature at t uses observations at or before t only (past-only imputation, backward
  rolling windows, lags);
* the target is the *raw* observed speed at t+h, never imputed; rows with a missing target are
  dropped unless ``timestamps`` is given (serving, where the future may be unknown);
* the historical-average feature comes from a table fitted on the training period only.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from ml.config import IMPUTE_LIMIT_STEPS
from ml.features.history import history_features
from ml.features.spatial import neighbour_mean
from ml.features.temporal import calendar_features
from ml.preprocessing.clean import impute_past_only

__all__ = ["FEATURE_COLUMNS", "build_supervised", "history_features"]

CALENDAR = ["hour", "dow", "is_weekend", "month", "is_peak", "is_holiday", "tod_sin", "tod_cos"]
HISTORY = ["lag_0", "lag_1", "lag_3", "lag_6", "lag_12", "lag_1d", "roll_mean_3", "roll_mean_6",
           "roll_mean_12", "roll_std_6", "roll_std_12", "diff_1", "diff_3", "pct_change_3", "lag_0_missing"]
SPATIAL = ["nbr_mean_lag_0", "nbr_mean_diff_3", "nbr_gap", "sensor_code", "latitude", "longitude"]
TARGET_CONTEXT = ["hist_avg"]
FEATURE_COLUMNS = HISTORY + SPATIAL + CALENDAR + TARGET_CONTEXT


def _flat(wide: pd.DataFrame, rows: np.ndarray) -> np.ndarray:
    return wide.to_numpy(dtype="float32")[rows].ravel()


def build_supervised(
    speeds: pd.DataFrame,
    neighbours: dict[str, list[str]],
    sensor_meta: pd.DataFrame,
    horizon_steps: int,
    timestamps: Sequence | None = None,
    hist_avg: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    sensors = list(speeds.columns)
    n = len(sensors)
    imputed = impute_past_only(speeds, limit=IMPUTE_LIMIT_STEPS)
    hist = history_features(imputed)
    nbr0 = neighbour_mean(hist["lag_0"], neighbours)
    nbr_d3 = neighbour_mean(hist["diff_3"], neighbours)
    target = speeds.shift(-horizon_steps)

    if timestamps is None:
        rows = np.arange(len(speeds))
    else:
        rows = speeds.index.get_indexer(pd.DatetimeIndex(timestamps))
        if (rows < 0).any():
            raise KeyError("timestamps not in index")
    idx = speeds.index[rows]

    cols: dict[str, np.ndarray] = {}
    for name in HISTORY:
        if name == "lag_0_missing":
            cols[name] = _flat(speeds.isna().astype("float32"), rows)
        else:
            cols[name] = _flat(hist[name], rows)
    cols["nbr_mean_lag_0"] = _flat(nbr0, rows)
    cols["nbr_mean_diff_3"] = _flat(nbr_d3, rows)
    cols["nbr_gap"] = cols["lag_0"] - cols["nbr_mean_lag_0"]
    meta_s = sensor_meta.set_index("sensor_id").loc[sensors]
    cols["sensor_code"] = np.tile(np.arange(n, dtype="float32"), len(rows))
    cols["latitude"] = np.tile(meta_s["latitude"].to_numpy("float32"), len(rows))
    cols["longitude"] = np.tile(meta_s["longitude"].to_numpy("float32"), len(rows))
    cal = calendar_features(idx)
    for name in CALENDAR:
        cols[name] = np.repeat(cal[name].to_numpy("float32"), n)

    meta = pd.DataFrame({"timestamp": np.repeat(idx.to_numpy(), n), "sensor_id": np.tile(np.array(sensors, dtype=object), len(rows))})
    target_time = meta["timestamp"] + pd.Timedelta(minutes=5 * horizon_steps)
    if hist_avg is None:
        cols["hist_avg"] = np.full(len(meta), np.nan, dtype="float32")
    else:
        key = pd.DataFrame({
            "sensor_id": meta["sensor_id"].to_numpy(),
            "is_weekend": (target_time.dt.day_of_week >= 5).astype(int).to_numpy(),
            "slot": (target_time.dt.hour * 12 + target_time.dt.minute // 5).to_numpy(),
        })
        cols["hist_avg"] = key.merge(hist_avg, on=["sensor_id", "is_weekend", "slot"], how="left")["hist_avg"].to_numpy("float32")

    X = pd.DataFrame(cols)[FEATURE_COLUMNS]
    y = pd.Series(_flat(target, rows), name="y")
    if timestamps is None:
        keep = ~np.isnan(y.to_numpy())
        X, y, meta = X[keep].reset_index(drop=True), y[keep].reset_index(drop=True), meta[keep].reset_index(drop=True)
    return X, y, meta
