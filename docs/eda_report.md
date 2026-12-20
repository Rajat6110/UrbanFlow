# EDA report: METR-LA

Every number here comes from `python -m ml.eda.report --dataset metr-la`, which writes
`artifacts/metr-la/analytics/eda_stats.json` and the figures in `docs/figures/`.
`notebooks/02_eda.ipynb` reproduces the tables.

**Scope.** 207 highway loop detectors in Los Angeles County, recording speed (mph) every 5 minutes
from 1 March to 27 June 2012. Raw zeros are treated as missing (see `docs/data_card.md`).
The descriptive statistics use the whole period. The neighbour correlations are used to choose
features, so they use only the training period (the first 70% of timestamps, i.e.
before 2012-05-23 07:10).

---

## 1. Overall speed distribution
![speed distribution](figures/metr_la_speed_distribution.png)

- There are 6.52 M observed readings. The mean is **58.5 mph** and the median **63.2 mph**. The 5th
  percentile is 25.6 mph and the 95th is 68.9 mph.
- The distribution is **strongly left-skewed**. Most of the time traffic flows freely near the cap.
  The long tail below 40 mph holds 10.9% of readings, and 2.9% are below 20 mph.
- 0.5% of readings sit exactly at 70 mph, which is where the detectors cap their reports.

**Implication.** The mean overstates how often traffic is "typical". Forecast error will be driven
by the rare slow states, so a model can score a low average error while still missing
congestion. We therefore report errors for peak hours separately and evaluate congestion
categories, not only MAE.

## 2. Patterns by hour
![hourly profile](figures/metr_la_hourly_profile.png)

The network has two daily slowdowns: a morning dip around 08:00 and a deeper evening dip around
17:00. The 10th–90th percentile band widens sharply at those times. In the peaks, some sensors are
in stop-and-go traffic while others still flow freely.

**Implication.** Time of day is an essential feature. The spread also shows that congestion
is **local**: the same hour means very different speeds at different sensors. A per-sensor or
sensor-aware model is needed rather than one network-wide curve.

## 3. Weekday vs weekend
![weekday vs weekend](figures/metr_la_weekday_weekend.png)

- Mean network speed is **57.2 mph on weekdays and 61.7 mph at weekends**.
- The weekday evening trough falls to about 45 mph at roughly 17:30. Weekends have no morning
  peak at all, only a mild midday slowdown to about 57 mph around 14:00.
- Memorial Day (Monday 2012-05-28) averaged **64.3 mph**, faster than a typical weekend day and
  far above the average Monday (59.2 mph).

**Implication.** Weekend and holiday indicators are needed. Without them a model would predict a
rush hour that never comes. Memorial Day falls inside the training period, so the model sees
exactly one holiday. Its holiday effect therefore rests on very little evidence.

## 4. Peak-hour congestion
![day-hour heatmap](figures/metr_la_day_hour_heatmap.png)

- Weekday peak hours are defined as 07:00–09:59 and 16:00–18:59 (project-defined). In those hours
  the network averages **50.1 mph**, against **60.3 mph** off-peak.
- The slowest single cell is **Thursday at 17:00 (43.6 mph)**.
- Evening peaks are deeper and last longer than morning peaks. Friday's evening slowdown starts
  earlier, around 14:00.

**Implication.** The evening peak is the hardest period to forecast and matters most to users.
Model evaluation breaks errors down by hour.

## 5. Sensor-by-sensor behaviour
![congested sensors](figures/metr_la_congested_sensors.png)

- Sensor speed standard deviations range from 2.0 to 23.9 mph. Some detectors barely change all
  day, while others swing between free flow and stop-and-go.
- In 32 sensors, more than half of weekday-peak readings are below 40 mph.
- Sensors fall into two clear types:
  - **Recurrent-peak sensors.** These are fast off-peak and collapse at peak. Sensor 718045 drops
    from 54.2 mph off-peak to 24.8 mph at peak, the largest drop at 29.4 mph.
  - **Chronically slow sensors.** These are slow at all times. Sensor 771667 averages 31.7 mph
    off-peak and 27.3 mph at peak. Such locations are probably near ramps or merges, or are
    detectors with a low reporting range.

**Implication.** One fixed mph threshold for "congested" would label chronically slow sensors as
always congested. Congestion levels are therefore defined **relative to each sensor's own
free-flow speed** (see `docs/methodology.md`).

## 6. Seasonal and weekly trends
![daily trend](figures/metr_la_daily_trend.png)

- Monthly mean speed is flat: 58.4 (Mar), 58.7 (Apr), 58.5 (May) and 58.0 (Jun) mph. Four months is
  too short to see seasons, and there is no measurable long-term trend.
- The weekly cycle dominates: every weekend is a spike to 62–64 mph.
- The lowest daily mean, **2012-06-01 at 54.1 mph**, is partly an **artefact of missing data**. All
  sensors were missing from 03:00 to 12:55 that day, so the day's average comes mostly from the
  afternoon peak.

