from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.api.deps import get_store, require_sensor
from backend.app.schemas.common import clean, local_naive, records
from backend.app.schemas.models import HorizonQ

router = APIRouter(prefix="/models", tags=["models"])


@router.get("/performance", summary="Test-set metrics, walk-forward validation, time-series sample, congestion classification")
def performance(store=Depends(get_store)) -> dict:
    m = store.json["metrics"]
    md = store.json["training_metadata"]
    return clean({
        "split": m.get("split"), "horizons": m.get("horizons"), "by_hour": m.get("by_hour"),
        "walk_forward": m.get("walk_forward"), "timeseries_sample": m.get("timeseries_sample"),
        "congestion_classification": store.json["congestion"].get("classification"),
        "probability_calibration": store.json["congestion"].get("probability_calibration"),
        "training": {k: md.get(k) for k in ("train_stride", "rows", "fit_seconds", "xgboost_best_iteration", "versions", "git_sha")},
        "evaluation_rows_note": "Rows with an observed target and an observation in the 30 minutes before the origin; identical for every model.",
    })


@router.get("/performance/predictions", summary="Actual vs predicted on the test period for one sensor, plus error distribution")
def predictions(sensor_id: str, horizon_minutes: HorizonQ = HorizonQ.m30, start: datetime | None = None,
                end: datetime | None = None, store=Depends(get_store)) -> dict:
    require_sensor(store, sensor_id)
    p = store.frames["test_predictions"]
    horizon_minutes = int(horizon_minutes)
    ph = p[p["horizon"] == horizon_minutes]
    if ph.empty:
        raise HTTPException(404, detail=f"no predictions for horizon {horizon_minutes}")
    s = ph[ph["sensor_id"] == sensor_id].sort_values("timestamp")
    model_cols = [c for c in ph.columns if c not in ("timestamp", "sensor_id", "horizon", "y_true")]
    if not s.empty:
        end_t = local_naive(end) if end else s["timestamp"].max()
        start_t = local_naive(start) if start else end_t - pd.Timedelta(days=2)
        s = s[(s["timestamp"] >= start_t) & (s["timestamp"] <= end_t)]
    s = s.assign(target_time=s["timestamp"] + pd.Timedelta(minutes=horizon_minutes))
    bins = np.arange(-30, 31, 2)
    hist = {}
    for mcol in model_cols:
        err = (ph[mcol] - ph["y_true"]).to_numpy()
        counts, _ = np.histogram(np.clip(err, -30, 30), bins=bins)
        hist[mcol] = counts.tolist()
    return clean({"sensor_id": sensor_id, "horizon_minutes": horizon_minutes, "models": model_cols,
                  "points": records(s.drop(columns=["horizon"])),
                  "error_histogram": {"bin_edges": bins.tolist(), "counts": hist,
                                      "note": "prediction - actual (mph), all sensors, test period; clipped to ±30"}})


@router.get("/explainability", summary="Global SHAP feature importance for the XGBoost model")
def explainability(horizon_minutes: HorizonQ = Query(HorizonQ.m30), store=Depends(get_store)) -> dict:
    e = store.json.get(f"explainability.{int(horizon_minutes)}")
    if e is None:
        raise HTTPException(404, detail="no explainability artifact for this horizon")
    return clean(e)
