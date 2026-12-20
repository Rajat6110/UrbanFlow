from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends

from backend.app.api.deps import get_store
from backend.app.schemas.common import clean, records
from ml import config
from ml.analytics.congestion import LEVELS, classify
from ml.features.build import build_supervised
from ml.features.history import DAY_STEPS

router = APIRouter(tags=["overview"])


def network_forecast(store, horizon_min: int = 30) -> pd.DataFrame:
    """XGBoost forecast for every sensor at the latest recorded timestamp."""
    t = store.latest_timestamp
    window = store.speeds.loc[t - pd.Timedelta(minutes=5 * (DAY_STEPS + 40)): t]
    X, _, meta = build_supervised(window, store.neighbours, store.sensors, config.HORIZONS[horizon_min],
                                  timestamps=[t], hist_avg=store.hist_table)
    model = store.models.get(("xgboost", horizon_min)) or store.models[("persistence", horizon_min)]
    pred = model.predict(X, meta)
    pred[np.isnan(X["lag_0"].to_numpy())] = np.nan  # no forecast without a recent observation
    ff = store.free_flow.reindex(meta["sensor_id"]).to_numpy()
    lv = classify(pred, ff)
    return pd.DataFrame({"sensor_id": meta["sensor_id"], "predicted_speed": pred, "predicted_level_code": lv})


def _dist(codes) -> dict[str, int]:
    codes = np.asarray(codes)
    d = {LEVELS[k]: int((codes == k).sum()) for k in range(4)}
    d["No data"] = int((codes < 0).sum())
    return d


@router.get("/overview", summary="Network headline metrics at the latest recorded timestamp")
def overview(store=Depends(get_store)) -> dict:
    if "overview" in store.json:
        return store.json["overview"]
    t = store.latest_timestamp
    cur = store.levels_at(t)
    cur["ratio"] = cur["speed"] / cur["free_flow"]
    props = {f["properties"]["sensor_id"]: f["properties"] for f in store.json["geojson"]["features"]}
    loc = store.sensors.set_index("sensor_id")
    top = cur.dropna(subset=["ratio"]).nsmallest(10, "ratio").copy()
    top["latitude"] = top["sensor_id"].map(loc["latitude"])
    top["longitude"] = top["sensor_id"].map(loc["longitude"])
    top["share_heavy_severe_peak"] = top["sensor_id"].map(lambda s: props.get(s, {}).get("share_heavy_severe_peak"))
    net = store.speeds.loc[t - pd.Timedelta(hours=24): t].mean(axis=1).resample("15min").mean()
    typical = store.hist_table.groupby(["is_weekend", "slot"])["hist_avg"].mean()
    trend = [{"timestamp": ts.isoformat(), "speed": v,
              "typical": typical.get((int(ts.day_of_week >= 5), ts.hour * 12 + ts.minute // 5))}
             for ts, v in net.items()]
    fc = network_forecast(store, 30)
    hot = sorted(store.json["spatial"]["hotspots"], key=lambda r: r["rank"])[:10]
    an = store.frames["anomalies"]
    recent = an[an["severity"].isin(["medium", "high"])].sort_values("timestamp", ascending=False).head(10)
    out = clean({
        "dataset": store.dataset,
        "label": "Latest recorded conditions (historical dataset, not live)",
        "latest_timestamp": t.isoformat(),
        "n_sensors": int(store.speeds.shape[1]),
        "observed_sensors": int(cur["speed"].notna().sum()),
        "network_mean_speed": float(np.nanmean(cur["speed"])),
        "congestion_distribution": _dist(cur["level_code"]),
        "most_congested_now": records(top[["sensor_id", "speed", "free_flow", "ratio", "level", "latitude", "longitude", "share_heavy_severe_peak"]]),
        "chronic_hotspots": hot,
        "trend_24h": trend,
        "predicted_30min": {"model": "xgboost", "target_time": (t + pd.Timedelta(minutes=30)).isoformat(),
                            "distribution": _dist(fc["predicted_level_code"]),
                            "network_mean_speed": float(np.nanmean(fc["predicted_speed"]))},
        "recent_anomalies": records(recent[["timestamp", "sensor_id", "category", "severity", "direction", "mean_speed", "expected_speed"]]),
        "anomaly_counts": store.json["anomaly_summary"]["by_category"],
    })
    store.json["overview"] = out
    return out
