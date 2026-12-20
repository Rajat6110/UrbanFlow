# UrbanFlow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build UrbanFlow — a reproducible traffic-speed forecasting, congestion, anomaly and spatial analytics pipeline on METR-LA, served by FastAPI and explored in a React dashboard.

**Architecture:** An installable Python package `ml/` holds all data science code (ingestion → cleaning → features → models → analytics) and is driven by `scripts/run_pipeline.py`, which writes processed data to `data/processed/<dataset>/` and models, metrics and precomputed analytics to `artifacts/<dataset>/`. `backend/app` (FastAPI) loads those once at startup and reuses `ml.features` at request time so training and serving build features with the same code. `frontend/` (React/Vite) consumes only the API.

**Tech Stack:** Python 3.13, pandas, numpy, pyarrow, PyTables, scikit-learn, xgboost, statsmodels, prophet, shap, matplotlib/seaborn, nbformat/nbclient; FastAPI, Pydantic v2, uvicorn; React 18 + TypeScript + Vite + Tailwind + Recharts + React Leaflet + React Router; pytest, vitest + Testing Library; Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-20-urbanflow-design.md` (approved), which points to the master project instruction from the session start.

## Global Constraints

- Signal is **speed in mph** only. Never label anything volume, flow count, weather or road-level traffic.
- Raw value `0` = missing reading. Convert to NaN at ingestion; never treat as stopped traffic.
- Sampling interval 5 min. Horizons: `{15: 3, 30: 6, 60: 12}` minutes → steps.
- Splits are chronological 70 / 10 / 20 by timestamp, with a 12-step embargo after train and after val. No random splits anywhere.
- Anything fitted (imputation means, scalers, historical-average tables, free-flow speeds, anomaly reference profiles, residual distributions) is fitted on **train** only (val only where named: early stopping, residual calibration).
- Imputation only looks backwards (forward-fill, `limit=6`). Targets are never imputed; rows with NaN targets are dropped from training and evaluation.
- Timestamps are naive local Los Angeles time (as delivered). Do not localize.
- No metric, threshold or number appears in docs/UI unless produced by a pipeline run; docs quote the run's `artifacts/<dataset>/metrics.json`.
- Dashboard copy: "Latest recorded conditions (27 Jun 2012)", never "live". Sensor values labelled "sensor-level".
- Congestion bands are labelled "project-defined", never "official".
- Raw data, processed data and artifacts are git-ignored. No secrets in repo; config via env vars listed in `.env.example`.
- Dataset files: Google Drive IDs `metr-la.h5` = `1pAGRfzMx6K9WWsfDcD1NMbIif0T0saFC` (sha256 `64784b76d6fb8ec9bff4b6decafb354da2bb37840468fdccee5044e511277c05`), `pems-bay.h5` = `1wD-mHlqAb2mtHOe_68fZvDh1LpDegMMq` (sha256 `65d69fb0a2323dba9867179eb7af47c8b814186bc459ff0a4937d21614153c8f`). Sensor graph CSVs from `https://raw.githubusercontent.com/liyaguang/DCRNN/master/data/sensor_graph/`: `graph_sensor_locations.csv` (header `index,sensor_id,latitude,longitude`), `distances_la_2012.csv` (`from,to,cost`, metres), `graph_sensor_locations_bay.csv` (no header: `sensor_id,latitude,longitude`), `distances_bay_2017.csv`.
- HDF layout: METR-LA group `/df`, column ids `|S6` bytes; PeMS-BAY group `/speed`, column ids int64. Both: `axis0` = sensor ids, `axis1` = int64 ns timestamps, `block0_values` = float64 `(T, N)`.
- Python package code runs with the repo venv `.venv` (`python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`).

## Review Focus

1. **Forecast requested at a timestamp inside an outage** (all inputs NaN): API returns 422 with a message naming the missing inputs, not 500 and not a NaN prediction. → test `test_forecast_during_outage_returns_422` in Task 15.
2. **NaN / inf leaking into JSON** from pandas aggregates: every endpoint returns valid JSON with `null`. → test `test_no_nan_in_any_endpoint` in Task 15.
3. **Forecast whose target lies beyond the end of the data** (as_of = last timestamp): prediction returned with `actual: null`. → test `test_forecast_at_dataset_end_has_null_actual` in Task 15.
4. **Numeric-looking sensor ids** ("773869") and unknown ids: path param treated as string; unknown → 404. → test `test_unknown_sensor_404` in Task 15.
5. **Near-zero true speeds blowing up MAPE**: masked MAPE excludes `y_true < 5` mph and reports the excluded fraction. → test `test_masked_mape_excludes_low_speeds` in Task 6.

---

## File Structure