**Implication.** Month is a weak feature here, and we keep it only for completeness. Daily
averages must be read together with data coverage. The dashboard shows coverage next to trends.

## 7. Missing values
![missingness](figures/metr_la_missingness.png)

- **8.11%** of readings are missing (raw zeros). Of these, 2,148 timestamps are whole-network
  outages spread over 97 separate spans, the longest lasting 31.75 hours (26–27 March).
  Excluding outages, only **1.97%** of readings are missing.
- Every sensor misses at least 6.3% of timestamps, which is the outage floor. The median is
  7.0% and the worst sensor misses 20.1%.
- Outages occur more at night and in the morning: about 8% of timestamps between 00:00 and 10:00
  versus 2.5–5% in the evening.
- They are also **more frequent in the test period**: 9.7% of test timestamps against 5.4% in train
  and 5.3% in validation.

**Implication.**
- Imputing across long outages would invent data. We forward-fill **at most 30 minutes, using past
  values only**, and never impute targets. Timestamps with missing ground truth are left out of
  evaluation.
- Because outages are not missing at random, metrics are computed only over hours that were
  observed. These lean slightly towards afternoon and evening, which are the harder hours.
- The sensor-fault detector treats single-sensor dropouts separately from network outages.

## 8. Correlation with neighbouring sensors
![neighbour correlation](figures/metr_la_neighbour_correlation.png)
![correlation matrix](figures/metr_la_correlation_matrix.png)

For each sensor we take its 5 nearest neighbours by **road distance**:

| Road distance | Median r of speed levels | Median r of 5-min speed changes |
|---------------|--------------------------|---------------------------------|
| ≤ 1 km | 0.86 | 0.28 |
| 1–2 km | 0.65 | 0.08 |
| 2–4 km | 0.37 | 0.02 |
| 4–8 km | 0.24 | 0.01 |

- Speed levels are strongly shared between close neighbours. Part of this comes from the common
  daily cycle.
- *Changes* over 5 minutes correlate only for sensors within about 1 km, because 5-minute
  readings are noisy.
- The correlation matrix (sensors ordered west to east) shows blocks of sensors on the same
  corridor.

**Implication.** Neighbour features should use the **nearest few sensors by road distance**, not
straight-line distance. We use the 3 nearest, at a median road distance of 1.13 km (interquartile range 0.71–1.71 km). Most of their value
should lie in the current state ("is the next sensor already slow?") rather than in noisy short-term
changes. The model therefore gets the neighbours' current mean speed and the gap to it as the main
neighbour features, plus one smoothed 15-minute change; SHAP later confirms the current speed carries
more weight (`docs/methodology.md` §9).
Congestion propagation is studied more carefully in Phase 5 with lagged correlation on the
directed road graph.

## 9. Distribution of traffic speed over space
![geographic](figures/metr_la_geographic.png)

Slow sensors are not spread at random. They cluster along the **south-eastern corridor towards
downtown Los Angeles**, roughly 34.05–34.10 N and 118.30–118.22 W, where many sensors average
20–35 mph at peak. A second group sits on the central east–west corridor near 34.15 N. Sensors in
the north-east and the far west keep close to free-flow speed even at peak.

**Implication.** Congestion forms spatial hotspots. Phase 5 tests this formally with density-based
clustering of hotspot sensors. The interactive map in the dashboard is the main way to explore it.

## 10. Locations with consistently high congestion

These are the lowest weekday-peak mean speeds, also shown in figure 5:

| Sensor | Peak mean (mph) | Off-peak mean (mph) |
|--------|-----------------|---------------------|
| 716339 | 18.6 | 45.2 |
| 717458 | 22.4 | 48.3 |
| 718045 | 24.8 | 54.2 |
| 716955 | 25.6 | 41.7 |
| 717461 | 25.8 | 51.6 |
| 771667 | 27.3 | 31.7 |
| 773023 | 28.3 | 40.7 |
| 717453 | 29.1 | 48.9 |
| 717462 | 29.6 | 55.5 |
| 771673 | 29.8 | 33.4 |

The `7174xx`/`7163xx` sensors are recurrent-peak sites with off-peak speeds near 50 mph. The
`7716xx` sensors are slow at all hours.

**Implication.** These sensors are the most useful targets for forecasting. They are also where a
persistence baseline ("speed stays as it is") will look deceptively good during long stable jams
and fail at the start and end of a jam. We check this in model evaluation.

---

## Summary for modelling
1. Speed is mostly free-flow with a heavy slow tail. We evaluate overall, at peak, and by
   congestion category.
2. Time of day, weekday versus weekend, and the holiday flag carry most of the predictable
   structure. Month does not.
3. Each sensor has its own baseline, so we use relative congestion levels plus sensor identity and
   historical-average features.
4. Nearby sensors by road distance share state, so we use neighbour features from the 3 nearest.
5. Missing data comes in long, non-random outage blocks, concentrated in the test period. We use
   short past-only imputation, never impute targets, and report the observed coverage.
