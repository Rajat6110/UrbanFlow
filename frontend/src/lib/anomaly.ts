import type { AnomalyCategory, Severity } from "../types/api";

export const CATEGORY: Record<AnomalyCategory, { label: string; color: string; meaning: string }> = {
  traffic: { label: "Network slowdown", color: "#257de0", meaning: "Neighbouring sensors deviated in the same direction, consistent with real traffic." },
  local: { label: "Single-sensor deviation", color: "#f47230", meaning: "Only this sensor deviated and there is no fault signature: a local incident or an undetected sensor problem." },
  sensor_fault: { label: "Sensor fault", color: "#00b894", meaning: "Physically implausible readings: a sudden spike that reverses at the next reading, or a value stuck for two hours or more." },
};
export const SEVERITY_LABEL: Record<Severity, string> = { high: "High, 3 of 3 detectors", medium: "Medium, 2 of 3", low: "Low, 1 of 3 or fault rule only" };