```
pyproject.toml                 # package `ml` + deps (extras: dev, ts)
ml/
  config.py                    # paths, DatasetSpec registry, HORIZONS, SPLIT constants
  preprocessing/ingest.py      # download + checksum, legacy HDF reader, sensor metadata
  preprocessing/clean.py       # missing handling, regularize, quality report, impute
  eda/aggregates.py            # pure aggregation functions (used by EDA + API artifacts)
  eda/report.py                # figures + analytics JSON
  features/temporal.py         # calendar features
  features/history.py          # lags, rolling, change rate
  features/spatial.py          # road-graph neighbours, neighbour features
  features/build.py            # build_supervised()
  features/splits.py           # chronological_split, walk_forward_folds
  evaluation/metrics.py
  training/base.py             # Forecaster protocol
  training/baselines.py
  training/ml_models.py
  training/timeseries_models.py
  training/train.py            # CLI orchestration + artifact writing
  analytics/congestion.py
  analytics/spatial.py
  anomaly_detection/detect.py
  explainability/shap_explain.py
scripts/download_data.py, scripts/run_pipeline.py, scripts/make_notebooks.py, scripts/screenshots.mjs
tests/                         # pytest for ml/ (synthetic fixtures in tests/conftest.py)
notebooks/01..05_*.ipynb       # generated + executed by scripts/make_notebooks.py
backend/app/{main.py, core/config.py, services/store.py, services/forecast.py, schemas/*.py, api/*.py}
backend/tests/
frontend/src/{layouts,pages,components,hooks,services,types}
docs/{data_card.md, eda_report.md, methodology.md, figures/, screenshots/}
Dockerfile, frontend/Dockerfile, docker-compose.yml, .env.example, .gitignore, README.md
```

Shared test fixture (Task 1, `tests/conftest.py`): `synthetic_speeds(n_sensors=6, days=21, seed=0) -> pd.DataFrame` — 5-min DatetimeIndex from `2012-03-01`, columns `"s0".."s5"`, values = 62 + daily dip of 25 mph at 07–09 & 16–18 on weekdays + N(0,2) noise, clipped to [3, 70]; plus `synthetic_sensors()` with lat/lon on a line and a chain distance table `s0→s1→…→s5` at 1000 m spacing.

---

## Phase 1 — Data acquisition

### Task 1: Scaffold, dataset registry, ingestion

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `ml/__init__.py`, `ml/config.py`, `ml/preprocessing/ingest.py`, `scripts/download_data.py`, `tests/conftest.py`, `docs/data_card.md`
- Test: `tests/test_ingest.py`

**Interfaces:**
- Produces:
  - `ml.config.DatasetSpec(name, h5_file, h5_group, gdrive_id, sha256, locations_file, locations_has_header, distances_file)`; `DATASETS: dict[str, DatasetSpec]` with keys `"metr-la"`, `"pems-bay"`.
  - `ml.config.RAW_DIR`, `PROCESSED_DIR`, `ARTIFACTS_DIR` (Paths, overridable by env `URBANFLOW_DATA_DIR`, `URBANFLOW_ARTIFACTS_DIR`); `HORIZONS = {15: 3, 30: 6, 60: 12}`; `FREQ = "5min"`.
  - `ingest.read_legacy_hdf(path: Path, group: str) -> pd.DataFrame` — DatetimeIndex named `timestamp`, `str` columns (sensor ids), float32 values; raw zeros preserved.
  - `ingest.load_sensor_locations(spec) -> pd.DataFrame[sensor_id:str, latitude, longitude]`
  - `ingest.load_distances(spec) -> pd.DataFrame[from:str, to:str, cost:float]`
  - `ingest.verify_checksum(path, sha256) -> None` raising `ChecksumError`.
  - `ingest.download_dataset(name: str, force=False) -> Path` (gdown for h5, urllib for CSVs).

- [ ] **Step 1: Write failing tests** — `test_read_legacy_hdf_bytes_ids` (write a `/df` group with PyTables using `|S6` ids and ns-int timestamps; assert index dtype datetime64, columns `["773869","767541"]`, a stored `0.0` still `0.0`), `test_read_legacy_hdf_int_ids` (same with `/speed` + int64 ids), `test_verify_checksum_mismatch_raises`, `test_locations_with_and_without_header` (both CSV shapes → same columns, `sensor_id` dtype str).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_ingest.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** the interfaces above. Read nodes with `tables.open_file`; decode bytes ids; `pd.to_datetime(axis1)`.
- [ ] **Step 4: Run tests** → PASS. Then run `.venv/bin/python scripts/download_data.py --dataset metr-la` and `--dataset pems-bay` → files in `data/raw/<name>/`, checksums verified.
- [ ] **Step 5: Write `docs/data_card.md`** from a real read: shape, period, interval, units, sensor-id format, zero/missing share, all-zero timestamps, licence, provenance, what is *not* in the data.
- [ ] **Step 6: Commit** `Phase 1: dataset registry, legacy HDF ingestion, data card`.

