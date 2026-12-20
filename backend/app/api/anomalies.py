from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query

from backend.app.api.deps import get_store, require_sensor
from backend.app.schemas.common import clean, records

router = APIRouter(prefix="/anomalies", tags=["anomalies"])


@router.get("", summary="Detected anomaly events (sensor-hours), newest first")
def list_anomalies(sensor_id: str | None = None, category: Literal["traffic", "local", "sensor_fault"] | None = None,
                   severity: Literal["low", "medium", "high"] | None = None, start: datetime | None = None,
                   end: datetime | None = None, limit: int = Query(100, ge=1, le=500), store=Depends(get_store)) -> dict:
    df = store.frames["anomalies"]
    if sensor_id is not None:
        require_sensor(store, sensor_id)
        df = df[df["sensor_id"] == sensor_id]
    if category:
        df = df[df["category"] == category]
    if severity:
        df = df[df["severity"] == severity]
    if start:
        df = df[df["timestamp"] >= pd.Timestamp(start)]
    if end:
        df = df[df["timestamp"] <= pd.Timestamp(end)]
    total = len(df)
    df = df.sort_values(["timestamp", "methods_flagged"], ascending=[False, False]).head(limit)
    df = df.merge(store.sensors, on="sensor_id", how="left")
    return {"total": total, "returned": len(df), "items": records(df)}


@router.get("/summary", summary="Anomaly counts by category, severity, day and sensor")
def summary(store=Depends(get_store)) -> dict:
    df = store.frames["anomalies"]
    s = {k: v for k, v in store.json["anomaly_summary"].items() if k not in ("method", "dropout_pct_by_sensor_excluding_outages")}
    daily = df.assign(date=df["timestamp"].dt.floor("D")).groupby(["date", "category"]).size().unstack(fill_value=0)
    top = (df[df["category"] != "sensor_fault"].groupby("sensor_id").agg(
        events=("timestamp", "size"), high=("severity", lambda x: int((x == "high").sum())),
        mean_z=("z_mean", "mean")).sort_values("events", ascending=False).head(15).reset_index())
    top = top.merge(store.sensors, on="sensor_id", how="left")
    by_hour = df.groupby([df["timestamp"].dt.hour, "category"]).size().unstack(fill_value=0)
    return clean({**s, "method": store.json["anomaly_summary"].get("method"),
                  "daily": records(daily.reset_index()), "top_sensors": records(top),
                  "by_hour": records(by_hour.reset_index().rename(columns={"timestamp": "hour"})),
                  "dropout_pct_by_sensor": store.json["anomaly_summary"].get("dropout_pct_by_sensor_excluding_outages")})
