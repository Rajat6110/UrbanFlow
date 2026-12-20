import { Suspense, type ReactNode } from "react";
import type { RouteObject } from "react-router-dom";
import { LoadingState } from "./components/States";
import { AppLayout } from "./layouts/AppLayout";
import { NotFound } from "./pages/NotFound";
import { AnomalyMonitor, ForecastStudio, GeoIntelligence, LatestConditions, ModelPerformance, TrafficAnalytics } from "./pages/lazy";
import { Overview } from "./pages/Overview";

function page(el: ReactNode) {
  return <Suspense fallback={<LoadingState label="Loading page" />}>{el}</Suspense>;
}

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppLayout />,
    children: [
      { index: true, element: <Overview /> },
      { path: "latest", element: page(<LatestConditions />) },
      { path: "forecast", element: page(<ForecastStudio />) },
      { path: "map", element: page(<GeoIntelligence />) },
      { path: "analytics", element: page(<TrafficAnalytics />) },
      { path: "anomalies", element: page(<AnomalyMonitor />) },
      { path: "models", element: page(<ModelPerformance />) },
      { path: "*", element: <NotFound /> },
    ],
  },
];
