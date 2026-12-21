# UrbanFlow

**Traffic intelligence and short-term congestion forecasting for the Los Angeles highway detector network.**

UrbanFlow analyses four months of 5-minute speed readings from 207 loop detectors (METR-LA). For any
sensor it forecasts speed and congestion 15, 30 and 60 minutes ahead and explains each forecast. It
also flags unusual traffic behaviour and maps where congestion concentrates and how it spreads. A
FastAPI service and a React dashboard present the results.

![Network overview](docs/screenshots/overview.png)

---

## 1. Project overview

| Layer | What it does | Where |
|-------|--------------|-------|
| Data pipeline | Downloads and checksums the DCRNN release, reads its legacy HDF5 files, handles missing data, builds leakage-safe features and chronological splits | `ml/preprocessing`, `ml/features` |
| Analysis | EDA report and figures, congestion levels, anomaly detection, hotspots and propagation | `ml/eda`, `ml/analytics`, `ml/anomaly_detection`, `docs/eda_report.md` |
| Forecasting | 3 baselines, linear regression, random forest, XGBoost, SARIMA and Prophet, compared on identical rows; walk-forward validation | `ml/training`, `ml/evaluation` |
| Explainability | SHAP values for the XGBoost models, both overall and for single forecasts | `ml/explainability` |
| API | 15 documented endpoints. Models load once at startup, and forecasts are computed on request with the same feature code used in training | `backend/` |
| Dashboard | 7 pages: overview, latest conditions, forecasting studio, map, analytics, anomalies, model performance | `frontend/` |

## 2. Problem statement

Traffic managers and analysts need to know where congestion forms, when it is expected, and how
far ahead it can be predicted reliably. The data available here is only a speed signal from fixed
detectors, so UrbanFlow asks:

1. How does speed vary by hour, weekday and location, and which places are chronically congested?
2. How accurately can a sensor's speed be forecast 15, 30 and 60 minutes ahead, and is a complex
   model actually better than simple rules?
3. Can a forecast be turned into a congestion level with an honest probability?
4. Which readings are unusual, and are they traffic or faulty sensors?
5. What drives each forecast?

## 3. Dataset sources

| Data | Source | Licence |
|------|--------|---------|
| `metr-la.h5`: 207 sensors, speed (mph), 5-minute intervals, 2012-03-01 to 2012-06-27 | DCRNN release (Li et al., ICLR 2018), Google Drive folder linked from <https://github.com/liyaguang/DCRNN> | MIT (repository) |
| `graph_sensor_locations.csv` (WGS84 coordinates), `distances_la_2012.csv` (driving distances between sensors) | `DCRNN/data/sensor_graph/` | MIT |
| `pems-bay.h5` (325 sensors, Jan–Jun 2017) plus its graph files | Same release; supported by the pipeline, not shown in the dashboard | MIT |

`docs/data_card.md` documents every column, unit, encoding and quirk as measured from the files.
For example, the HDF5 files use a pandas 0.15 format that current pandas cannot open, so UrbanFlow
reads them with PyTables.

## 4. Dataset limitations

- **Speed only.** There is no volume, occupancy, weather, incident or road-attribute data. All
  congestion and anomaly labels are derived from speed by documented rules.
- **Missing data is encoded as 0 mph**, in 8.11% of readings. This includes 2,148 timestamps (97
  separate outages) where every sensor is 0 at once. UrbanFlow treats every zero as missing.
- **Outages are not random.** They are more frequent at night and in the morning, and in the test
  period (9.7% of timestamps against 5.4% in training).
- **Historical, not live.** The data ends on 27 June 2012 at 23:55. The dashboard labels this as
  the *latest recorded* reading.
- **Points, not roads.** Values are measurements at detector locations. There is no road geometry,
  so nothing is interpolated along roads.
- **Clock and holidays.** The timestamps are naive local time, and the DST convention is
  unverified. The training period contains one holiday, Memorial Day.

## 5. System architecture

```
 DCRNN release ──► scripts/download_data.py ──► data/raw/  (checksummed, git-ignored)
                                                   │
                     ml/preprocessing (clean)      ▼
                                             data/processed/<dataset>/  speed.parquet, sensors, distances, quality.json
                                                   │
   scripts/run_pipeline.py ── eda · train · ts · congestion · anomaly · spatial · shap
                                                   ▼
                                             artifacts/<dataset>/  models/, metrics.json, *_predictions.parquet,
                                                                   congestion.json, anomalies.parquet, sensors.geojson,
                                                                   explainability_h*.json, analytics/*.json
                                                   │  loaded once at startup
                                                   ▼
                  backend (FastAPI) ── reuses ml.features to build features on request
                                                   │  /api/*
                                                   ▼
                  frontend (React + Vite) ── Recharts, Leaflet / OpenStreetMap
```

