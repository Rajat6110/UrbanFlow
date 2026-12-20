"""Classical per-sensor time-series models on a documented sample of sensors.

* SARIMAX: ARMA errors around deterministic daily + weekly Fourier seasonality. A seasonal ARIMA with
  period 288 (one day of 5-minute steps) is not computationally practical, so seasonality enters as
  Fourier exogenous terms (dynamic harmonic regression). Parameters are fitted once on the last
  ``train_weeks`` of training data; at each forecast origin the Kalman filter has absorbed the
  observations up to the origin (no refit) and the forecast is dynamic from there.
* Prophet: additive daily/weekly seasonality + US holidays, fitted once on training data. Prophet
  does not condition on the most recent observations, so its forecast for t+h is the same whatever
  happened at t - an important limitation for 15-60 minute horizons that the comparison makes visible.

Both are scored on the same sensors and origins as XGBoost and persistence.
"""
from __future__ import annotations

import json
import logging
import warnings

import numpy as np
import pandas as pd

from ml import config
from ml.evaluation.metrics import evaluate

log = logging.getLogger(__name__)

DAY, WEEK = 288, 2016


def fourier(index: pd.DatetimeIndex, origin: pd.Timestamp, k_day: int = 4, k_week: int = 2) -> np.ndarray:
    t = ((index - origin) // pd.Timedelta(minutes=5)).to_numpy().astype(float)
    cols = []
    for period, k in ((DAY, k_day), (WEEK, k_week)):
        for j in range(1, k + 1):
            cols += [np.sin(2 * np.pi * j * t / period), np.cos(2 * np.pi * j * t / period)]
    return np.column_stack(cols)


def _origins(test: pd.Series, origin_every: int, max_h: int) -> list[int]:
    """Positions in the test series used as forecast origins: every ``origin_every`` steps, observed at t."""
    pos = np.arange(0, len(test) - max_h, origin_every)
    return [int(i) for i in pos if not np.isnan(test.iloc[i])]


def sarima_rolling_forecast(series_train: pd.Series, series_test: pd.Series, horizons_steps: dict[int, int],
                            origin_every: int = 12, order=(2, 0, 1), train_weeks: int = 4) -> pd.DataFrame:
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    fit_part = series_train.iloc[-train_weeks * WEEK:]
    t0 = fit_part.index[0]
    full = pd.concat([fit_part, series_test])
    exog_fit, exog_full = fourier(fit_part.index, t0), fourier(full.index, t0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = SARIMAX(fit_part.to_numpy(), exog=exog_fit, order=order, trend="c").fit(disp=False, maxiter=200)
        res_all = res.apply(full.to_numpy(), exog=exog_full)  # same parameters, filter over all data
    offset = len(fit_part)
    max_h = max(horizons_steps.values())
    rows = []
    for i in _origins(series_test, origin_every, max_h):
        a = offset + i
        pred = res_all.get_prediction(start=a + 1, end=a + max_h, dynamic=True).predicted_mean
        for h_min, h in horizons_steps.items():
            rows.append((series_test.index[i], h_min, series_test.iloc[i + h], float(pred[h - 1])))
    return pd.DataFrame(rows, columns=["origin", "horizon", "y_true", "y_pred"])


def prophet_rolling_forecast(series_train: pd.Series, series_test: pd.Series, horizons_steps: dict[int, int],
                             origin_every: int = 12) -> pd.DataFrame:
    logging.getLogger("prophet").setLevel(logging.WARNING)
    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
    from prophet import Prophet

    df = pd.DataFrame({"ds": series_train.index, "y": series_train.to_numpy()}).dropna()
    m = Prophet(daily_seasonality=True, weekly_seasonality=True, yearly_seasonality=False)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="The inplace keyword")
        m.add_country_holidays(country_name="US")
        m.fit(df)
        yhat = m.predict(pd.DataFrame({"ds": series_test.index})).set_index("ds")["yhat"]
    max_h = max(horizons_steps.values())
    rows = []
    for i in _origins(series_test, origin_every, max_h):
        for h_min, h in horizons_steps.items():
            rows.append((series_test.index[i], h_min, series_test.iloc[i + h], float(yhat.iloc[i + h])))
    return pd.DataFrame(rows, columns=["origin", "horizon", "y_true", "y_pred"])


def select_sample_sensors(speeds: pd.DataFrame, test_start: pd.Timestamp, n: int = 8) -> list[str]:
    """Sensors with < 10% missing in test, spread evenly from slowest to fastest mean speed (train)."""
    test_missing = speeds[speeds.index >= test_start].isna().mean()
    eligible = test_missing[test_missing < 0.10].index
    mean_speed = speeds.loc[speeds.index < test_start, eligible].mean().sort_values()
    pos = np.unique(np.round(np.linspace(0, len(mean_speed) - 1, n)).astype(int))
    return list(mean_speed.index[pos])


def run(dataset: str, n_sensors: int = 8, origin_every: int = 12) -> dict:
    from ml.training.train import prepare

    prep = prepare(dataset)
    out = config.artifacts_dir(dataset)
    sp = prep.split
    sensors = select_sample_sensors(prep.speeds, sp.test_start, n_sensors)
    train = prep.speeds[prep.speeds.index <= sp.train_end]
    test = prep.speeds[prep.speeds.index >= sp.test_start]
    frames = []
    for s in sensors:
        for name, fn in (("sarima", sarima_rolling_forecast), ("prophet", prophet_rolling_forecast)):
            df = fn(train[s], test[s], config.HORIZONS, origin_every=origin_every)
            frames.append(df.assign(sensor_id=s, model=name))
        log.info("time-series models done for sensor %s", s)
    ts = pd.concat(frames, ignore_index=True).rename(columns={"origin": "timestamp"})
    wide = ts.pivot_table(index=["timestamp", "sensor_id", "horizon"], columns="model", values="y_pred").reset_index()
    ml = pd.read_parquet(out / "test_predictions.parquet")
    ml = ml[ml["sensor_id"].isin(sensors)]
    merged = wide.merge(ml, on=["timestamp", "sensor_id", "horizon"], how="inner").dropna(subset=["y_true", "sarima", "prophet"])
    merged.to_parquet(out / "timeseries_sample_predictions.parquet", index=False)
    model_cols = ["sarima", "prophet"] + [c for c in ("persistence", "historical_average", "linear", "xgboost") if c in merged]
    result = {"sensors": sensors, "origin_every_steps": origin_every, "horizons": {}}
    for h in config.HORIZONS:
        sub = merged[merged["horizon"] == h]
        result["horizons"][str(h)] = {m: evaluate(sub["y_true"].to_numpy(), sub[m].to_numpy()) for m in model_cols}
    metrics_path = out / "metrics.json"
    metrics = json.loads(metrics_path.read_text())
    metrics["timeseries_sample"] = result
    metrics_path.write_text(json.dumps(metrics, indent=1))
    return result
