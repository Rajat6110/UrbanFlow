import type { Theme } from "../hooks/useTheme";
import type { Level } from "../types/api";

export interface ThemeColors {
  surface: string; paper: string; ink: string; ink2: string; ink3: string; rule: string;
  grid: string; axis: string; accent: string; nodata: string; empty: string;
  levels: Record<Level | "none", string>;
  series: Record<string, string>;
  ramp: string[]; // sequential, low -> high magnitude
}

// Categorical series slots from the validated reference palette; dark uses its dark steps.
const SERIES_LIGHT = { xgboost: "#257de0", persistence: "#f47230", linear: "#00b894", historical_average: "#a17a00",
  random_forest: "#6a4ce2", moving_average: "#ee7fac", sarima: "#008a17", prophet: "#ec4647" };
const SERIES_DARK = { xgboost: "#338ced", persistence: "#e76624", linear: "#00a888", historical_average: "#d28e05",
  random_forest: "#9887ef", moving_average: "#e24d8b", sarima: "#0aac23", prophet: "#eb6263" };

const COLORS: Record<Theme, ThemeColors> = {
  light: {
    surface: "#ffffff", paper: "#f3f5f7", ink: "#1b232c", ink2: "#5a6673", ink3: "#626d78", rule: "#dde2e7",
    grid: "#e6eaee", axis: "#b5bec8", accent: "#1c4f9c", nodata: "#b9c0c8", empty: "#e3e7eb",
    levels: { "Free flow": "#3a9e74", Moderate: "#e0b23a", Heavy: "#e07a2e", Severe: "#b8323a", none: "#b9c0c8" },
    series: SERIES_LIGHT,
    ramp: ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"],
  },
  dark: {
    surface: "#18212b", paper: "#10171f", ink: "#e8edf2", ink2: "#a9b4c0", ink3: "#8794a3", rule: "#2a3644",
    grid: "#243040", axis: "#3a4757", accent: "#7cb0ff", nodata: "#4a5563", empty: "#222c38",
    levels: { "Free flow": "#2f8a57", Moderate: "#fbb315", Heavy: "#f18a59", Severe: "#dc3c3d", none: "#4a5563" },
    series: SERIES_DARK,
    ramp: ["#1757ac", "#2370cd", "#338ced", "#6aabf1", "#b6d5f8"],
  },
};

export function themeColors(theme: Theme): ThemeColors {
  return COLORS[theme];
}

/** "#rrggbb" + alpha -> "rgba(r,g,b,a)" */
export function withAlpha(hex: string, a: number): string {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