The data-science code, the API and the UI are separate layers. The API never retrains, and the UI
only calls the API. Training and serving build features with the same function
(`ml.features.build.build_supervised`), so the two cannot drift apart.

## 6. Data pipeline

1. **Ingest.** Download from Google Drive and GitHub, verify SHA-256, read the PyTables nodes, and
   normalise sensor ids to strings.
2. **Clean.**
   - Convert 0 to NaN.
   - Sort, drop duplicate timestamps (keep the first) and reindex to a strict 5-minute grid.
   - Write a quality report: missing share per sensor, outage timestamps, longest gaps and stuck
     runs.
3. **Features** (30 columns, all computed from data at or before the forecast origin):
   - speed now and 5, 15, 30 and 60 minutes ago, and at the same time yesterday;
   - rolling means and standard deviations, and changes over 5 and 15 minutes;
   - the mean speed and change of the 3 nearest sensors by **driving distance**;
   - hour, weekday, weekend, month, peak hour and US holiday, with cyclical time of day;
   - sensor identity and location;
   - the training-period typical speed at the target time.
4. **Leakage controls.**
   - Imputation is past-only and limited to 30 minutes. Targets are never imputed.
   - The split is chronological, 70/10/20, with a 60-minute embargo at each boundary.
   - Everything fitted from data is fitted on the training period only.
   - An automated test overwrites the future with 999 and checks that no past feature changes.

## 7. EDA findings

The full report, with figures and implications, is in [`docs/eda_report.md`](docs/eda_report.md).
Headlines:

- Speeds are strongly left-skewed: median 63.2 mph, but 10.9% of readings are below 40 mph.
- There are two weekday peaks. The evening one is deeper: Thursday at 17:00 averages 43.6 mph
  against a network-wide 60.3 mph off-peak. Weekends have no morning peak, and Memorial Day
  averaged 64.3 mph.
- Congestion is local. Some sensors collapse only at peak (718045: 54 mph off-peak, 25 mph at
  peak), while others are slow all day. This is why congestion levels are defined relative to each
  sensor's own free-flow speed.
- Sensors within 1 km by road share speed levels (median r = 0.86), but 5-minute changes are noisy
  (median r = 0.28). Neighbour features therefore centre on current state (neighbours' mean speed and the gap to it),
  with a single 15-minute change term.
- Slow sensors cluster on the corridor approaching downtown Los Angeles and on a central east–west
  corridor.

## 8. Machine learning methodology

The full methodology is in [`docs/methodology.md`](docs/methodology.md).

- **Targets.** Raw observed speed 3, 6 and 12 steps ahead, which with the dataset's 5-minute
  interval gives 15, 30 and 60 minutes.
- **Models.**
  - Baselines: persistence, 60-minute moving average, and historical average (sensor, weekday or
    weekend, 5-minute slot).
  - Linear regression, random forest and XGBoost: one global model per horizon, covering all
    sensors.
  - SARIMA (ARMA errors plus daily and weekly Fourier terms) and Prophet, on 8 stratified sensors.
- **Validation.**
  - Train runs 1 March to 23 May, validation 23 May to 4 June (XGBoost early stopping), and the
    test period 4 to 27 June is scored once.
  - Walk-forward uses three expanding weekly folds before the test period.
  - Every model is scored on the same rows: an observed target and a reading in the previous
    30 minutes.
- **Congestion.** Speed is compared with each sensor's free-flow speed (85th percentile of its
  training-period speeds). Free flow is ≥ 85%, moderate ≥ 65%, heavy ≥ 45%, severe below that.
  These levels are **project-defined**. Level probabilities come from validation errors at the same
  predicted level.
- **Anomalies.** A robust z-score, Isolation Forest and Local Outlier Factor run per sensor-hour.
  Each is calibrated to flag 1% of training hours. Rules then split events into *network slowdown*,
  *single-sensor deviation* and *sensor fault* (spikes and stuck values).
- **Explainability.** SHAP TreeExplainer on XGBoost, overall (2,000 test rows per horizon) and for
  each forecast in the API.

## 9. Model comparison

Test period, MAE / RMSE in mph, about 1.23 M identical rows per horizon. Bold marks the best result
in each column.

