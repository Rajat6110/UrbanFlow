"""Request/response models for the documented API."""
from __future__ import annotations

from datetime import datetime
from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr

Horizon = Literal[15, 30, 60]


class HorizonQ(IntEnum):
    """Forecast horizon in minutes (query parameter)."""

    m15 = 15
    m30 = 30
    m60 = 60


class Period(BaseModel):
    start: str
    end: str


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    dataset: str
    artifacts_loaded: bool
    missing_artifacts: list[str] = []
    data_period: Period | None = None
    latest_recorded: str | None = None
    models: list[str] = []


class ForecastRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "sensor_id": "717462", "horizon_minutes": 30, "as_of": "2012-06-20T17:00:00", "models": ["xgboost", "persistence"]}})

    sensor_id: StrictStr = Field(description="Sensor id as a string (e.g. '773869').")
    horizon_minutes: Horizon = Field(description="Forecast horizon: 15, 30 or 60 minutes.")
    as_of: datetime | None = Field(None, description="Forecast origin (naive local time, 5-min grid). Default: latest recorded.")
    models: list[str] | None = Field(None, description="Models to run. Default: all served models.")


class Contribution(BaseModel):
    feature: str
    label: str
    group: str
    value: float | None
    shap: float


class Explanation(BaseModel):
    base_value: float
    prediction: float
    contributions: list[Contribution]
    groups: list[dict]


class CongestionForecast(BaseModel):
    free_flow_speed: float
    predicted_level: str | None
    probabilities: dict[str, float]
    probability_method: str


class HistoryPoint(BaseModel):
    timestamp: str
    speed: float | None
    is_future: bool


class ForecastResponse(BaseModel):
    sensor_id: str
    horizon_minutes: int
    as_of: str
    target_time: str
    current_speed: float | None
    current_level: str | None
    current_reading_imputed: bool
    predictions: dict[str, float]
    primary_model: str
    actual: float | None = Field(description="Observed speed at target time, if recorded (historical backtest).")
    origin_split: Literal["train", "val", "test", "embargo"] | None = Field(
        None, description="Split of the forecast origin. Errors are out-of-sample only for 'test'.")
    congestion: CongestionForecast
    history: list[HistoryPoint]
    explanation: Explanation | None


class Anomaly(BaseModel):
    timestamp: str
    sensor_id: str
    mean_speed: float | None
    expected_speed: float | None
    z_mean: float | None
    z_min: float | None
    nbr_z_mean: float | None
    iforest_score: float | None
    lof_score: float | None
    methods_flagged: int
    fault_types: str
    direction: str
    category: Literal["traffic", "local", "sensor_fault"]
    severity: Literal["low", "medium", "high"]
    latitude: float | None = None
    longitude: float | None = None
