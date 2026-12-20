"""Shared synthetic fixtures. Synthetic data is used ONLY in tests, never in artifacts."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_synthetic_speeds(n_sensors: int = 6, days: int = 21, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2012-03-01", periods=days * 288, freq="5min", name="timestamp")
    hour = idx.hour.to_numpy()
    weekday = idx.day_of_week.to_numpy() < 5
    peak = ((hour >= 7) & (hour <= 9)) | ((hour >= 16) & (hour <= 18))
    base = 62.0 - 25.0 * (peak & weekday)
    cols = {}
    for i in range(n_sensors):
        vals = base + rng.normal(0, 2, len(idx))
        cols[f"s{i}"] = np.clip(vals, 3, 70)
    return pd.DataFrame(cols, index=idx).astype("float32")


def make_synthetic_sensors(n_sensors: int = 6) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sensor_id": [f"s{i}" for i in range(n_sensors)],
            "latitude": 34.0 + 0.01 * np.arange(n_sensors),
            "longitude": -118.3 + 0.0 * np.arange(n_sensors),
        }
    )


def make_synthetic_distances(n_sensors: int = 6) -> pd.DataFrame:
    rows = [(f"s{i}", f"s{i + 1}", 1000.0) for i in range(n_sensors - 1)]
    rows += [(f"s{i}", f"s{i}", 0.0) for i in range(n_sensors)]
    return pd.DataFrame(rows, columns=["from", "to", "cost"])


@pytest.fixture
def synthetic_speeds() -> pd.DataFrame:
    return make_synthetic_speeds()


@pytest.fixture
def synthetic_sensors() -> pd.DataFrame:
    return make_synthetic_sensors()


@pytest.fixture
def synthetic_distances() -> pd.DataFrame:
    return make_synthetic_distances()