| Model | 15 min | 30 min | 60 min |
|-------|--------|--------|--------|
| Persistence | 3.47 / 6.34 | 4.16 / 7.96 | 5.33 / 10.26 |
| Moving average | 3.92 / 7.59 | 4.55 / 8.86 | 5.66 / 10.84 |
| Historical average | 4.41 / 8.07 | 4.42 / 8.07 | 4.42 / 8.06 |
| Linear regression | 3.22 / 5.63 | 3.73 / 6.63 | 4.22 / 7.48 |
| Random forest | 2.95 / 5.36 | 3.43 / 6.32 | 3.86 / 7.15 |
| **XGBoost** | **2.91 / 5.26** | **3.37 / 6.22** | **3.83 / 7.12** |

- **XGBoost wins at every horizon.**
  - MAE is 16% / 19% / 28% below persistence, and 16% / 19% / 13% below the best baseline at each
    horizon.
  - It is better at weekday peaks too, and it beats persistence at 202 of 207 sensors.
  - Random forest is within 0.05 mph. The difference between the two tree models is not meaningful.
- **Walk-forward agrees** (30 min): XGBoost 3.22 ± 0.05, linear 3.67 ± 0.02, persistence
  3.94 ± 0.13.
- **An hour ahead, "what usually happens now" beats "what is happening now".** The historical
  average beats persistence at 60 minutes.
- **SARIMA and Prophet** (8 sensors, same points):
  - SARIMA has MAE 3.21 / 4.14 / 5.06. It beats persistence, but XGBoost reaches 2.80 / 3.22 / 3.83.
  - Prophet does not use the latest reading and is worst at every horizon (6.26 / 6.31 / 6.45).
- **Congestion-level accuracy** for XGBoost is 87.5% / 85.4% / 83.6%, against 86.1% / 83.9% / 80.4%
  for persistence. Macro-F1 is 0.67 / 0.63 / 0.58 against 0.64 / 0.60 / 0.53.
  - Persistence still recalls **severe** congestion better (75% against 65% at 15 minutes),
    because a squared-error model shrinks extreme values.
- **Not trained:** LSTM, GRU and DCRNN. There is no GPU, and the bar set above should be beaten
  first. For reference only, because rows and masking differ: the DCRNN paper reports 2.77 / 3.15 /
  3.60.

## 10. Evaluation metrics

| Metric | Notes |
|--------|-------|
| MAE, RMSE (mph) | Primary metrics, over pairs with an observed target |
| MAPE | Excludes readings below 5 mph, where percentages explode. The excluded share is reported |
| sMAPE, R² | Reported alongside |
| Peak / off-peak MAE | Weekday 07:00–09:59 and 16:00–18:59 |
| Accuracy, macro-F1, per-level recall, confusion matrix | For congestion levels |
| Brier score, reliability bins | For level probabilities (0.17 / 0.19 / 0.21). Probabilities of 90% or more are well calibrated; mid-range probabilities are overconfident |

Every metric in this README and in the dashboard is read from `artifacts/metr-la/metrics.json` and
`congestion.json` from the run. None are entered by hand.

## 11. API documentation

Interactive documentation is served at `http://localhost:8000/docs` (OpenAPI).

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Status, data period, loaded models; reports missing artifacts |
| GET | `/api/overview` | Headline metrics at the latest recorded reading, 24 h trend, 30-minute network forecast, recent anomalies |
| GET | `/api/sensors` | All sensors with location, statistics and latest reading |
| GET | `/api/sensors/{sensor_id}` | Profile, road neighbours, per-model accuracy, anomaly counts |
| GET | `/api/traffic/history` | Speeds for a sensor or the network over a window of up to 14 days (`resample=5min|15min|1h`), with typical speed |
| GET | `/api/traffic/analytics` | Hourly, day × hour, weekday/weekend and daily aggregates, sensor ranking, congestion timeline |
| GET | `/api/traffic/congestion` | Every sensor's level at a timestamp (default: latest) |
| GET | `/api/traffic/timespace` | Matrix of sensors × 15-minute intervals for the time-space diagram |
| POST | `/api/forecast` | `{sensor_id, horizon_minutes: 15|30|60, as_of?, models?}`: forecasts from every requested model, the actual speed if recorded, level probabilities and SHAP explanation |
| GET | `/api/forecast/{sensor_id}` | The same, from the latest recorded reading |
| GET | `/api/anomalies` | Events filtered by sensor, category, severity and time (limit ≤ 500) |
| GET | `/api/anomalies/summary` | Counts by category, severity, day, hour and sensor |
| GET | `/api/models/performance` | Test metrics, walk-forward, time-series sample, classification, calibration, training metadata |
| GET | `/api/models/performance/predictions` | Actual against predicted for a sensor, and the error histogram |
| GET | `/api/models/explainability` | Global SHAP importance, groups and dependence data |

**Errors.**
- 404: unknown sensor or model.
- 422: invalid horizon, a time window over 14 days, a timestamp outside the data, or a forecast
  requested inside an outage (no reading in the previous 30 minutes).
