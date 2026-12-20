"""Baseline forecasters. Every complex model must beat these to be worth its cost."""
from __future__ import annotations

import numpy as np
import pandas as pd


def historical_average_table(speeds_train: pd.DataFrame) -> pd.DataFrame:
    """Mean speed per sensor x (weekday/weekend) x 5-minute slot of day, from training data only."""
    long = speeds_train.stack().rename("v").reset_index()
    long.columns = ["timestamp", "sensor_id", "v"]
    ts = long["timestamp"].dt
    long["is_weekend"] = (ts.day_of_week >= 5).astype(int)
    long["slot"] = ts.hour * 12 + ts.minute // 5
    out = long.groupby(["sensor_id", "is_weekend", "slot"], as_index=False)["v"].mean()
    return out.rename(columns={"v": "hist_avg"}).astype({"hist_avg": "float32"})


class PersistenceForecaster:
    """Speed at t+h equals the last observed speed (lag_0, past-imputed for <= 30 min)."""

    name = "persistence"

    def fit(self, X, y, meta, **kwargs):
        return self

    def predict(self, X: pd.DataFrame, meta: pd.DataFrame) -> np.ndarray:
        return X["lag_0"].to_numpy(dtype="float32")


class MovingAverageForecaster:
    """Mean of the last 12 readings (1 hour)."""

    name = "moving_average"

    def fit(self, X, y, meta, **kwargs):
        return self

    def predict(self, X: pd.DataFrame, meta: pd.DataFrame) -> np.ndarray:
        return X["roll_mean_12"].to_numpy(dtype="float32")


class HistoricalAverageForecaster:
    """Training-period mean for the sensor at the target's weekday/weekend 5-minute slot.

    The lookup itself is the ``hist_avg`` feature (fitted on train in ``historical_average_table``);
    fit() only learns per-sensor means as a fallback for slots never observed in training.
    """

    name = "historical_average"

    def fit(self, X, y, meta, **kwargs):
        self.sensor_mean_ = pd.Series(np.asarray(y), index=meta["sensor_id"].to_numpy()).groupby(level=0).mean()
        return self

    def predict(self, X: pd.DataFrame, meta: pd.DataFrame) -> np.ndarray:
        p = X["hist_avg"].to_numpy(dtype="float32").copy()
        miss = np.isnan(p)
        if miss.any():
            p[miss] = meta["sensor_id"][miss].map(self.sensor_mean_).to_numpy(dtype="float32")
        return p
