# UrbanFlow — Design (approved 2026-12-20)

## Intent
Portfolio-grade urban traffic intelligence platform for a Data Scientist / ML Engineer:
real data, correct time-series methodology, honest metrics, and a polished dashboard.
Full requirements: the master project instruction given at session start.

## Verified data facts (Phase 1 recon)
- Source: DCRNN (Li et al., ICLR 2018, MIT licence). `metr-la.h5` and `pems-bay.h5` from the
  Google Drive folder linked in the DCRNN README; sensor coordinates and road distances from
  `data/sensor_graph/` in the same repo.
- METR-LA: 207 loop detectors, Los Angeles highways, 5-minute samples,
  2012-03-01 00:00 → 2012-06-27 23:55 (34,272 steps), no duplicate timestamps, no gaps.
- Only signal: **speed (mph)**, capped at 70. No volume, weather, or road attributes.
- Missing readings are encoded as **0** (8.11% of values); 2,148 timestamps are zero at every
  sensor (system-wide outage).
- The h5 files use the pandas 0.15 fixed format that current pandas cannot read; ingestion
  reads the PyTables nodes (`axis0`, `axis1`, `block0_values`) directly.
- PeMS-BAY uses a different HDF key/layout; the loader must detect this.

## Goals
- Phases 1–8 of the master instruction, built in order on METR-LA, one commit per phase.
- PeMS-BAY supported by the same ingestion + training pipeline through a dataset flag.

## Non-goals
- PeMS-BAY in the dashboard.
- DCRNN / graph neural networks (no GPU; 4 CPUs).
- Weather or volume enrichment (not in the data; would be fabrication or external enrichment).

## Anti-goals (failure even if it runs)
- Treating zeros as real stopped traffic.
- Random splits, future-looking imputation/scaling, or any leakage.
- Hardcoded or invented metrics; claiming a complex model wins without test evidence.
- Calling 2012 data "live".
- Presenting congestion thresholds as official standards.

## Approaches considered
1. **Offline pipeline + precomputed results + cached models served by FastAPI** (chosen).
   Heavy work (training, SHAP, anomalies, EDA aggregates) runs in reproducible scripts writing
   to `artifacts/`; the API loads models once at startup and computes forecasts on request.
2. API computes everything on request from raw data — slow, and couples DS to serving.
3. Database-first (Postgres holding all readings) — 7M rows add ops cost with no analytical
   gain for a static historical dataset; SQLite is enough for metadata if needed.

## Key decisions
- Missing data: zeros → NaN; outage flag; forward-fill limited to short gaps using past values
  only; model targets never imputed (rows with missing targets are dropped from evaluation).
- Splits: chronological 70/10/20 by timestamp; walk-forward folds inside train+val for model
  selection; scalers/thresholds fitted on train only.
- Horizons: 3, 6, 12 steps = 15/30/60 minutes.
- Models: historical average, persistence, moving average; Linear, Random Forest, XGBoost
  (global model across sensors with lag, rolling, temporal and neighbour features);
  SARIMA and Prophet on a documented sensor sample; optional small LSTM/GRU last.
- Congestion: speed ratio to each sensor's free-flow speed (high percentile of train-period
  speeds), bands documented as project-defined.
- Anomalies: Isolation Forest, LOF, rolling robust z-score; sensor-fault rules
  (stuck values, impossible jumps, isolated zeros) separated from network-consistent slowdowns.
- Explainability: SHAP TreeExplainer on XGBoost, global + local.
- Holidays: US federal calendar (Memorial Day 2012-05-28 falls in range).
- Raw data not committed; `scripts/download_data.py` with checksums.
- Stack: Python 3.13, pandas, numpy, scikit-learn, xgboost, statsmodels, prophet, shap,
  geopandas only if needed; FastAPI + Pydantic; React + TS + Vite + Tailwind + Recharts +
  React Leaflet; Docker Compose; pytest + vitest.

## Left to the builder
File-level structure within the suggested layout, chart choices, visual design details,
exact feature set tuned against validation results.