## Phase 2 — Data engineering and EDA

### Task 2: Cleaning pipeline

**Files:** Create `ml/preprocessing/clean.py`, `ml/preprocessing/pipeline.py`; Test `tests/test_clean.py`

**Interfaces:**
- Consumes: `read_legacy_hdf`, `load_sensor_locations`, `DATASETS`.
- Produces:
  - `zeros_to_nan(df) -> df`
  - `regularize(df, freq="5min") -> df` — sort, drop duplicate timestamps (keep first), reindex to full grid.
  - `outage_mask(df, min_fraction=0.9) -> pd.Series[bool]` — timestamps where ≥ 90 % of sensors missing.
  - `impute_past_only(df, limit=6) -> df` — per-sensor `ffill(limit)`.
  - `quality_report(raw, clean) -> dict` — keys: `n_timestamps, n_sensors, start, end, duplicate_timestamps, inserted_timestamps, missing_pct_overall, missing_pct_by_sensor{}, outage_timestamps, longest_gap_steps_by_sensor{}, stuck_runs_by_sensor{}` (stuck = ≥ 24 identical consecutive non-NaN values below 69 mph).
  - `pipeline.process_dataset(name) -> Path` writing `data/processed/<name>/speed.parquet` (wide, NaN-missing, float32), `sensors.parquet`, `quality.json`.
- [ ] **Step 1: Tests** — `test_zeros_become_nan`, `test_regularize_drops_duplicates_and_fills_grid` (dup timestamp kept first; missing 5-min slot inserted as NaN), `test_impute_uses_only_past` (series `[50, nan, nan, 60]` with limit 6 → `[50,50,50,60]`; value 60 never appears before index 3), `test_impute_respects_limit` (gap of 8 → last 2 stay NaN), `test_outage_mask`, `test_stuck_run_counted`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS; run `process_dataset("metr-la")` and inspect `quality.json`.
- [ ] **Step 5: Commit** `Phase 2: cleaning pipeline and data quality report`.

### Task 3: EDA aggregates, figures, report, notebooks 01–02

**Files:** Create `ml/eda/aggregates.py`, `ml/eda/report.py`, `scripts/make_notebooks.py`, `notebooks/01_data_exploration.ipynb`, `notebooks/02_eda.ipynb`, `docs/eda_report.md`, `docs/figures/*.png`; Test `tests/test_eda.py`

**Interfaces:**
- Produces (all take the wide NaN speed frame; return tidy frames):
  - `hourly_profile(speeds) -> DataFrame[hour, mean, p10, p90]` (network-wide)
  - `day_hour_matrix(speeds) -> DataFrame` (index dayofweek 0–6, columns hour 0–23, mean speed)
  - `weekday_weekend_profile(speeds) -> DataFrame[time_of_day(str HH:MM), weekday, weekend]`
  - `sensor_summary(speeds, sensors) -> DataFrame[sensor_id, mean, std, p05, missing_pct, peak_mean, offpeak_mean, latitude, longitude]`
  - `daily_series(speeds) -> DataFrame[date, mean, min_hourly]`
  - `neighbour_correlation(speeds, distances, k=5) -> DataFrame[from, to, distance_m, corr]` (Pearson of 5-min differences over train period)
  - `report.write_eda(name)` → PNGs in `docs/figures/` and `artifacts/<name>/analytics/*.json` (one file per aggregate) consumed by the API.
- [ ] **Step 1: Tests** — `test_hourly_profile_shape_and_means` (24 rows; synthetic peak hours lower than 03:00), `test_weekday_weekend_split` (Saturday rows land in weekend column), `test_day_hour_matrix_shape` (7×24), `test_neighbour_correlation_ignores_nan`.
- [ ] **Step 2–4:** FAIL → implement → PASS; run `write_eda("metr-la")`.
- [ ] **Step 5:** Generate and execute notebooks 01, 02 with `scripts/make_notebooks.py` (nbformat cells calling `ml` functions; nbclient execute; outputs saved).
- [ ] **Step 6:** Write `docs/eda_report.md` from the actual outputs: the ten investigations in the master spec, each with figure, finding, and practical implication.
- [ ] **Step 7: Commit** `Phase 2: EDA aggregates, figures, report and notebooks`.

## Phase 3 — Features and splits

### Task 4: Feature engineering

**Files:** Create `ml/features/{temporal,history,spatial,build}.py`; Test `tests/test_features.py`

