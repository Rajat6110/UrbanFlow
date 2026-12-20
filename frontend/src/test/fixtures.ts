// Compact, hand-written API fixtures for component tests only.
const ts = (h: number) => `2012-06-27T${String(h).padStart(2, "0")}:00:00`;
const metrics = { mae: 3, rmse: 5, mape: 8, mape_excluded_frac: 0.001, smape: 7, r2: 0.8, n: 100 };
const levels = { "Free flow": 150, Moderate: 30, Heavy: 15, Severe: 7, "No data": 5 };

export const fixtures: Record<string, unknown> = {
  "/health": { status: "ok", dataset: "metr-la", artifacts_loaded: true, missing_artifacts: [], data_period: { start: "2012-03-01T00:00:00", end: "2012-06-27T23:55:00" }, latest_recorded: "2012-06-27T23:55:00", models: ["persistence", "xgboost"] },
  "/overview": {
    dataset: "metr-la", label: "Latest recorded conditions (historical dataset, not live)", latest_timestamp: "2012-06-27T23:55:00",
    n_sensors: 207, observed_sensors: 202, network_mean_speed: 61.2, congestion_distribution: levels,
    most_congested_now: [{ sensor_id: "716339", speed: 21, free_flow: 60, ratio: 0.35, level: "Severe", latitude: 34.07, longitude: -118.23, share_heavy_severe_peak: 0.6 }],
    chronic_hotspots: [{ sensor_id: "716339", rank: 1, peak_ratio_mean: 0.4, share_heavy_severe: 0.3, share_heavy_severe_peak: 0.7, free_flow: 60, is_hotspot: true, cluster: 0, latitude: 34.07, longitude: -118.23 }],
    trend_24h: [{ timestamp: ts(1), speed: 60, typical: 61 }, { timestamp: ts(2), speed: 58, typical: 60 }],
    predicted_30min: { model: "xgboost", target_time: "2012-06-28T00:25:00", distribution: levels, network_mean_speed: 61 },
    recent_anomalies: [{ timestamp: ts(20), sensor_id: "717462", category: "traffic", severity: "high", direction: "slowdown", mean_speed: 20, expected_speed: 55 }],
    anomaly_counts: { traffic: 10, local: 5, sensor_fault: 2 },
  },
  "/sensors": [{ sensor_id: "716339", latitude: 34.07, longitude: -118.23, mean: 40, std: 15, p05: 10, missing_pct: 7, peak_mean: 18.6, offpeak_mean: 45.2, peak_drop: 26.6, peak_ratio_mean: 0.4, share_heavy_severe: 0.3, share_heavy_severe_peak: 0.7, free_flow: 60, is_hotspot: true, rank: 1, cluster: 0, latest_speed: 21, latest_level: "Severe", latest_timestamp: "2012-06-27T23:55:00" }],
  "/sensors/716339": { sensor_id: "716339", latitude: 34.07, longitude: -118.23, properties: { mean: 40, free_flow: 60, missing_pct: 7, share_heavy_severe_peak: 0.7, rank: 1 }, latest: { timestamp: "2012-06-27T23:55:00", speed: 21, level: "Severe" }, hourly_profile: [{ hour: 0, weekday: 60, weekend: 62 }], neighbours: [{ sensor_id: "717458", latitude: 34.08, longitude: -118.24, latest_speed: 30, latest_level: "Heavy" }], model_metrics: [{ sensor_id: "716339", horizon: 30, model: "xgboost", mae: 4, rmse: 6, n: 100 }], anomalies: { total: 3, by_category: { traffic: 3 } }, note: "Sensor-level" },
  "/traffic/history": { sensor_id: "716339", start: ts(0), end: ts(23), resample: "15min", typical_definition: "x", points: [{ timestamp: ts(1), speed: 50, coverage: 1, typical: 52 }] },
  "/traffic/analytics": {
    hourly_profile: Array.from({ length: 24 }, (_, h) => ({ hour: h, mean: 58, p10: 40, p90: 66 })),
    day_hour: Array.from({ length: 7 * 24 }, (_, i) => ({ dow: Math.floor(i / 24), hour: i % 24, mean_speed: 55 })),
    weekday_weekend: [{ time_of_day: "08:00", weekday: 50, weekend: 64 }],
    daily_series: [{ date: "2012-03-01T00:00:00", mean: 57, min_hourly: 50 }],
    missingness_hourly: [{ timestamp: ts(1), missing_share: 0.05 }],
    stats: { network_peak_mean: 50.1, network_offpeak_mean: 60.3, weekday_mean: 57.2, weekend_mean: 61.7 },
    sensor_ranking: [{ sensor_id: "716339", mean: 40, peak_mean: 18.6, offpeak_mean: 45.2, peak_drop: 26.6, missing_pct: 7 }],
    neighbour_correlation: [{ from: "a", to: "b", distance_m: 800, corr: 0.3, corr_level: 0.85 }],
    congestion_timeline: [{ timestamp: ts(1), "Free flow": 0.8, Moderate: 0.1, Heavy: 0.06, Severe: 0.04 }],
  },
  "/traffic/congestion": { timestamp: "2012-06-27T23:55:00", definition: { levels: ["Free flow", "Moderate", "Heavy", "Severe"], ratio_lower_bounds: [0.85, 0.65, 0.45], note: "Project-defined" }, counts: { "Free flow": 1 }, sensors: [{ sensor_id: "716339", latitude: 34.07, longitude: -118.23, speed: 21, free_flow: 60, ratio: 0.35, level: "Severe", level_code: 3 }] },
  "/traffic/timespace": { start: ts(0), end: ts(23), resample: "15min", timestamps: [ts(1), ts(2)], sensors: [{ sensor_id: "716339", corridor_position: 0, latitude: 34.07, longitude: -118.23 }], ratio: [[0.9, 0.4]], ordering: "x" },
  "/forecast": {
    sensor_id: "716339", horizon_minutes: 30, as_of: "2012-06-27T17:00:00", target_time: "2012-06-27T17:30:00", current_speed: 25, current_level: "Severe", current_reading_imputed: false,
    predictions: { xgboost: 27.5, persistence: 25 }, primary_model: "xgboost", actual: 29, origin_split: "train",
    congestion: { free_flow_speed: 60, predicted_level: "Severe", probabilities: { "Free flow": 0.05, Moderate: 0.1, Heavy: 0.25, Severe: 0.6 }, probability_method: "empirical" },
    history: [{ timestamp: "2012-06-27T16:55:00", speed: 26, is_future: false }, { timestamp: "2012-06-27T17:30:00", speed: 29, is_future: true }],
    explanation: { base_value: 58, prediction: 27.5, contributions: [{ feature: "lag_0", label: "Current speed", group: "Recent speed", value: 25, shap: -25 }], groups: [{ group: "Recent speed", shap: -25 }] },
  },
  "/anomalies": { total: 1, returned: 1, items: [{ timestamp: ts(20), sensor_id: "717462", mean_speed: 20, expected_speed: 55, z_mean: -6, z_min: -9, nbr_z_mean: -4, max_abs_change: 12, iforest_score: 0.7, lof_score: 3, stat_flag: true, iforest_flag: true, lof_flag: true, methods_flagged: 3, fault_types: "", direction: "slowdown", category: "traffic", severity: "high", latitude: 34.1, longitude: -118.3 }] },
  "/anomalies/summary": { n_events: 17, by_category: { traffic: 10, local: 5, sensor_fault: 2 }, by_severity: { high: 3, medium: 6, low: 8 }, by_direction: { slowdown: 15 }, fault_types: { spike: 2 }, sensor_hours_evaluated: 500000, method: "doc", daily: [{ date: "2012-03-01T00:00:00", traffic: 2, local: 1, sensor_fault: 0 }], top_sensors: [{ sensor_id: "717462", events: 5, high: 2, mean_z: -4, latitude: 34.1, longitude: -118.3 }], by_hour: [{ hour: 8, traffic: 3 }] },
  "/models/performance": {
    split: { train_end: "2012-05-23T06:10:00", val_start: "2012-05-23T07:10:00", val_end: "2012-06-04T03:45:00", test_start: "2012-06-04T04:45:00" },
    horizons: Object.fromEntries(["15", "30", "60"].map((h) => [h, Object.fromEntries(["persistence", "historical_average", "linear", "xgboost"].map((m) => [m, { val: metrics, test: metrics, test_segments: { all: metrics, peak: metrics, offpeak: metrics } }]))])),
    by_hour: { "30": { xgboost: { "8": 4 }, persistence: { "8": 5 } } },
    walk_forward: { horizon: 30, val_days: 7, folds: [{ fold: 1, train_end: "a", val_start: "b", val_end: "c", models: { xgboost: metrics, persistence: metrics } }], summary: { xgboost: { mae_mean: 3, mae_std: 0.1, rmse_mean: 5 }, persistence: { mae_mean: 4, mae_std: 0.1, rmse_mean: 6 } } },
    timeseries_sample: { sensors: ["716339"], origin_every_steps: 12, horizons: { "30": { sarima: metrics, prophet: metrics, xgboost: metrics, persistence: metrics } } },
    congestion_classification: { "30": { xgboost: { accuracy: 0.9, macro_f1: 0.7, recall_by_level: { "Free flow": 0.95, Moderate: 0.5, Heavy: 0.5, Severe: 0.8 }, confusion: [[10, 1, 0, 0], [1, 5, 1, 0], [0, 1, 4, 1], [0, 0, 1, 8]], n: 33 }, true_level_share: { "Free flow": 0.8, Moderate: 0.1, Heavy: 0.05, Severe: 0.05 } } },
    probability_calibration: { "30": { brier: 0.1, reliability: [{ bin: "(0.9, 1.0]", mean_confidence: 0.95, accuracy: 0.94, n: 100 }] } },
    training: { train_stride: 3, rows: { "30": { train: 1, val: 1, test: 1 } }, fit_seconds: {}, xgboost_best_iteration: { "30": 400 }, versions: { python: "3.13" }, git_sha: "abc" },
    evaluation_rows_note: "note",
  },
  "/models/performance/predictions": { sensor_id: "716339", horizon_minutes: 30, models: ["persistence", "xgboost"], points: [{ timestamp: ts(1), target_time: ts(1), sensor_id: "716339", y_true: 50, persistence: 48, xgboost: 49 }], error_histogram: { bin_edges: [-2, 0, 2], counts: { xgboost: [3, 4], persistence: [2, 5] }, note: "x" } },
  "/models/explainability": { base_value: 58, n_rows: 2000, horizon: 30, split: "test", features: [{ feature: "lag_0", label: "Current speed", group: "Recent speed", mean_abs_shap: 5 }], groups: [{ group: "Recent speed", mean_abs_shap: 6 }], dependence: [{ feature: "lag_0", label: "Current speed", points: [{ x: 20, shap: -20 }, { x: 65, shap: 5 }] }] },
};

export function mockFetch() {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input), "http://localhost");
    const path = url.pathname.replace(/^\/api/, "");
    const body = fixtures[path];
    if (body === undefined) return new Response(JSON.stringify({ detail: `no fixture for ${path}` }), { status: 404 });
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  });
}
