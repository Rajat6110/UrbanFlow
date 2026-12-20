from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.api.deps import get_store, require_sensor
from backend.app.schemas.common import clean
from backend.app.schemas.models import ForecastRequest, ForecastResponse, HorizonQ
from backend.app.services import forecast as svc

router = APIRouter(prefix="/forecast", tags=["forecast"])


def _run(store, sensor_id, horizon, as_of, models) -> dict:
    require_sensor(store, sensor_id)
    try:
        return clean(svc.forecast(store, sensor_id, horizon, pd.Timestamp(as_of) if as_of else None, models))
    except svc.InsufficientDataError as e:
        raise HTTPException(422, detail=str(e)) from e
    except LookupError as e:
        if isinstance(e, KeyError):
            raise HTTPException(404, detail=str(e.args[0])) from e
        raise HTTPException(422, detail=str(e)) from e


@router.post("", response_model=ForecastResponse, summary="Forecast speed and congestion for a sensor")
def forecast_post(req: ForecastRequest, store=Depends(get_store)) -> dict:
    return _run(store, req.sensor_id, req.horizon_minutes, req.as_of, req.models)


@router.get("/{sensor_id}", response_model=ForecastResponse, summary="Forecast from the latest recorded timestamp")
def forecast_get(sensor_id: str, horizon_minutes: HorizonQ = Query(HorizonQ.m30), store=Depends(get_store)) -> dict:
    return _run(store, sensor_id, int(horizon_minutes), None, None)
