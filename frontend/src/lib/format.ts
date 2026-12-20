import type { Level } from "../types/api";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function formatSpeed(v: number | null | undefined, digits = 1): string {
  return v == null || Number.isNaN(v) ? "No reading" : `${v.toFixed(digits)} mph`;
}

export function formatNumber(v: number | null | undefined, digits = 2): string {
  return v == null || Number.isNaN(v) ? "–" : v.toFixed(digits);
}

export function formatPct(v: number | null | undefined, digits = 1): string {
  return v == null || Number.isNaN(v) ? "–" : `${(v * 100).toFixed(digits)}%`;
}

/** Timestamps are naive local LA time; parse the string parts so the browser timezone never shifts them. */
export function parts(ts: string) {
  const [d, t = "00:00:00"] = ts.split("T");
  const [y, m, day] = d.split("-").map(Number);
  const [hh, mm] = t.split(":");
  return { y, m, day, hh, mm };
}

export function formatTimestamp(ts: string | null | undefined): string {
  if (!ts) return "–";
  const p = parts(ts);
  return `${p.day} ${MONTHS[p.m - 1]} ${p.y}, ${p.hh}:${p.mm}`;
}

export function formatDate(ts: string): string {
  const p = parts(ts);
  return `${p.day} ${MONTHS[p.m - 1]}`;
}

export function formatClock(ts: string): string {
  const p = parts(ts);
  return `${p.hh}:${p.mm}`;
}

export const LEVELS: Level[] = ["Free flow", "Moderate", "Heavy", "Severe"];

const LEVEL_VAR: Record<Level, string> = {
  "Free flow": "var(--color-free)",
  Moderate: "var(--color-moderate)",
  Heavy: "var(--color-heavy)",
  Severe: "var(--color-severe)",
};

export function levelColor(level: Level | null | undefined): string {
  return level ? LEVEL_VAR[level] : "var(--color-nodata)";
}

/** Hex values for canvas/SVG contexts that cannot read CSS variables (Leaflet). */
export const LEVEL_HEX: Record<Level | "none", string> = {
  "Free flow": "#3a9e74",
  Moderate: "#e0b23a",
  Heavy: "#e07a2e",
  Severe: "#b8323a",
  none: "#b9c0c8",
};

export const MODEL_LABELS: Record<string, string> = {
  persistence: "Persistence",
  moving_average: "Moving average",
  historical_average: "Historical average",
  linear: "Linear regression",
  random_forest: "Random forest",
  xgboost: "XGBoost",
  sarima: "SARIMA",
  prophet: "Prophet",
};

/** Fixed categorical order (validated palette): colour follows the model, never its rank. */
export const MODEL_COLORS: Record<string, string> = {
  xgboost: "#257de0",
  persistence: "#f47230",
  linear: "#00b894",
  historical_average: "#a17a00",
  random_forest: "#6a4ce2",
  moving_average: "#ee7fac",
  sarima: "#008a17",
  prophet: "#ec4647",
};