**Interfaces:**
- `temporal.calendar_features(index: DatetimeIndex) -> DataFrame[hour, minute_of_day, dow, is_weekend, month, is_peak, is_holiday, tod_sin, tod_cos]` — `is_peak` = weekday and hour in 7–9 or 16–18; `is_holiday` from `USFederalHolidayCalendar`.
- `spatial.nearest_neighbours(distances, sensor_ids, k=3) -> dict[str, list[str]]` — by road-network cost, excluding self, considering both directions (min of `from→to` and `to→from`).
- `history.history_features(speeds_imputed) -> dict[str, DataFrame]` wide frames: `lag_0` (current), `lag_1, lag_3, lag_6, lag_12`, `roll_mean_3/6/12`, `roll_std_6/12`, `diff_1`, `diff_3`, `pct_change_3`. Rolling windows end at t (inclusive), never after.
- `build.FEATURE_COLUMNS: list[str]` (fixed order, written to `feature_config.json`).
- `build.build_supervised(speeds, neighbours, sensor_meta, horizon_steps, timestamps=None, hist_avg: DataFrame | None = None) -> tuple[DataFrame X, Series y, DataFrame meta[timestamp, sensor_id]]` — long format, one row per (t, sensor); y = raw (non-imputed) speed at t+h; rows with NaN y kept when `timestamps` given (serving) and dropped otherwise; extra columns `nbr_mean_lag_0`, `nbr_mean_diff_3`, `nbr_gap` (own − neighbour mean), `sensor_code` (int, ordered by sensor list), `latitude`, `longitude`, `hist_avg` (lookup of Task 7's `historical_average_table` at the target time; column NaN when `hist_avg is None`). Inputs use `impute_past_only` output; `lag_0` NaN-ness preserved as `lag_0_missing` flag.
- [ ] **Step 1: Tests** — `test_no_future_leakage` (build X; set all speeds after t0 to 999; rebuild; X rows with timestamp ≤ t0 identical), `test_target_is_value_at_t_plus_h` (y at (t, s) == speeds.loc[t+h, s]), `test_rolling_window_ends_at_t`, `test_neighbours_exclude_self_and_use_road_cost`, `test_calendar_memorial_day_2012` (`2012-05-28` is_holiday True), `test_peak_flag_weekday_only`.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `Phase 3: leakage-safe feature engineering`.

### Task 5: Chronological splits + notebook 03

**Files:** Create `ml/features/splits.py`, `notebooks/03_feature_engineering.ipynb`; Test `tests/test_splits.py`

**Interfaces:**
- `Split(train_end, val_start, val_end, test_start)` (Timestamps, inclusive ends).
- `chronological_split(index, train=0.7, val=0.1, embargo_steps=12) -> Split`
- `walk_forward_folds(index_until, n_folds=3, val_days=7, embargo_steps=12) -> list[tuple[Timestamp train_end, Timestamp val_start, Timestamp val_end]]` — expanding window ending at `index_until`.
- `assign(meta_timestamps, split) -> Series["train"|"val"|"test"|"embargo"]`
- [ ] **Step 1: Tests** — `test_split_order_and_ratios` (on 34272-step index: train ≈ 70 %, test ≈ 20 % ± 1 step×embargo), `test_embargo_gap_at_least_horizon` (`val_start - train_end >= 13 * 5min`), `test_folds_are_expanding_and_disjoint_from_test`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Generate notebook 03 (feature table preview, split timeline plot, leakage check demo).
- [ ] **Step 5: Commit** `Phase 3: chronological splits with embargo`.

## Phase 4 — Forecasting models

### Task 6: Metrics

**Files:** Create `ml/evaluation/metrics.py`; Test `tests/test_metrics.py`

**Interfaces:** `mae, rmse, r2(y, p) -> float`; `masked_mape(y, p, min_true=5.0) -> tuple[float pct, float excluded_fraction]`; `smape(y, p) -> float` (pct); `evaluate(y, p) -> dict[mae, rmse, mape, mape_excluded_frac, smape, r2, n]`. All drop pairs with NaN.
- [ ] **Step 1: Tests** — `test_mae_rmse_hand_values` (`y=[50,60], p=[40,60]` → MAE 5, RMSE √50), `test_masked_mape_excludes_low_speeds` (`y=[2,50], p=[20,40]` → MAPE 20.0, excluded 0.5), `test_metrics_ignore_nan`.
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** `Phase 4: evaluation metrics`.

### Task 7: Baselines

**Files:** Create `ml/training/base.py`, `ml/training/baselines.py`; Test `tests/test_baselines.py`

**Interfaces:**
- `base.Forecaster` Protocol: `name: str`, `fit(X: DataFrame, y: Series, meta: DataFrame) -> Self`, `predict(X, meta) -> np.ndarray`.
- `PersistenceForecaster` (predicts `lag_0`), `MovingAverageForecaster(window=12)` (uses `roll_mean_12`), `HistoricalAverageForecaster` (mean of y by sensor × is_weekend × minute-of-day slot of the **target** time, fitted on train; fallback to sensor mean).
- `baselines.historical_average_table(speeds_train) -> DataFrame` reused by `build_supervised(hist_avg=...)`.
- [ ] **Step 1: Tests** — `test_persistence_returns_lag0`, `test_historical_average_uses_target_slot` (horizon 12 at 08:00 uses the 09:00 slot), `test_historical_average_fit_ignores_val_test` (changing post-train data does not change table).
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** `Phase 4: baseline forecasters`.

### Task 8: ML models, training CLI, artifacts, notebooks 04–05

**Files:** Create `ml/training/ml_models.py`, `ml/training/train.py`, `scripts/run_pipeline.py`, notebooks 04, 05; Test `tests/test_training.py`

**Interfaces:**
- `LinearForecaster` (sklearn Pipeline: SimpleImputer(median) → StandardScaler → LinearRegression, fitted on train), `RandomForestForecaster(n_estimators=100, max_depth=18, min_samples_leaf=20, max_samples=0.3, n_jobs=-1, random_state=42)`, `XGBoostForecaster(n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8, colsample_bytree=0.8, tree_method="hist", early_stopping_rounds=50, random_state=42)` — `fit(..., X_val, y_val)` for early stopping.
- Training rows: train-period rows with stride `train_stride=3` timestamps (every 15 min) to bound RF/XGB cost; documented in metadata. Validation/test evaluated on **all** rows.
- `train.run(dataset: str, models: list[str], horizons: list[int], train_stride=3) -> dict` writes to `artifacts/<dataset>/`:
  - `models/<model>_h<minutes>.joblib` (XGB also `.json`), `feature_config.json` (FEATURE_COLUMNS, neighbours, sensor order, horizons, stride),
  - `metrics.json` — `{horizon: {model: {split: evaluate(...)}}}` + `walk_forward` (XGB, Linear, Persistence on 3 folds),
  - `per_sensor_metrics.parquet`, `test_predictions.parquet` (timestamp, sensor_id, horizon, y_true, one float32 column per model),
  - `training_metadata.json` (git sha, package versions, row counts, split boundaries, durations, seeds).
- `scripts/run_pipeline.py --dataset metr-la [--steps ingest,clean,eda,train,ts,congestion,anomaly,spatial,shap]`.
- [ ] **Step 1: Tests** — `test_run_writes_all_artifacts` (synthetic 21-day data, horizons [15], models [persistence, linear, xgboost] → files exist, metrics keys present, values finite), `test_xgboost_beats_nothing_hardcoded` (predictions vary with input: shuffling `lag_0` changes predictions), `test_training_is_deterministic` (two runs → equal predictions).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Real run** `scripts/run_pipeline.py --dataset metr-la --steps train`; record wall time; read `metrics.json`. If a complex model does not beat the best baseline at a horizon, say so in docs.
- [ ] **Step 6:** Generate notebooks 04 (experiments, walk-forward results) and 05 (test evaluation tables, error by hour/sensor, residual distribution).
- [ ] **Step 7: Commit** `Phase 4: ML forecasters, training pipeline, evaluation`.

### Task 9: SARIMA and Prophet on a sensor sample

**Files:** Create `ml/training/timeseries_models.py`; Test `tests/test_timeseries_models.py`

**Interfaces:**
- `select_sample_sensors(per_sensor_metrics, speeds, n=8, seed=42) -> list[str]` — stratified across missing-rate and congestion quantiles, sensors with < 10 % missing in test.
- `sarima_rolling_forecast(series_train, series_test, horizons_steps, origin_every=12, order=(2,0,1), fourier_k=4) -> DataFrame[origin, horizon, y_true, y_pred]` — SARIMAX with daily Fourier exog (period 288) fitted on last 4 train weeks; at each origin apply `results.append/extend` with observed data up to origin (no refit) then forecast.
- `prophet_rolling_forecast(...)` same signature; Prophet fitted once on train (daily + weekly seasonality, US holidays), forecasts at origin timestamps.
- Results merged into `metrics.json["timeseries_sample"]` with XGBoost and persistence scored on **the same sensors and origins**.
- [ ] **Step 1: Tests** — `test_sarima_tracks_sinusoid` (synthetic daily sine + noise: MAE < MAE of mean predictor), `test_rolling_forecast_uses_only_data_up_to_origin` (corrupting data after origin leaves that origin's forecast unchanged).
- [ ] **Step 2–4:** FAIL → implement → PASS. If `prophet` fails to install on Python 3.13, record the reason in docs and skip Prophet only.
- [ ] **Step 5: Real run** (`--steps ts`). **Step 6: Commit** `Phase 4: SARIMA/Prophet rolling-origin comparison`.

> Optional LSTM/GRU: decided after Task 8 results; not part of this plan unless you ask.

## Phase 5 — Advanced analytics

### Task 10: Congestion classification

**Files:** Create `ml/analytics/congestion.py`; Test `tests/test_congestion.py`

**Interfaces:**
- `LEVELS = ["Free flow", "Moderate", "Heavy", "Severe"]`; `BANDS = (0.85, 0.65, 0.45)` on ratio = speed / free-flow (ratio ≥ 0.85 free flow; ≥ 0.65 moderate; ≥ 0.45 heavy; else severe). Project-defined.
- `free_flow_speeds(speeds_train) -> Series` — per-sensor 85th percentile of daytime-off-peak-and-night train speeds (all train non-NaN).
- `classify(speed, free_flow) -> array[int]` (NaN → -1).
- `class_probabilities(pred, free_flow, residuals: np.ndarray) -> ndarray[n, 4]` — empirical: P(level) = share of `pred + r` (r over validation residuals for that horizon) falling in each band.
- `evaluate_classification(test_predictions, free_flow) -> dict` (accuracy, macro-F1, confusion matrix per horizon for XGBoost and persistence) → `artifacts/<d>/congestion.json`; also `congestion_timeline.parquet` (per timestamp level shares) and `residuals.npz`.
- [ ] **Step 1: Tests** — `test_band_edges` (ratios 0.85→0, 0.849→1, 0.45→2, 0.449→3), `test_probabilities_sum_to_one`, `test_zero_residuals_gives_point_class`.
- [ ] **Step 2–4:** FAIL → implement → PASS → real run. **Step 5: Commit** `Phase 5: congestion classification`.

### Task 11: Anomaly detection

**Files:** Create `ml/anomaly_detection/detect.py`; Test `tests/test_anomaly.py`

**Interfaces:**
- `reference_profile(speeds_train) -> DataFrame` — per sensor × weekday/weekend × 5-min slot median and MAD.
- `robust_zscores(speeds, profile) -> DataFrame` (wide).
- `fault_flags(speeds_raw, neighbours) -> DataFrame[timestamp, sensor_id, fault_type]` — `stuck` (≥ 24 identical values < 69 mph), `spike` (|Δ| > 30 mph and reverses by > 25 mph next step), `isolated_drop` (z < −4 while neighbour median z > −1), `dropout` (missing while ≥ 50 % of sensors report).
- `model_scores(features_hourly) -> DataFrame` — IsolationForest(contamination=0.01, random_state=42) and LOF(n_neighbors=35, novelty=True), both fitted on train-period hourly feature vectors `[mean speed, mean z, min z, max |Δ|, neighbour z gap]`, scored on all periods.
- `detect(dataset) -> DataFrame[timestamp(hour), sensor_id, z_min, iforest_score, lof_score, methods_flagged(int 0–3), severity("low"|"medium"|"high"), category("traffic"|"sensor_fault")]` → `artifacts/<d>/anomalies.parquet` + `anomaly_summary.json`. Category rule: `sensor_fault` if any fault flag in the hour, else `traffic` when neighbour z also < −2. Severity by `methods_flagged` 1/2/3.
- [ ] **Step 1: Tests** — `test_spike_is_sensor_fault`, `test_coordinated_slowdown_is_traffic` (drop 30 mph across s1–s3 for 1 h), `test_stuck_detected`, `test_profile_fitted_on_train_only`.
- [ ] **Step 2–4:** FAIL → implement → PASS → real run. **Step 5: Commit** `Phase 5: anomaly detection`.

### Task 12: Spatial intelligence

**Files:** Create `ml/analytics/spatial.py`; Test `tests/test_spatial.py`

**Interfaces:**
- `hotspots(speeds, free_flow, sensors, top=20) -> DataFrame` — per sensor: mean peak-hour ratio, share of time Heavy/Severe; ranked.
- `cluster_hotspots(hotspot_df, eps_km=2.0, min_samples=3) -> Series[cluster_id]` — DBSCAN (haversine) on sensors whose Heavy+Severe share is in the top quartile.
- `propagation_lags(speeds, distances, max_lag=12, max_dist_m=5000) -> DataFrame[from,to,distance_m,best_lag_steps,corr]` — cross-correlation of 5-min differences on directed road edges, train period.
- `sensors_geojson(...) -> dict` FeatureCollection with per-sensor stats → `artifacts/<d>/sensors.geojson`; `propagation.json`.
- [ ] **Step 1: Tests** — `test_propagation_recovers_known_lag` (s1 = s0 shifted 2 steps → best_lag 2), `test_cluster_groups_nearby_sensors`, `test_geojson_valid` (lon, lat order).
- [ ] **Step 2–4:** FAIL → implement → PASS → real run. **Step 5: Commit** `Phase 5: spatial hotspots and propagation`.

### Task 13: SHAP explainability

**Files:** Create `ml/explainability/shap_explain.py`; Test `tests/test_shap.py`

**Interfaces:**
- `FEATURE_GROUPS: dict[str, str]` (feature → "Recent speed" | "Recent trend" | "Time & calendar" | "Neighbouring sensors" | "Location & sensor identity" | "Typical speed for this time") and `FEATURE_LABELS: dict[str, str]` plain-language names.
- `global_importance(model, X_sample) -> dict` — mean |SHAP| per feature and per group, dependence samples for top 6 features (≤ 1000 points each) → `artifacts/<d>/explainability_h<min>.json`.
- `explain_row(model, x: DataFrame(1 row)) -> dict[base_value, prediction, contributions: list[{feature, label, group, value, shap}]]` sorted by |shap|.
- [ ] **Step 1: Tests** — `test_shap_additivity` (base + Σshap ≈ prediction within 1e-3), `test_every_feature_has_group_and_label`.
- [ ] **Step 2–4:** FAIL → implement → PASS → real run (2000 test rows per horizon). **Step 5:** Write `docs/methodology.md` (features, splits, models, congestion bands, anomaly rules, SHAP reading guide, limitations). **Step 6: Commit** `Phase 5: SHAP explainability and methodology doc`.

## Phase 6 — Backend

### Task 14: Artifact store and forecast service

**Files:** Create `backend/requirements.txt`, `backend/app/{__init__,main}.py`, `backend/app/core/config.py`, `backend/app/services/{store,forecast}.py`; Test `backend/tests/conftest.py`, `backend/tests/test_store.py`

**Interfaces:**
- `core.config.Settings` (pydantic-settings): `artifacts_dir`, `data_dir`, `dataset="metr-la"`, `cors_origins: list[str]`.
- `store.ArtifactStore.load(settings) -> ArtifactStore` — holds speeds (wide), sensors, neighbours, feature_config, models `{(model, horizon_min): Forecaster}` for persistence/historical_average/linear/xgboost, free_flow, residuals, analytics JSON dict, anomalies, test_predictions; raises `ArtifactsMissingError` listing missing files. Loaded once in FastAPI lifespan; stored on `app.state.store`.
- `forecast.forecast(store, sensor_id, horizon_min, as_of: Timestamp|None, models: list[str]) -> ForecastResult` — builds one feature row with `build_supervised(..., timestamps=[as_of])`; returns per-model prediction, `actual` (None beyond data end or missing), congestion level + probabilities (XGBoost), recent history (last 3 h) and explanation (`explain_row`). Raises `InsufficientDataError` when `lag_0` and all lags are NaN.
- `backend/tests/conftest.py`: session fixture builds a synthetic artifact dir by calling the real pipeline steps on `synthetic_speeds` (horizons all three, models persistence/historical_average/linear/xgboost with small `n_estimators`).
- [ ] **Step 1: Tests** — `test_store_loads_once` (load called once across two requests — patch counter), `test_forecast_matches_offline_prediction` (service prediction for a test-period row == `test_predictions.parquet` value for xgboost), `test_insufficient_data_raises`.
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** `Phase 6: artifact store and forecast service`.

### Task 15: API routes and schemas

**Files:** Create `backend/app/schemas/{common,sensors,traffic,forecast,anomalies,models}.py`, `backend/app/api/{health,overview,sensors,traffic,forecast,anomalies,models}.py`; Test `backend/tests/test_api.py`

**Interfaces (all under `/api`):**
- `GET /health` → `{status, dataset, artifacts_loaded, data_period:{start,end}}`
- `GET /overview` → sensors count, latest-recorded timestamp, network mean speed at latest timestamp, congestion distribution at latest, top 10 congested sensors (latest + peak-hour average), 24 h network trend ending at latest, predicted congestion distribution at +30 min (XGBoost), 10 most recent anomalies.
- `GET /sensors` (list with lat/lon, mean speed, missing %, free flow, latest speed + level); `GET /sensors/{sensor_id}` (+ neighbours, hourly profile for that sensor, per-sensor model metrics).
- `GET /traffic/history?sensor_id&start&end&resample=5min|15min|1h` (max 14 days window → 422 beyond).
- `GET /traffic/analytics` → hourly profile, day×hour matrix, weekday/weekend, daily series, sensor ranking.
- `GET /traffic/congestion?timestamp=` → per-sensor level at timestamp (default latest) + timeline shares.
- `POST /forecast` body `{sensor_id: str, horizon_minutes: Literal[15,30,60], as_of: datetime|None, models: list[str]|None}`; `GET /forecast/{sensor_id}?horizon_minutes=30` (as_of = latest).
- `GET /anomalies?sensor_id&category&severity&start&end&limit≤500` + `GET /anomalies/summary` (counts per day, per sensor).
- `GET /models/performance` (metrics.json, walk-forward, timeseries sample, congestion classification); `GET /models/performance/predictions?sensor_id&horizon_minutes&start&end` (actual vs predicted, residual histogram).
- `GET /models/explainability?horizon_minutes=` (global importance, groups, dependence).
- Errors: 404 unknown sensor/model; 422 validation (FastAPI) and `InsufficientDataError`; 503 `ArtifactsMissingError` with missing list. JSON serialization converts NaN/inf → null.
- [ ] **Step 1: Tests** — `test_health`, `test_every_route_200` (parametrized over all GET routes with valid params), `test_unknown_sensor_404`, `test_invalid_horizon_422` (45), `test_history_window_too_long_422`, `test_forecast_during_outage_returns_422`, `test_forecast_at_dataset_end_has_null_actual`, `test_no_nan_in_any_endpoint` (raw response text contains no `NaN`/`Infinity`), `test_openapi_lists_all_routes`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Smoke run against real artifacts: `uvicorn backend.app.main:app` + curl each route.
- [ ] **Step 5: Commit** `Phase 6: FastAPI endpoints`.

## Phase 7 — Frontend

Invoke `frontend-design:frontend-design` before Task 16 for the visual direction (transport command-centre, neutral palette, restrained status colours: free flow / moderate / heavy / severe), and the `dataviz` skill before writing charts.

### Task 16: App shell, design system, API client

**Files:** Create `frontend/` (Vite React TS), `src/layouts/AppLayout.tsx`, `src/services/api.ts`, `src/types/api.ts`, `src/hooks/useApi.ts`, `src/components/{KpiTile,CongestionBadge,Panel,DataNote,LoadingState,ErrorState}.tsx`, `src/lib/format.ts`, `src/router.tsx`; Test `src/__tests__/{format,CongestionBadge,routes}.test.tsx`

**Interfaces:** `api.ts` typed functions one per endpoint (types in `types/api.ts` mirror Pydantic schemas); `useApi<T>(fn, deps) -> {data, error, loading}`; routes `/` Overview, `/latest`, `/forecast`, `/map`, `/analytics`, `/anomalies`, `/models`; Vite dev proxy `/api → http://localhost:8000`.
- [ ] **Step 1: Tests** — `formatSpeed(58.456) === "58.5 mph"`, `CongestionBadge` renders label + colour class per level, `routes.test` renders each route with mocked fetch and asserts its page heading (no broken route).
- [ ] **Step 2–4:** FAIL → implement → PASS (`npm test -- --run`), `npm run build` clean, `npm run lint`.
- [ ] **Step 5: Commit** `Phase 7: frontend shell and design system`.

### Task 17: Pages

**Files:** `src/pages/{Overview,LatestConditions,ForecastStudio,GeoIntelligence,TrafficAnalytics,AnomalyMonitor,ModelPerformance}.tsx` + page-specific components.

Each page renders only API data and shows a `DataNote` with the data period and "sensor-level" / "project-defined" labels where relevant. Content per master spec §12 A–G; Model Performance includes the SHAP section with plain-language explanations; Forecast Studio shows history + per-model predictions + actual + local explanation + congestion probabilities.
- [ ] **Step 1:** Per page, a render test with mocked API asserting key elements (KPI values from mock, chart container, map container, table rows).
- [ ] **Step 2–4:** FAIL → implement page → PASS; one commit per page or pair of pages (`Phase 7: <page> page`).
- [ ] **Step 5:** Run backend on real artifacts + `npm run dev`; drive each page with Playwright (deviceScaleFactor 1), check console errors are empty, fix issues.

## Phase 8 — Packaging and documentation

### Task 18: Docker, config, CI

**Files:** Create `Dockerfile` (python:3.13-slim; installs `ml` + backend; CMD uvicorn), `frontend/Dockerfile` (node build → nginx, proxies `/api`), `frontend/nginx.conf`, `docker-compose.yml` (services `pipeline` (profile), `api`, `web`; volumes `./data`, `./artifacts`), `.env.example`, `.github/workflows/ci.yml` (pytest + vitest + build).
- [ ] **Step 1:** `docker compose build` succeeds; `docker compose up api web` serves dashboard at `:8080` with real artifacts; `curl :8080/api/health` → 200.
- [ ] **Step 2: Commit** `Phase 8: Docker and CI`.

### Task 19: README, screenshots, final verification

**Files:** `README.md`, `docs/screenshots/*.png`, `scripts/screenshots.mjs`
- [ ] **Step 1:** Screenshots of all 7 pages via Playwright (deviceScaleFactor 2).
- [ ] **Step 2:** README with the 14 sections in master spec §16; every number copied from `artifacts/metr-la/metrics.json` / `quality.json`; limitations and assumptions section.
- [ ] **Step 3:** Full verification: `pytest`, `backend` tests, `npm test -- --run`, `npm run build`, fresh-clone pipeline run instructions tested end-to-end.
- [ ] **Step 4:** Whole-branch review (superpowers:requesting-code-review), fix findings.
- [ ] **Step 5: Commit + push** to `claude/wonderful-carson-vx02ps`.
