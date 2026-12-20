from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.api.deps import get_store, require_sensor
from backend.app.schemas.common import clean, local_naive, records
from ml.analytics.congestion import BANDS, LEVELS

router = APIRouter(prefix="/traffic", tags=["traffic"])
MAX_WINDOW = pd.Timedelta(days=14)


@router.get("/history", summary="Observed speeds for a sensor (or the network mean) over a time window")
def history(sensor_id: str | None = None, start: datetime | None = None, end: datetime | None = None,
            resample: Literal["5min", "15min", "1h"] = "5min", store=Depends(get_store)) -> dict:
    end_t = local_naive(end) if end else store.latest_timestamp
    start_t = local_naive(start) if start else end_t - pd.Timedelta(hours=24)
    if end_t <= start_t:
        raise HTTPException(422, detail="end must be after start")
    if end_t - start_t > MAX_WINDOW:
        raise HTTPException(422, detail="window longer than 14 days; use resample=1h with a shorter window or the analytics endpoint")
    if sensor_id is not None:
        require_sensor(store, sensor_id)
        s = store.speeds.loc[start_t:end_t, sensor_id]
        table = store.hist_table[store.hist_table["sensor_id"] == sensor_id]
    else:
        s = store.speeds.loc[start_t:end_t].mean(axis=1)
        table = store.hist_table.groupby(["is_weekend", "slot"], as_index=False)["hist_avg"].mean()
    typ = table.set_index(["is_weekend", "slot"])["hist_avg"]
    agg = pd.DataFrame({"speed": s.resample(resample).mean(), "coverage": s.notna().resample(resample).mean()})
    agg["typical"] = [typ.get((int(t.day_of_week >= 5), t.hour * 12 + t.minute // 5)) for t in agg.index]
    agg = agg.reset_index().rename(columns={"index": "timestamp"})
    return clean({"sensor_id": sensor_id, "start": start_t.isoformat(), "end": end_t.isoformat(), "resample": resample,
                  "typical_definition": "training-period mean for the same weekday/weekend 5-minute slot",
                  "points": records(agg.rename(columns={agg.columns[0]: "timestamp"}))})


@router.get("/analytics", summary="Precomputed EDA aggregates: hourly, day x hour, weekday/weekend, daily, rankings")
def analytics(store=Depends(get_store)) -> dict:
    j = store.json
    ss = pd.DataFrame(j.get("analytics.sensor_summary", []))
    return clean({
        "hourly_profile": j.get("analytics.hourly_profile"),
        "day_hour": j.get("analytics.day_hour"),
        "weekday_weekend": j.get("analytics.weekday_weekend"),
        "daily_series": j.get("analytics.daily_series"),
        "missingness_hourly": j.get("analytics.missingness_hourly"),
        "stats": j.get("analytics.eda_stats"),
        "sensor_ranking": records(ss.sort_values("peak_mean").head(25)) if len(ss) else [],
        "neighbour_correlation": j.get("analytics.neighbour_correlation"),
        "congestion_timeline": records(store.frames["congestion_timeline"].rename(columns={"index": "timestamp"})),
    })


@router.get("/congestion", summary="Congestion level of every sensor at a timestamp (default: latest recorded)")
def congestion(timestamp: datetime | None = None, store=Depends(get_store)) -> dict:
    t = local_naive(timestamp).floor("5min") if timestamp else store.latest_timestamp
    if t not in store.speeds.index:
        raise HTTPException(422, detail=f"timestamp outside data period {store.speeds.index[0]} - {store.speeds.index[-1]}")
    cur = store.levels_at(t).merge(store.sensors, on="sensor_id")
    cur["ratio"] = cur["speed"] / cur["free_flow"]
    counts = cur["level"].fillna("No data").value_counts().to_dict()
    return clean({
        "timestamp": t.isoformat(),
        "definition": {"levels": LEVELS, "ratio_lower_bounds": list(BANDS),
                       "note": "Project-defined: speed / sensor free-flow speed (85th percentile of training-period speeds). Not an official standard."},
        "counts": counts,
        "sensors": records(cur[["sensor_id", "latitude", "longitude", "speed", "free_flow", "ratio", "level", "level_code"]]),
    })


@router.get("/timespace", summary="Time-space diagram: speed / free-flow ratio per sensor (rows) and 15-min interval (columns)")
def timespace(end: datetime | None = None, hours: int = Query(24, ge=1, le=72), store=Depends(get_store)) -> dict:
    end_t = local_naive(end).floor("15min") if end else store.latest_timestamp.floor("15min")
    start_t = end_t - pd.Timedelta(hours=hours)
    order = store.corridor_order or list(store.speeds.columns)
    window = store.speeds.loc[start_t: end_t - pd.Timedelta(minutes=5), order]
    agg = window.resample("15min").mean().reindex(pd.date_range(start_t, end_t, freq="15min", inclusive="left"))
    ratio = (agg / store.free_flow.reindex(order)).T
    loc = store.sensors.set_index("sensor_id")
    return clean({
        "start": start_t.isoformat(), "end": end_t.isoformat(), "resample": "15min",
        "timestamps": [t.isoformat() for t in agg.index],
        "sensors": [{"sensor_id": s, "corridor_position": i, "latitude": loc.at[s, "latitude"], "longitude": loc.at[s, "longitude"]}
                    for i, s in enumerate(order)],
        "ratio": ratio.round(3).to_numpy().tolist(),
        "ordering": "Sensors ordered by driving-distance similarity (hierarchical clustering) so road neighbours sit together; approximates corridors.",
    })
