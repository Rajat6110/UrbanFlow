"""Spatial traffic intelligence at sensor level: hotspots, hotspot clusters, congestion propagation.

All results are about point sensors on highways; nothing is interpolated onto road segments.
"""
from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from ml import config
from ml.analytics.congestion import classify
from ml.features.temporal import peak_mask

log = logging.getLogger(__name__)
EARTH_KM = 6371.0


def hotspots(speeds: pd.DataFrame, free_flow: pd.Series, sensors: pd.DataFrame) -> pd.DataFrame:
    ff = free_flow.reindex(speeds.columns).to_numpy()[None, :]
    ratio = speeds.to_numpy() / ff
    lv = classify(speeds.to_numpy(), ff)
    obs = lv >= 0
    hs = (lv >= 2) & obs
    peak = peak_mask(speeds.index)
    df = pd.DataFrame({
        "sensor_id": speeds.columns,
        "peak_ratio_mean": np.nanmean(ratio[peak], axis=0),
        "share_heavy_severe": hs.sum(0) / np.maximum(obs.sum(0), 1),
        "share_heavy_severe_peak": hs[peak].sum(0) / np.maximum(obs[peak].sum(0), 1),
        "free_flow": free_flow.reindex(speeds.columns).to_numpy(),
    })
    df["is_hotspot"] = df["share_heavy_severe_peak"] >= df["share_heavy_severe_peak"].quantile(0.75)
    df = df.merge(sensors[["sensor_id", "latitude", "longitude"]], on="sensor_id", how="left")
    df = df.sort_values("share_heavy_severe_peak", ascending=False).reset_index(drop=True)
    df["rank"] = np.arange(1, len(df) + 1)
    return df


def cluster_hotspots(df: pd.DataFrame, eps_km: float = 2.0, min_samples: int = 3) -> pd.Series:
    """DBSCAN (haversine) over hotspot sensors. Returns cluster id per sensor; -1 = not in a cluster."""
    out = pd.Series(-1, index=df["sensor_id"].to_numpy(), dtype=int)
    hot = df[df["is_hotspot"]]
    if len(hot) >= min_samples:
        coords = np.deg2rad(hot[["latitude", "longitude"]].to_numpy())
        labels = DBSCAN(eps=eps_km / EARTH_KM, min_samples=min_samples, metric="haversine").fit_predict(coords)
        out[hot["sensor_id"].to_numpy()] = labels
    return out


def propagation_lags(speeds: pd.DataFrame, distances: pd.DataFrame, max_lag: int = 12,
                     max_dist_m: float = 5000.0) -> pd.DataFrame:
    """For each directed road edge from->to (<= max_dist_m), the lag (in 5-min steps, -max..+max) that
    maximises the correlation between 15-min-smoothed speed changes at `from` (t) and `to` (t+lag).
    Positive lag: changes at `to` follow those at `from`."""
    sm = speeds.rolling(3, min_periods=2).mean().diff()
    z = (sm - sm.mean()) / sm.std()
    valid = z.notna().to_numpy()
    zv = z.fillna(0.0).to_numpy()
    pos = {c: i for i, c in enumerate(speeds.columns)}
    edges = distances[(distances["from"] != distances["to"]) & (distances["cost"] <= max_dist_m)
                      & distances["from"].isin(pos) & distances["to"].isin(pos)]
    lags = np.arange(-max_lag, max_lag + 1)
    rows = []
    T = len(zv)
    for a, b, cost in zip(edges["from"], edges["to"], edges["cost"], strict=False):
        xa, xb, va, vb = zv[:, pos[a]], zv[:, pos[b]], valid[:, pos[a]], valid[:, pos[b]]
        best = (np.nan, -np.inf)
        corr_at = {}
        for lag in lags:
            if lag >= 0:
                x, y, m = xa[: T - lag], xb[lag:], va[: T - lag] & vb[lag:]
            else:
                x, y, m = xa[-lag:], xb[: T + lag], va[-lag:] & vb[: T + lag]
            n = m.sum()
            c = float(np.dot(x[m], y[m]) / n) if n > 100 else np.nan
            corr_at[int(lag)] = c
            if c > best[1]:
                best = (int(lag), c)
        rows.append({"from": a, "to": b, "distance_m": float(cost), "best_lag_steps": best[0], "corr": best[1],
                     "corr_lag0": corr_at[0]})
    return pd.DataFrame(rows)


def sensors_geojson(sensors: pd.DataFrame, props: pd.DataFrame) -> dict:
    df = sensors[["sensor_id", "latitude", "longitude"]].merge(props, on="sensor_id", how="left")
    feats = []
    for rec in json.loads(df.to_json(orient="records")):
        lat, lon = rec.pop("latitude"), rec.pop("longitude")
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": rec})
    return {"type": "FeatureCollection", "features": feats}


def run(dataset: str) -> dict:
    from ml.analytics.congestion import free_flow_speeds
    from ml.eda.aggregates import sensor_summary
    from ml.preprocessing.pipeline import load_processed
    from ml.training.train import prepare

    prep = prepare(dataset)
    out = config.artifacts_dir(dataset)
    _, _, dist = load_processed(dataset)
    train = prep.speeds[prep.speeds.index <= prep.split.train_end]
    ff = free_flow_speeds(train)
    hs = hotspots(prep.speeds, ff, prep.sensors)
    hs["cluster"] = hs["sensor_id"].map(cluster_hotspots(hs))
    prop = propagation_lags(train, dist)
    prop.to_parquet(out / "propagation.parquet", index=False)
    strong = prop[prop["corr"] >= 0.3]
    summ = sensor_summary(prep.speeds, prep.sensors).drop(columns=["latitude", "longitude"])
    props = summ.merge(hs.drop(columns=["latitude", "longitude"]), on="sensor_id")
    (out / "sensors.geojson").write_text(json.dumps(sensors_geojson(prep.sensors, props)))
    clusters = (hs[hs["cluster"] >= 0].groupby("cluster")
                .agg(n=("sensor_id", "size"), sensors=("sensor_id", list), lat=("latitude", "mean"),
                     lon=("longitude", "mean"), share_heavy_severe_peak=("share_heavy_severe_peak", "mean")).reset_index())
    report = {
        "hotspot_rule": "top quartile of share of weekday-peak readings at Heavy/Severe (project-defined levels)",
        "n_hotspots": int(hs["is_hotspot"].sum()),
        "clusters": json.loads(clusters.to_json(orient="records")),
        "hotspots": json.loads(hs.head(25).to_json(orient="records")),
        "propagation": {
            "edges_evaluated": int(len(prop)), "max_distance_m": 5000, "edges_corr_ge_0_3": int(len(strong)),
            "lag_distribution_strong": {str(k): int(v) for k, v in strong["best_lag_steps"].value_counts().sort_index().items()},
            "median_lag_minutes_strong_positive": float(5 * strong.loc[strong.best_lag_steps > 0, "best_lag_steps"].median())
            if (strong.best_lag_steps > 0).any() else None,
            "share_strong_with_negative_lag": float((strong["best_lag_steps"] < 0).mean()) if len(strong) else None,
        },
    }
    (out / "spatial.json").write_text(json.dumps(report, indent=1))
    log.info("spatial: %d hotspots, %d clusters", report["n_hotspots"], len(clusters))
    return report
