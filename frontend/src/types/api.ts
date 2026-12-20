// Mirrors backend/app responses. Timestamps are naive local (Los Angeles) ISO strings.
export type Level = "Free flow" | "Moderate" | "Heavy" | "Severe";
export type Horizon = 15 | 30 | 60;

export interface Health {
  status: "ok" | "degraded";
  dataset: string;
  artifacts_loaded: boolean;
  missing_artifacts: string[];
  data_period: { start: string; end: string } | null;
  latest_recorded: string | null;
  models: string[];
}

export interface TrendPoint { timestamp: string; speed: number | null; typical: number | null }

export interface Overview {
  dataset: string;
  label: string;
  latest_timestamp: string;
  n_sensors: number;
  observed_sensors: number;
  network_mean_speed: number;
  congestion_distribution: Record<Level | "No data", number>;
  most_congested_now: {
    sensor_id: string; speed: number; free_flow: number; ratio: number; level: Level | null;
    latitude: number; longitude: number; share_heavy_severe_peak: number | null;
  }[];
  chronic_hotspots: Hotspot[];
  trend_24h: TrendPoint[];
  predicted_30min: { model: string; target_time: string; distribution: Record<Level | "No data", number>; network_mean_speed: number };
  recent_anomalies: { timestamp: string; sensor_id: string; category: AnomalyCategory; severity: Severity; direction: string; mean_speed: number | null; expected_speed: number | null }[];
  anomaly_counts: Record<string, number>;
}

export interface Hotspot {
  sensor_id: string; rank: number; peak_ratio_mean: number; share_heavy_severe: number;
  share_heavy_severe_peak: number; free_flow: number; is_hotspot: boolean; cluster: number;
  latitude: number; longitude: number;
}

export interface SensorItem {
  sensor_id: string; latitude: number; longitude: number; mean: number; std: number; p05: number;
  missing_pct: number; peak_mean: number; offpeak_mean: number; peak_drop: number;
  peak_ratio_mean: number; share_heavy_severe: number; share_heavy_severe_peak: number;
  free_flow: number; is_hotspot: boolean; rank: number; cluster: number;
  latest_speed: number | null; latest_level: Level | null; latest_timestamp: string;
}

export interface SensorDetail {
  sensor_id: string; latitude: number; longitude: number;
  properties: Record<string, number | string | boolean | null>;
  latest: { timestamp: string; speed: number | null; level: Level | null };
  hourly_profile: { hour: number; weekday: number | null; weekend: number | null }[];
  neighbours: { sensor_id: string; latitude: number; longitude: number; latest_speed: number | null; latest_level: Level | null }[];
  model_metrics: { sensor_id: string; horizon: number; model: string; mae: number; rmse: number; n: number }[];
  anomalies: { total: number; by_category: Record<string, number> };
  note: string;
}

export interface HistoryResponse {
  sensor_id: string | null; start: string; end: string; resample: string; typical_definition: string;
  points: { timestamp: string; speed: number | null; coverage: number; typical: number | null }[];
}

export interface Analytics {
  hourly_profile: { hour: number; mean: number; p10: number; p90: number }[];
  day_hour: { dow: number; hour: number; mean_speed: number | null }[];
  weekday_weekend: { time_of_day: string; weekday: number; weekend: number }[];
  daily_series: { date: string; mean: number; min_hourly: number }[];
  missingness_hourly: { timestamp: string; missing_share: number }[];
  stats: Record<string, unknown>;
  sensor_ranking: { sensor_id: string; mean: number; peak_mean: number; offpeak_mean: number; peak_drop: number; missing_pct: number }[];
  neighbour_correlation: { from: string; to: string; distance_m: number; corr: number; corr_level: number }[];
  congestion_timeline: ({ timestamp: string } & Record<Level, number | null>)[];
}

export interface CongestionSnapshot {
  timestamp: string;
  definition: { levels: Level[]; ratio_lower_bounds: number[]; note: string };
  counts: Record<string, number>;
  sensors: { sensor_id: string; latitude: number; longitude: number; speed: number | null; free_flow: number; ratio: number | null; level: Level | null; level_code: number }[];
}

export interface Contribution { feature: string; label: string; group: string; value: number | null; shap: number }