- 503: artifacts not built.

NaN never appears in responses; missing values are `null`.

## 12. Installation

### Local (Python 3.11+, Node 22)

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e ".[dev,ts,notebooks]" -r backend/requirements.txt
```

```bash
python scripts/run_pipeline.py --dataset metr-la
```

The last command downloads about 57 MB and runs every step, roughly 30 minutes on 4 CPUs (random
forest takes most of the time).

```bash
uvicorn backend.app.main:app --reload
```

```bash
cd frontend && npm install && npm run dev
```

Then open <http://localhost:5173>.

### Docker

```bash
docker compose --profile pipeline run --rm pipeline
```

```bash
docker compose up --build api web
```

The dashboard is at <http://localhost:8080> and the API at <http://localhost:8000>. Data and
artifacts are mounted from `./data` and `./artifacts`. Settings are environment variables, listed in
[`.env.example`](.env.example). None of them are secrets.

### Tests

```bash
pytest
```

133 tests, run on synthetic data only, cover preprocessing, features, leakage, splits, metrics,
models, congestion, anomalies, spatial analysis, SHAP and the API.

```bash
cd frontend && npx vitest run
```

Frontend tests cover formatting, components, theming, navigation, every route and each page's content.

Notebooks `notebooks/01–05` are generated and executed by `python scripts/make_notebooks.py`.

## 13. Screenshots

The dashboard opens in a dark operations-room theme. The light/dark switch sits at the bottom of the side menu (top bar on phones) and remembers your choice.

| | |
|---|---|
| ![Overview](docs/screenshots/overview.png) **Overview:** headline figures, then the time-space diagram of the last 24 recorded hours, network trend, 30-minute forecast, hotspots and anomalies | ![Forecasting studio](docs/screenshots/forecasting-studio.png) **Forecasting studio:** every model's forecast, the actual outcome, level probabilities and a SHAP explanation |
| ![Geographic intelligence](docs/screenshots/geographic-intelligence.png) **Geographic intelligence:** sensor-level map by latest level, chronic congestion or anomaly frequency, with hotspot clusters | ![Model performance](docs/screenshots/model-performance.png) **Model performance:** comparison table, horizons, walk-forward, classical models, confusion matrix, SHAP |
| ![Traffic analytics](docs/screenshots/traffic-analytics.png) **Traffic analytics** | ![Anomaly monitor](docs/screenshots/anomaly-monitor.png) **Anomaly monitor** |
| ![Latest conditions](docs/screenshots/latest-conditions.png) **Latest recorded conditions** | ![Overview, light theme](docs/screenshots/overview-light.png) **Light theme** |

On phones the side menu becomes a bottom navigation bar, and the time-space diagram groups neighbouring sensors and scrolls sideways in time:

<p>
  <img src="docs/screenshots/overview-phone.png" alt="Overview on a phone" width="260">
  <img src="docs/screenshots/forecasting-studio-phone.png" alt="Forecasting studio on a phone" width="260">
</p>

Regenerate them with `node scripts/screenshots.mjs` while the Docker stack is running (or pass the dev-server URL, e.g. `node scripts/screenshots.mjs http://localhost:5173`).

## 14. Future improvements

- **Graph and sequence models.** Try DCRNN or Graph WaveNet, and LSTM or GRU, on a GPU, against the
  XGBoost bar above.
- **Better severe-congestion recall.** Use quantile or asymmetric loss, or a dedicated jam
  classifier.
- **Better calibrated probabilities.** Use conformal prediction, or isotonic recalibration of the
  mid-range bins.
- **More context.** Add weather (NOAA), incident and event data, clearly marked as external, and
  test whether they add skill.
- **Real road segments.** Map-match sensors to OpenStreetMap segments to show congestion by segment
  and model propagation properly.
- **More data.** Bring PeMS-BAY into the dashboard (the pipeline already supports it) and connect
  to live PeMS feeds.
- **Validate anomalies.** Check anomaly categories against Caltrans incident logs.

## Assumptions and limitations of the forecasting system

- Forecasts assume the patterns of March to June 2012 still hold. They have not been tested on
  other seasons or years.
- With no reading in the last 30 minutes there is no forecast. The API returns 422 rather than
  guessing.
- Tree models were trained on every third origin (one every 15 minutes) to fit the compute budget.
  Evaluation used every row.
- Walk-forward folds early-stop on their own validation week, so fold errors are slightly
  optimistic. The test period was used once.
- SHAP shows what the model relies on, not what causes traffic.
- Congestion levels and anomaly categories are project-defined rules. They are not official
  standards, and there are no ground-truth incident labels to check them against.
