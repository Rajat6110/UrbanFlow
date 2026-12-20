"""On-request forecasts: build the feature row with the SAME code used for training, then predict."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml import config
from ml.analytics.congestion import LEVELS, class_probabilities, classify
from ml.explainability.shap_explain import FEATURE_GROUPS, explain_row
from ml.features.build import build_supervised
from ml.features.history import DAY_STEPS

HISTORY_WINDOW = pd.Timedelta(minutes=5 * (DAY_STEPS + 24 + config.IMPUTE_LIMIT_STEPS))


class InsufficientDataError(ValueError):
    pass


def _f(x) -> float | None:
    return None if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x) else float(x)


def feature_row(store, sensor_id: str, horizon_min: int, as_of: pd.Timestamp) -> pd.DataFrame:
    window = store.speeds.loc[as_of - HISTORY_WINDOW: as_of]
    X, _, meta = build_supervised(window, store.neighbours, store.sensors, config.HORIZONS[horizon_min],
                                  timestamps=[as_of], hist_avg=store.hist_table)
    return X[(meta["sensor_id"] == sensor_id).to_numpy()].reset_index(drop=True)


def forecast(store, sensor_id: str, horizon_min: int, as_of: pd.Timestamp | None, models: list[str] | None) -> dict:
    if not store.has_sensor(sensor_id):
        raise KeyError(sensor_id)
    if horizon_min not in config.HORIZONS:
        raise ValueError(f"horizon must be one of {list(config.HORIZONS)}")
    as_of = store.latest_timestamp if as_of is None else pd.Timestamp(as_of).floor("5min")
    if as_of not in store.speeds.index:
        raise LookupError(f"as_of {as_of} outside data period {store.speeds.index[0]} - {store.speeds.index[-1]}")
    available = sorted({m for (m, h) in store.models if h == horizon_min})
    models = models or available
    unknown = [m for m in models if (m, horizon_min) not in store.models]
    if unknown:
        raise KeyError(f"model(s) not available: {unknown}")

    x = feature_row(store, sensor_id, horizon_min, as_of)
    if pd.isna(x.loc[0, "lag_0"]):
        raise InsufficientDataError(
            f"no observation for sensor {sensor_id} in the 30 minutes up to {as_of} (sensor or network outage); "
            "a forecast would not be based on current conditions")
    meta = pd.DataFrame({"timestamp": [as_of], "sensor_id": [sensor_id]})
    preds = {m: float(store.models[(m, horizon_min)].predict(x, meta)[0]) for m in models}

    target = as_of + pd.Timedelta(minutes=horizon_min)
    actual = _f(store.speeds.at[target, sensor_id]) if target in store.speeds.index else None
    ff = float(store.free_flow[sensor_id])
    primary = "xgboost" if "xgboost" in preds else models[0]
    lv = int(classify(np.array([preds[primary]]), np.array([ff]))[0])
    probs = class_probabilities(np.array([preds[primary]]), np.array([ff]), store.residual_pools[horizon_min])[0]
    current = _f(store.speeds.at[as_of, sensor_id])
    cur_lv = int(classify(np.array([current if current is not None else np.nan]), np.array([ff]))[0])

    hist = store.speeds.loc[as_of - pd.Timedelta(hours=3): target, sensor_id]
    history = [{"timestamp": t.isoformat(), "speed": _f(v), "is_future": bool(t > as_of)} for t, v in hist.items()]

    explanation = None
    if ("xgboost", horizon_min) in store.models:
        e = explain_row(store.models[("xgboost", horizon_min)], x)
        groups: dict[str, float] = {}
        for c in e["contributions"]:
            groups[FEATURE_GROUPS[c["feature"]]] = groups.get(FEATURE_GROUPS[c["feature"]], 0.0) + c["shap"]
        e["groups"] = [{"group": g, "shap": v} for g, v in sorted(groups.items(), key=lambda kv: -abs(kv[1]))]
        e["contributions"] = e["contributions"][:10]
        explanation = e

    return {
        "sensor_id": sensor_id, "horizon_minutes": horizon_min, "as_of": as_of.isoformat(),
        "target_time": target.isoformat(), "current_speed": current,
        "current_level": LEVELS[cur_lv] if cur_lv >= 0 else None,
        "current_reading_imputed": current is None,
        "predictions": preds, "primary_model": primary, "actual": actual,
        # train/val origins were seen while fitting (or early stopping): their errors are in-sample
        "origin_split": store.split_of(as_of),
        "congestion": {"free_flow_speed": ff, "predicted_level": LEVELS[lv] if lv >= 0 else None,
                       "probabilities": {LEVELS[k]: float(probs[k]) for k in range(4)},
                       "probability_method": "empirical validation-error distribution for this predicted level"},
        "history": history, "explanation": explanation,
    }
