"""Pure aggregation functions over a wide speed frame (NaN = missing).

They feed the EDA report, the notebooks and the dashboard (via JSON artifacts).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.features.temporal import peak_mask


def _network_mean(speeds: pd.DataFrame) -> pd.Series:
    return speeds.mean(axis=1, skipna=True)


def hourly_profile(speeds: pd.DataFrame) -> pd.DataFrame:
    """Network-wide speed by hour of day: mean and 10th/90th percentile over all readings."""
    long = speeds.stack().rename("speed").reset_index()
    long["hour"] = long["timestamp"].dt.hour
    g = long.groupby("hour")["speed"]
    out = pd.DataFrame({"mean": g.mean(), "p10": g.quantile(0.1), "p90": g.quantile(0.9)})
    return out.reindex(range(24)).reset_index()


def day_hour_matrix(speeds: pd.DataFrame) -> pd.DataFrame:
    """Mean network speed, rows = dayofweek (0=Mon), columns = hour."""
    net = _network_mean(speeds)
    df = pd.DataFrame({"dow": net.index.day_of_week, "hour": net.index.hour, "v": net.to_numpy()})
    return df.pivot_table(index="dow", columns="hour", values="v", aggfunc="mean").reindex(
        index=range(7), columns=range(24)
    )


def weekday_weekend_profile(speeds: pd.DataFrame) -> pd.DataFrame:
    net = _network_mean(speeds)
    tod = net.index.strftime("%H:%M")
    weekend = net.index.day_of_week >= 5
    df = pd.DataFrame({"time_of_day": tod, "weekend": weekend, "v": net.to_numpy()})
    p = df.pivot_table(index="time_of_day", columns="weekend", values="v", aggfunc="mean")
    p = p.rename(columns={False: "weekday", True: "weekend"}).reset_index()
    p.columns.name = None
    return p[["time_of_day", "weekday", "weekend"]]


def sensor_summary(speeds: pd.DataFrame, sensors: pd.DataFrame) -> pd.DataFrame:
    peak = peak_mask(speeds.index)
    out = pd.DataFrame(
        {
            "sensor_id": speeds.columns,
            "mean": speeds.mean().to_numpy(),
            "std": speeds.std().to_numpy(),
            "p05": speeds.quantile(0.05).to_numpy(),
            "missing_pct": 100 * speeds.isna().mean().to_numpy(),
            "peak_mean": speeds[peak].mean().to_numpy(),
            "offpeak_mean": speeds[~peak].mean().to_numpy(),
        }
    )
    out["peak_drop"] = out["offpeak_mean"] - out["peak_mean"]
    return out.merge(sensors[["sensor_id", "latitude", "longitude"]], on="sensor_id", how="left")


def daily_series(speeds: pd.DataFrame) -> pd.DataFrame:
    net = _network_mean(speeds)
    hourly = net.resample("1h").mean()
    out = pd.DataFrame({"mean": net.resample("1D").mean(), "min_hourly": hourly.resample("1D").min()})
    out.index.name = "date"
    return out.reset_index()


def nearest_by_road(distances: pd.DataFrame, sensor_ids, k: int) -> pd.DataFrame:
    """k nearest sensors by road distance in either direction (self excluded)."""
    ids = set(sensor_ids)
    d = distances[(distances["from"] != distances["to"]) & distances["from"].isin(ids) & distances["to"].isin(ids)]
    both = pd.concat([d, d.rename(columns={"from": "to", "to": "from"})], ignore_index=True)
    both = both.groupby(["from", "to"], as_index=False)["cost"].min()
    both = both.sort_values(["from", "cost"]).groupby("from").head(k)
    return both.rename(columns={"cost": "distance_m"}).reset_index(drop=True)


def neighbour_correlation(speeds: pd.DataFrame, distances: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Correlation between each sensor and its k road neighbours.

    ``corr``: Pearson r of 5-minute speed *changes* (co-movement of shocks);
    ``corr_level``: Pearson r of speed levels (dominated by the shared daily cycle).
    """
    pairs = nearest_by_road(distances, speeds.columns, k)
    diffs = speeds.diff()
    pairs["corr"] = np.asarray([diffs[a].corr(diffs[b]) for a, b in zip(pairs["from"], pairs["to"])], dtype=float)
    pairs["corr_level"] = np.asarray([speeds[a].corr(speeds[b]) for a, b in zip(pairs["from"], pairs["to"])], dtype=float)
    return pairs
