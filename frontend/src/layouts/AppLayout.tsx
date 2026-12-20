import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { formatTimestamp } from "../lib/format";
import { api } from "../services/api";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/latest", label: "Latest conditions" },
  { to: "/forecast", label: "Forecasting studio" },
  { to: "/map", label: "Geographic intelligence" },
  { to: "/analytics", label: "Traffic analytics" },
  { to: "/anomalies", label: "Anomaly monitor" },
  { to: "/models", label: "Model performance" },
];

function Mark() {
  // A lane-divider motif: the product mark is a stretch of dashed lane line.
  return (
    <svg viewBox="0 0 40 40" aria-hidden className="h-8 w-8">
      <rect width="40" height="40" rx="7" fill="#2b3846" />
      <rect x="9" y="6" width="3" height="28" rx="1.5" fill="#f3f5f7" />
      <rect x="28" y="6" width="3" height="28" rx="1.5" fill="#f3f5f7" />
      {[7, 17, 27].map((y) => <rect key={y} x="18.5" y={y} width="3" height="6" rx="1.5" fill="#e0b23a" />)}
    </svg>
  );
}

export function AppLayout() {
  const health = useApi(() => api.health(), []);
  const [open, setOpen] = useState(false);
  const h = health.data;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[236px_1fr]">
      <aside className="bg-asphalt text-[#c9d1da]">
        <div className="lg:sticky lg:top-0 lg:max-h-screen lg:overflow-y-auto">
        <div className="flex items-center justify-between gap-3 px-5 py-4 lg:py-6">
          <div className="flex items-center gap-3">
            <Mark />
            <div>
              <div className="font-display text-lg font-bold leading-none text-white">UrbanFlow</div>
              <div className="mt-1 text-xs text-[#9aa6b2]">Los Angeles detector network</div>
            </div>
          </div>
          <button className="rounded px-2 py-1 text-sm text-white lg:hidden" aria-expanded={open} aria-controls="main-nav"
            onClick={() => setOpen((o) => !o)}>{open ? "Close" : "Menu"}</button>
        </div>
        <nav id="main-nav" aria-label="Main" className={`${open ? "block" : "hidden"} px-3 pb-4 lg:block`}>
          <ul className="space-y-0.5">
            {NAV.map((n) => (
              <li key={n.to}>
                <NavLink to={n.to} end={n.end} onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `block rounded-md border-l-[3px] px-3 py-2 text-[14px] ${isActive
                      ? "border-moderate bg-asphalt-2 font-semibold text-white"
                      : "border-transparent hover:bg-asphalt-2 hover:text-white"}`}>
                  {n.label}
                </NavLink>
              </li>
            ))}
          </ul>
          <div className="mt-6 border-t border-asphalt-2 px-3 pt-4 text-xs leading-relaxed text-[#9aa6b2]">
            {h?.data_period ? (
              <>
                <p>METR-LA loop detectors, speed in mph, every 5 minutes.</p>
                <p className="mt-2">Recorded {formatTimestamp(h.data_period.start).split(",")[0]} to {formatTimestamp(h.data_period.end).split(",")[0]}. Historical data, not a live feed.</p>
              </>
            ) : health.error ? <p>API unavailable</p> : <p>Connecting to API</p>}
          </div>
        </nav>
        </div>
      </aside>
      <main className="min-w-0 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <div className="mx-auto max-w-[1360px]">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
