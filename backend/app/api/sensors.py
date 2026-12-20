from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends

from backend.app.api.deps import get_store, require_sensor
from backend.app.schemas.common import clean, records

router = APIRouter(tags=["sensors"])


@router.get("/sensors", summary="All sensors with location, summary statistics and latest recorded speed")
def list_sensors(store=Depends(get_store)) -> list[dict]:
    cur = store.levels_at(store.latest_timestamp).set_index("sensor_id")
    out = []
    for f in store.json["geojson"]["features"]:
        p = dict(f["properties"])
        lon, lat = f["geometry"]["coordinates"]
        s = p["sensor_id"]
        p.update(latitude=lat, longitude=lon, latest_speed=cur.at[s, "speed"], latest_level=cur.at[s, "level"],
                 latest_timestamp=store.latest_timestamp.isoformat())
        out.append(p)
    return clean(out)


@router.get("/sensors/{sensor_id}", summary="One sensor: profile, neighbours, model accuracy, anomalies")
def sensor_detail(sensor_id: str, store=Depends(get_store)) -> dict:
    require_sensor(store, sensor_id)
    props = next(f for f in store.json["geojson"]["features"] if f["properties"]["sensor_id"] == sensor_id)
    s = store.speeds[sensor_id]
    prof = pd.DataFrame({"hour": s.index.hour, "weekend": s.index.day_of_week >= 5, "v": s.to_numpy()})
    hourly = prof.pivot_table(index="hour", columns="weekend", values="v", aggfunc="mean").rename(
        columns={False: "weekday", True: "weekend"}).reset_index()
    cur = store.levels_at(store.latest_timestamp).set_index("sensor_id")
    loc = store.sensors.set_index("sensor_id")
    nbrs = [{"sensor_id": n, "latitude": loc.at[n, "latitude"], "longitude": loc.at[n, "longitude"],
             "latest_speed": cur.at[n, "speed"], "latest_level": cur.at[n, "level"]} for n in store.neighbours.get(sensor_id, [])]
    psm = store.frames["per_sensor_metrics"]
    an = store.frames["anomalies"]
    an_s = an[an["sensor_id"] == sensor_id]
    return clean({
        "sensor_id": sensor_id,
        "latitude": props["geometry"]["coordinates"][1], "longitude": props["geometry"]["coordinates"][0],
        "properties": props["properties"],
        "latest": {"timestamp": store.latest_timestamp.isoformat(), "speed": cur.at[sensor_id, "speed"],
                   "level": cur.at[sensor_id, "level"]},
        "hourly_profile": records(hourly),
        "neighbours": nbrs,
        "model_metrics": records(psm[psm["sensor_id"] == sensor_id]),
        "anomalies": {"total": int(len(an_s)), "by_category": an_s["category"].value_counts().to_dict()},
        "note": "Sensor-level observations from a single loop detector; not road-segment averages.",
    })
