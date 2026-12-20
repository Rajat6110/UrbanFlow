# Methodology

This document covers how UrbanFlow turns METR-LA speed readings into forecasts, congestion levels,
anomaly flags and spatial insights, and where each approach falls short. Every number here comes
from the artifacts written by `python scripts/run_pipeline.py --dataset metr-la`
(`artifacts/metr-la/*.json`). The data itself is described in `docs/data_card.md`, and the
exploratory findings in `docs/eda_report.md`.

## 1. Data preparation
| Step | Rule | Why |
|------|------|-----|
| Missing values | A raw value of 0 becomes NaN | A 5-minute average of 0 mph is a detector or communication failure (see data card) |
| Regular grid | Sort timestamps, keep the first of any duplicate, reindex to a full 5-minute grid | Lags and horizons are counted in steps, so the grid has to be regular |
| Imputation | Forward-fill per sensor, **at most 6 steps (30 min)**, using **past values only** | Short gaps are bridged without using future values, and long outages stay missing |
| Targets | Never imputed. Rows with a missing target are dropped | Scores are only computed against real observations |
| Evaluation rows | Observed target **and** a reading in the 30 minutes before the forecast origin | No method can forecast from inside an outage. The same rows are used for every model (26k–78k rows per horizon excluded, counted in `training_metadata.json`) |

## 2. Features (`ml/features/`)
Each row is one sensor at one forecast origin *t*. There are 30 features, all computed from data
at or before *t*:

- **Recent speed:** the speed at *t* and 5, 15, 30 and 60 minutes earlier; rolling means over
  15, 30 and 60 minutes; a flag for a missing current reading.
- **Recent trend:** changes over 5 and 15 minutes, the relative change over 15 minutes (clipped to
  [−1, 2]), and the rolling standard deviation over 30 and 60 minutes.
- **Typical speed:** the training-period mean for this sensor, weekday or weekend, at the 5-minute
  slot of the **target** time (`hist_avg`), plus the speed at the same time yesterday.
- **Neighbouring sensors:** the mean current speed and mean 15-minute change of the 3 nearest
  sensors by **driving distance** (median 1.13 km), and this sensor's gap to that mean.
- **Calendar:** hour, day of week, weekend, month, weekday peak (07:00–09:59 and 16:00–18:59),
  US federal holiday, and sine/cosine of time of day.
- **Location and identity:** sensor code, latitude and longitude.

The **leakage check** is an automated test and also appears in notebook 03. We overwrite every
value after a cut-off with 999 and rebuild the features: all feature rows at or before the
cut-off must be identical. They are.

## 3. Splits and validation
- **Chronological 70/10/20 split.** Forecast origins: train up to 2012-05-23 06:05, validation
  2012-05-23 07:10 to 2012-06-04 03:40, and test from 2012-06-04 04:45 to 2012-06-27 23:55 (inclusive bounds,
  as recorded in `metrics.json`).
- **12-step embargo.** The 60 minutes of origins before each boundary are dropped, so no
  training target falls inside validation and no validation target falls inside test.
- **Training period only.** Everything fitted from data is fitted on training data: the
  historical-average table, free-flow speeds, anomaly reference profiles, imputation medians and
  scalers. Validation is used only for XGBoost early stopping and for the residual distributions
  behind congestion probabilities.
- **Walk-forward validation.** For the 30-minute horizon, three expanding-window folds each
  validate on the following week, between 14 May and 4 June. The historical-average table is
  refitted inside each fold.
- **Training subsample.** The tree models train on every third origin (one every 15 minutes:
  1.53 M rows at 15 min) to keep run time reasonable on 4 CPUs. Validation and test use every row.

## 4. Models
| Model | Description |
|-------|-------------|
| Persistence | Speed at *t+h* = speed at *t* |
| Moving average | Mean of the last 60 minutes |
| Historical average | Training-period mean for the sensor and the target's weekday/weekend 5-minute slot |
| Linear regression | All features except the sensor code (median imputation, standard scaling) |
| Random forest | 100 trees, depth 18, 20 samples per leaf, 30% bootstrap |
| XGBoost | Histogram trees, depth 8, learning rate 0.05, early stopping on validation (best iterations: 591 / 464 / 406 for 15 / 30 / 60 min) |
| SARIMA | ARMA(2,0,1) errors around daily and weekly Fourier terms, on 8 sensors (see below) |
| Prophet | Daily and weekly seasonality plus US holidays, on the same 8 sensors |

The learned models are **global**: one model per horizon serves all 207 sensors and shares
patterns across them. Sensor-specific behaviour comes in through `hist_avg`, the neighbour
features, location and identity.

## 5. Results (test period, 4–27 June 2012)
MAE / RMSE in mph, over the same ~1.22–1.24 M rows for every model:

| Model | 15 min | 30 min | 60 min |
|-------|--------|--------|--------|
| Persistence | 3.47 / 6.34 | 4.16 / 7.96 | 5.33 / 10.26 |
| Moving average | 3.92 / 7.59 | 4.55 / 8.86 | 5.66 / 10.84 |
| Historical average | 4.41 / 8.07 | 4.42 / 8.07 | 4.42 / 8.06 |
| Linear regression | 3.22 / 5.63 | 3.73 / 6.63 | 4.22 / 7.48 |
| Random forest | 2.95 / 5.36 | 3.43 / 6.32 | 3.86 / 7.15 |
| **XGBoost** | **2.91 / 5.26** | **3.37 / 6.22** | **3.83 / 7.12** |

- **XGBoost has the lowest error at every horizon.** Its MAE is 16%, 19% and 28% below
  persistence, and 16%, 19% and 13% below the best baseline at each horizon (persistence at 15 and
  30 minutes, historical average at 60).
- **Random forest is close behind** (0.03–0.05 mph worse). The gap between the two tree models is
  too small to mean much.
- **The 60-minute horizon reverses the baselines.** The historical average (4.42) beats
  persistence (5.33). An hour ahead, "what usually happens at this time" says more than "what is
  happening now".
- **XGBoost is lower at every horizon at peak hours too:** 4.11, 5.07 and 5.86 mph against 4.60,
  5.96 and 8.11 for persistence.
- **Most sensors benefit.** At 30 minutes, XGBoost beats persistence at 202 of 207 sensors.
- **Walk-forward agrees** (30 minutes, MAE mean ± sd across folds): XGBoost 3.22 ± 0.05, linear
  3.67 ± 0.02, persistence 3.94 ± 0.13. The ranking is the same on every fold. Each fold
  early-stops on its own validation week, so fold MAEs are slightly optimistic.
- **Classical models**, on 8 stratified sensors, forecasting every hour of the test period, scored
  on the same points:

| | 15 min | 30 min | 60 min |
|---|---|---|---|
| XGBoost | 2.80 | 3.22 | 3.83 |
| Linear | 3.17 | 3.80 | 4.37 |
| SARIMA | 3.21 | 4.14 | 5.06 |
| Persistence | 3.44 | 4.43 | 5.48 |
| Historical average | 4.41 | 4.25 | 4.50 |
| Prophet | 6.26 | 6.31 | 6.45 |

  SARIMA beats persistence at every horizon, but only when it uses the latest reading. Prophet
  ignores recent readings, so it cannot react to a jam that has already formed, and it is worst
  at every horizon. This comparison is the reason for the global feature-based approach.

**Not done.** LSTM, GRU and DCRNN were not trained: there is no GPU, and the strong tree baseline
leaves a clear bar to beat first. For reference only, because the rows and masking differ: the
DCRNN paper reports MAE 2.77, 3.15 and 3.60 on METR-LA.

## 6. Congestion levels (`ml/analytics/congestion.py`)
These levels are **project-defined, not an official standard.** METR-LA has speed only, so each
reading is compared with that sensor's free-flow speed. Free-flow speed is the 85th percentile of
the sensor's training-period speeds: median 66.4 mph, range 36.2–70.0.

| Level | Speed as a share of free flow |
|-------|-------------------------------|
| Free flow | ≥ 85% |
| Moderate | 65–85% |
| Heavy | 45–65% |
| Severe | < 45% |

A relative reference avoids labelling chronically slow detectors as always congested (see EDA §5).

**Predicted level.** The level of the XGBoost forecast. **Probabilities** are empirical: we take the
validation-period errors for forecasts at the same predicted level and add them to the forecast.
This lets the uncertainty be larger in congestion than in free flow.

**Results (test period).**

| Horizon | XGBoost accuracy / macro-F1 | Persistence accuracy / macro-F1 |
|---------|-----------------------------|---------------------------------|
| 15 min | 87.5% / 0.67 | 86.1% / 0.64 |
| 30 min | 85.4% / 0.63 | 83.9% / 0.60 |
| 60 min | 83.6% / 0.58 | 80.4% / 0.53 |

79.5% of test readings are free flow, so accuracy is dominated by the easy class. Macro-F1 is the
fairer comparison. Two caveats:

- **Persistence recalls severe congestion better** (75% / 68% / 56% against 65% / 54% / 44%). A
  model trained to minimise squared error pulls extreme values towards the mean.
- **The probabilities are well calibrated only when confident.** When the top level gets ≥ 90%,
  it is right 96–97% of the time. In the 50–60% band it is right about 44–54% of the time, so those
  probabilities are somewhat overconfident. Brier scores are 0.17, 0.19 and 0.21.