export interface Forecast {
  sensor_id: string; horizon_minutes: number; as_of: string; target_time: string;
  current_speed: number | null; current_level: Level | null; current_reading_imputed: boolean;
  predictions: Record<string, number>; primary_model: string; actual: number | null;
  origin_split: "train" | "val" | "test" | "embargo" | null;
  congestion: { free_flow_speed: number; predicted_level: Level | null; probabilities: Record<Level, number>; probability_method: string };
  history: { timestamp: string; speed: number | null; is_future: boolean }[];
  explanation: { base_value: number; prediction: number; contributions: Contribution[]; groups: { group: string; shap: number }[] } | null;
}

export type AnomalyCategory = "traffic" | "local" | "sensor_fault";
export type Severity = "low" | "medium" | "high";

export interface AnomalyItem {
  timestamp: string; sensor_id: string; mean_speed: number | null; expected_speed: number | null;
  z_mean: number | null; z_min: number | null; nbr_z_mean: number | null; max_abs_change: number | null;
  iforest_score: number; lof_score: number; stat_flag: boolean; iforest_flag: boolean; lof_flag: boolean;
  methods_flagged: number; fault_types: string; direction: "slowdown" | "speed-up";
  category: AnomalyCategory; severity: Severity; latitude: number; longitude: number;
}

export interface AnomalyList { total: number; returned: number; items: AnomalyItem[] }

export interface AnomalySummary {
  n_events: number;
  by_category: Record<string, number>;
  by_severity: Record<string, number>;
  by_direction: Record<string, number>;
  fault_types: Record<string, number>;
  sensor_hours_evaluated: number;
  method: string;
  daily: ({ date: string } & Partial<Record<AnomalyCategory, number>>)[];
  top_sensors: { sensor_id: string; events: number; high: number; mean_z: number; latitude: number; longitude: number }[];
  by_hour: ({ hour: number } & Partial<Record<AnomalyCategory, number>>)[];
}

export interface Metrics { mae: number; rmse: number; mape: number; mape_excluded_frac: number; smape: number; r2: number; n: number }

export interface Performance {
  split: Record<string, string>;
  horizons: Record<string, Record<string, { val: Metrics; test: Metrics; test_segments: { all: Metrics; peak: Metrics; offpeak: Metrics } }>>;
  by_hour: Record<string, Record<string, Record<string, number>>>;
  walk_forward: { horizon: number; val_days: number; folds: { fold: number; train_end: string; val_start: string; val_end: string; models: Record<string, Metrics> }[]; summary: Record<string, { mae_mean: number; mae_std: number; rmse_mean: number }> } | null;
  timeseries_sample: { sensors: string[]; origin_every_steps: number; horizons: Record<string, Record<string, Metrics>> } | null;
  congestion_classification: Record<string, Record<string, { accuracy: number; macro_f1: number; recall_by_level: Record<Level, number | null>; confusion: number[][]; n: number } | Record<Level, number>>>;
  probability_calibration: Record<string, { brier: number; reliability: { bin: string; mean_confidence: number; accuracy: number; n: number }[] }>;
  training: { train_stride: number; rows: Record<string, Record<string, number>>; fit_seconds: Record<string, number>; xgboost_best_iteration: Record<string, number>; versions: Record<string, string>; git_sha: string | null };
  evaluation_rows_note: string;
}

export interface PredictionSeries {
  sensor_id: string; horizon_minutes: number; models: string[];
  points: ({ timestamp: string; target_time: string; sensor_id: string; y_true: number } & Record<string, number | string>)[];
  error_histogram: { bin_edges: number[]; counts: Record<string, number[]>; note: string };
}

export interface Explainability {
  base_value: number; n_rows: number; horizon: number; split: string;
  features: { feature: string; label: string; group: string; mean_abs_shap: number }[];
  groups: { group: string; mean_abs_shap: number }[];
  dependence: { feature: string; label: string; points: { x: number; shap: number }[] }[];
}

export interface TimeSpace {
  start: string; end: string; resample: string; timestamps: string[];
  sensors: { sensor_id: string; corridor_position: number; latitude: number; longitude: number }[];
  ratio: (number | null)[][];
  ordering: string;
}
