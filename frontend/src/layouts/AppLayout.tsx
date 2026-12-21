import { NavLink, Outlet } from "react-router-dom";
import { ThemeToggle } from "../components/ThemeToggle";
import { useApi } from "../hooks/useApi";
import { formatTimestamp } from "../lib/format";
import { api } from "../services/api";

// Simple line icons, 20x20, stroke-based.
const ICONS: Record<string, string> = {
  overview: "M3 15h3V9H3v6Zm5 0h3V5H8v10Zm5 0h3v-8h-3v8Z",
  latest: "M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm0 3v4l3 2",
  forecast: "M3 14l4-4 3 3 6-6M12 7h4v4",
  map: "M3 5l4-2 6 2 4-2v12l-4 2-6-2-4 2V5Zm4-2v12m6-10v12",
  analytics: "M3 3v14h14M6 12l3-4 3 2 4-5",
  anomalies: "M10 3l8 14H2L10 3Zm0 5v4m0 2v.5",
  models: "M4 4h12v12H4zM4 9h12M9 4v12",
};

const NAV = [
  { to: "/", label: "Overview", short: "Overview", icon: "overview", end: true },
  { to: "/latest", label: "Latest conditions", short: "Latest", icon: "latest" },
  { to: "/forecast", label: "Forecasting studio", short: "Forecast", icon: "forecast" },
  { to: "/map", label: "Geographic intelligence", short: "Map", icon: "map" },
  { to: "/analytics", label: "Traffic analytics", short: "Analytics", icon: "analytics" },
  { to: "/anomalies", label: "Anomaly monitor", short: "Anomalies", icon: "anomalies" },
  { to: "/models", label: "Model performance", short: "Models", icon: "models" },
];

function Icon({ name, className = "h-5 w-5" }: { name: string; className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 20 20" className={className} fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <path d={ICONS[name]} />
    </svg>
  );
}

function Mark() {
  // A lane-divider motif: the product mark is a stretch of dashed lane line.
  return (
    <svg viewBox="0 0 40 40" aria-hidden className="h-8 w-8 flex-none">
      <rect width="40" height="40" rx="7" fill="#2b3846" />
      <rect x="9" y="6" width="3" height="28" rx="1.5" fill="#f3f5f7" />
      <rect x="28" y="6" width="3" height="28" rx="1.5" fill="#f3f5f7" />
      {[7, 17, 27].map((y) => <rect key={y} x="18.5" y={y} width="3" height="6" rx="1.5" fill="#e0b23a" />)}
    </svg>
  );
}

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <Mark />
      <div>
        <div className="font-display text-lg font-bold leading-none text-white">UrbanFlow</div>
        <div className="mt-1 text-xs text-rail-ink-2">Los Angeles detector network</div>
      </div>
    </div>
  );
}

export function AppLayout() {
  const health = useApi(() => api.health(), []);
  const h = health.data;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[248px_1fr]">
      {/* desktop rail */}
      <aside className="hidden bg-asphalt text-rail-ink lg:block">
        <div className="sticky top-0 flex h-screen flex-col overflow-y-auto px-3 py-6">
          <div className="px-2"><Brand /></div>
          <nav aria-label="Main" className="mt-8">
            <ul className="space-y-0.5">
              {NAV.map((n) => (
                <li key={n.to}>
                  <NavLink to={n.to} end={n.end}
                    className={({ isActive }) => `flex items-center gap-3 rounded-md border-l-[3px] px-3 py-2 text-[14px] ${isActive
                      ? "border-moderate bg-asphalt-2 font-semibold text-white" : "border-transparent hover:bg-asphalt-2 hover:text-white"}`}>
                    <Icon name={n.icon} className="h-4 w-4 flex-none opacity-80" />{n.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="mt-auto space-y-3 border-t border-asphalt-2 px-2 pt-4 text-xs leading-relaxed text-rail-ink-2">
            {h?.data_period ? (
              <p>METR-LA loop detectors, speed in mph every 5 minutes. Recorded {formatTimestamp(h.data_period.start).split(",")[0]} to {formatTimestamp(h.data_period.end).split(",")[0]}. Historical data, not a live feed.</p>
            ) : <p>{health.error ? "API unavailable" : "Connecting to API"}</p>}
            <ThemeToggle className="-ml-2.5" />
          </div>
        </div>
      </aside>

      {/* phone top bar */}
      <header className="flex items-center justify-between gap-3 bg-asphalt px-4 py-3 text-rail-ink lg:hidden">
        <div>
          <Brand />
          {/* the desktop rail's "not a live feed" note is hidden on phones, so say it here */}
          <p className="mt-1.5 pl-11 text-[11px] text-rail-ink-2">Recorded 2012 data, not live</p>
        </div>
        <ThemeToggle />
      </header>

      <main className="min-w-0 px-4 pb-28 pt-6 sm:px-6 lg:px-10 lg:pb-12 lg:pt-8">
        <div className="mx-auto max-w-[1400px]"><Outlet /></div>
      </main>

      {/* phone bottom navigation */}
      <nav aria-label="Sections" className="fixed inset-x-0 bottom-0 z-[1000] border-t border-asphalt-2 bg-asphalt/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden">
        <ul className="flex overflow-x-auto">
          {NAV.map((n) => (
            <li key={n.to} className="min-w-[3.3rem] flex-1">
              <NavLink to={n.to} end={n.end}
                className={({ isActive }) => `flex flex-col items-center gap-1 px-0.5 py-2 text-[10.5px] ${isActive ? "text-white" : "text-rail-ink-2"}`}>
                {({ isActive }) => (
                  <>
                    <span className={`rounded-full px-2.5 py-0.5 ${isActive ? "bg-asphalt-2" : ""}`}><Icon name={n.icon} /></span>
                    {n.short}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