## 7. Anomaly detection (`ml/anomaly_detection/detect.py`)
The unit of analysis is one sensor-hour (554,250 evaluated). Each sensor-hour is compared with that
sensor's normal profile: the median and MAD per weekday/weekend 5-minute slot, from training data.
Three detectors vote, each **calibrated to flag about 1% of training hours** (99th percentile of
its training scores):

1. A robust z-score of the hourly mean deviation.
2. Isolation Forest on [mean speed, mean z, minimum z, largest 5-minute change, gap to neighbours' z].
3. Local Outlier Factor (novelty mode) on the same vector.

**Categories (rules).**
- **Sensor fault:** a spike (more than 30 mph that reverses by more than 25 mph at the next
  reading), or a stuck run (24 or more identical readings below 69 mph).
- **Traffic:** road neighbours deviate in the same direction (their mean z ≤ −2, or ≥ 2 for a
  speed-up).
- **Local:** everything else.

Severity is the number of detectors that agree.

**Results.** 14,037 events, which is 2.5% of sensor-hours:
- traffic 7,956, local 5,523, sensor fault 558 (538 spikes, 20 stuck runs);
- severity high 248, medium 4,921, low 8,868;
- 9,397 slowdowns and 4,640 speed-ups. Speed-ups include holiday traffic, such as Memorial Day.

**Limits.**
- There are no incident labels, so precision and recall cannot be measured. The categories are
  plausibility rules.
- "Local" mixes real incidents at one detector with sensor problems that leave no signature.
- Spikes are confirmed using the next reading, so this is a retrospective review tool, not a
  real-time alarm.

## 8. Spatial analysis (`ml/analytics/spatial.py`)
- **Hotspots.** A sensor is a hotspot if it is in the top quartile for the share of weekday-peak
  readings at heavy or severe: 52 sensors. At the worst (717453, 716339) 95% of peak readings
  are heavy or severe.
- **Clusters.** DBSCAN with haversine distance (2 km, at least 3 sensors) groups the hotspots into
  **2 clusters**:
  - 23 sensors around 34.09 N, 118.29 W, on the corridor towards downtown;
  - 24 sensors around 34.16 N, 118.46 W, on the central east–west corridor.
- **Propagation.** We evaluate 2,454 directed road edges of 5 km or less (training period). For
  each edge we cross-correlate 15-minute-smoothed speed changes over lags of ±60 minutes.
  - 271 edges show correlation of 0.3 or more. On 211 of them the strongest correlation is at
    lag 0. At 5-minute resolution, co-movement between neighbours about 1.2 km apart (median)
    looks simultaneous.
  - Where the strongest correlation is at a non-zero lag, the downstream sensor usually leads:
    47 edges against 13. This fits congestion waves travelling **upstream**, against the traffic.
  - This finding rests on two assumptions. DCRNN's directed distances must follow the driving
    direction, which matches how the graph was built. And the sample of lagged edges is small. It
    is suggestive, not conclusive.

## 9. Explainability (`ml/explainability/shap_explain.py`)
SHAP TreeExplainer runs on each XGBoost model, using 2,000 random test rows per horizon for global
importance and computing on request for single forecasts in the API. Mean |SHAP| by feature group,
in mph:

| Group | 15 min | 30 min | 60 min |
|-------|--------|--------|--------|
| Recent speed | 7.46 | 5.33 | 2.73 |
| Typical speed for this time | 2.33 | 3.85 | 6.40 |
| Time and calendar | 0.89 | 1.14 | 1.58 |
| Neighbouring sensors | 0.73 | 0.65 | 0.54 |
| Recent trend | 0.32 | 0.25 | 0.28 |
| Location and identity | 0.29 | 0.31 | 0.35 |

The model does what traffic intuition predicts: **close horizons rely on the current speed, far
horizons on the typical speed for that time.** Neighbour features add a consistent but smaller
contribution.

How to read a single explanation: the forecast equals the model's average forecast (the base value)
plus the contributions shown. A contribution of −12 mph from "Current speed = 22" means the
current jam lowered this forecast by 12 mph compared with an average situation. SHAP describes what
the model uses. It does not say what causes traffic.

## 10. Assumptions and limitations
- **One road network, four months, speed only.** There is no volume, weather, incident or event
  data, so the models cannot anticipate disruptions that the speed history does not already show.
- **Historical data.** Every "latest" view is the last recorded reading (27 June 2012 23:55). The
  pipeline could be fed new data, but it has never been run against a live feed.
- **Outages are not random.** They are more frequent at night and in the morning, and in the
  test period (9.7% of timestamps against 5.4% in training). Metrics describe the observed hours
  only.
- **Time zone.** Timestamps are naive. We treat them as local time, but METR-LA shows no gap at the
  DST change, so the clock convention is unverified.
- **Holidays.** Only Memorial Day falls in training, so the holiday effect rests on one day.
- **Neighbours use driving distance between sensor points.** There are no road polylines, so the
  map draws straight connector lines.
