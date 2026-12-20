import { lazy } from "react";

// Pages other than the landing page load on demand (keeps Leaflet and heavier charts out of the first bundle).
export const LatestConditions = lazy(() => import("./LatestConditions").then((m) => ({ default: m.LatestConditions })));
export const ForecastStudio = lazy(() => import("./ForecastStudio").then((m) => ({ default: m.ForecastStudio })));
export const GeoIntelligence = lazy(() => import("./GeoIntelligence").then((m) => ({ default: m.GeoIntelligence })));
export const TrafficAnalytics = lazy(() => import("./TrafficAnalytics").then((m) => ({ default: m.TrafficAnalytics })));
export const AnomalyMonitor = lazy(() => import("./AnomalyMonitor").then((m) => ({ default: m.AnomalyMonitor })));
export const ModelPerformance = lazy(() => import("./ModelPerformance").then((m) => ({ default: m.ModelPerformance })));
