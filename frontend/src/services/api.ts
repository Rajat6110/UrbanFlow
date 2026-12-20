import type {
  Analytics, AnomalyList, AnomalySummary, CongestionSnapshot, Explainability, Forecast, Health, Horizon,
  HistoryResponse, Overview, Performance, PredictionSeries, SensorDetail, SensorItem, TimeSpace,
} from "../types/api";

const BASE = import.meta.env.VITE_API_BASE ?? "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : body.detail?.message ?? JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

const qs = (p: Record<string, string | number | undefined | null>) => {
  const e = Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return e.length ? `?${new URLSearchParams(e.map(([k, v]) => [k, String(v)]))}` : "";
};

export const api = {
  health: () => request<Health>("/health"),
  overview: () => request<Overview>("/overview"),
  sensors: () => request<SensorItem[]>("/sensors"),
  sensor: (id: string) => request<SensorDetail>(`/sensors/${encodeURIComponent(id)}`),
  history: (p: { sensor_id?: string; start?: string; end?: string; resample?: "5min" | "15min" | "1h" }) =>
    request<HistoryResponse>(`/traffic/history${qs(p)}`),
  analytics: () => request<Analytics>("/traffic/analytics"),
  congestion: (timestamp?: string) => request<CongestionSnapshot>(`/traffic/congestion${qs({ timestamp })}`),
  timespace: (p: { end?: string; hours?: number } = {}) => request<TimeSpace>(`/traffic/timespace${qs(p)}`),
  forecast: (body: { sensor_id: string; horizon_minutes: Horizon; as_of?: string; models?: string[] }) =>
    request<Forecast>("/forecast", { method: "POST", body: JSON.stringify(body) }),
  anomalies: (p: { sensor_id?: string; category?: string; severity?: string; start?: string; end?: string; limit?: number }) =>
    request<AnomalyList>(`/anomalies${qs(p)}`),
  anomalySummary: () => request<AnomalySummary>("/anomalies/summary"),
  performance: () => request<Performance>("/models/performance"),
  predictions: (p: { sensor_id: string; horizon_minutes: Horizon; start?: string; end?: string }) =>
    request<PredictionSeries>(`/models/performance/predictions${qs(p)}`),
  explainability: (h: Horizon) => request<Explainability>(`/models/explainability${qs({ horizon_minutes: h })}`),
};
