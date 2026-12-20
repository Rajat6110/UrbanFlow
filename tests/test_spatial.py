import json

import numpy as np
import pandas as pd

from ml.analytics import spatial as sp


def test_propagation_recovers_known_lag():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2012-03-01", periods=4000, freq="5min")
    base = 55 + np.cumsum(rng.normal(0, 1.5, 4000)).clip(-30, 10)
    s = pd.DataFrame({"a": base, "b": np.roll(base, 2) + rng.normal(0, 0.2, 4000)}, index=idx)
    dist = pd.DataFrame({"from": ["a"], "to": ["b"], "cost": [800.0]})
    out = sp.propagation_lags(s, dist, max_lag=6)
    row = out.iloc[0]
    assert row["from"] == "a" and row["to"] == "b" and row["best_lag_steps"] == 2
    assert row["corr"] > 0.5


def test_cluster_groups_nearby_sensors():
    df = pd.DataFrame({"sensor_id": list("abcdef"),
                       "latitude": [34.0, 34.001, 34.002, 34.3, 34.301, 34.6],
                       "longitude": [-118.0, -118.001, -118.0, -118.3, -118.3, -118.6],
                       "is_hotspot": [True, True, True, True, True, True]})
    cl = sp.cluster_hotspots(df, eps_km=1.0, min_samples=2)
    assert cl["a"] == cl["b"] == cl["c"] != -1
    assert cl["d"] == cl["e"] != cl["a"]
    assert cl["f"] == -1


def test_hotspots_rank_slowest_first(synthetic_speeds, synthetic_sensors):
    s = synthetic_speeds.copy()
    s["s3"] = s["s3"] * 0.5
    ff = pd.Series(65.0, index=s.columns)
    h = sp.hotspots(s, ff, synthetic_sensors)
    assert h.iloc[0]["sensor_id"] == "s3"
    assert {"peak_ratio_mean", "share_heavy_severe", "share_heavy_severe_peak", "is_hotspot"} <= set(h.columns)


def test_geojson_valid(synthetic_sensors):
    props = pd.DataFrame({"sensor_id": synthetic_sensors.sensor_id, "mean": 60.0})
    gj = sp.sensors_geojson(synthetic_sensors, props)
    json.dumps(gj)
    f = gj["features"][0]
    assert gj["type"] == "FeatureCollection" and f["geometry"]["type"] == "Point"
    lon, lat = f["geometry"]["coordinates"]
    assert lon == synthetic_sensors.longitude.iloc[0] and lat == synthetic_sensors.latitude.iloc[0]
    assert f["properties"]["sensor_id"] == "s0"
