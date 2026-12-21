import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip as LTooltip } from "react-leaflet";
import { CongestionBadge } from "../components/CongestionBadge";
import { DataNote } from "../components/DataNote";
import { LevelLegend } from "../components/Legend";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { Segmented } from "../components/Segmented";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { formatPct, formatSpeed, formatTimestamp } from "../lib/format";
import { useTheme } from "../hooks/useTheme";
import { themeColors } from "../lib/theme";
import { api } from "../services/api";

const VIEWS = ["latest", "chronic", "anomalies"] as const;
type View = (typeof VIEWS)[number];
const VIEW_LABEL: Record<View, string> = { latest: "Latest reading", chronic: "Chronic congestion", anomalies: "Anomaly frequency" };

export function GeoIntelligence() {
  const { theme } = useTheme();
  const colors = themeColors(theme);
  // sequential single-hue ramp for magnitudes (low -> high), theme-specific steps
  const RAMP = colors.ramp;
  const ramp = (v: number, max: number) => RAMP[Math.min(RAMP.length - 1, Math.floor((v / (max || 1)) * RAMP.length))];
  const [params, setParams] = useSearchParams();
  const view = (params.get("view") as View) || "latest";
  const selected = params.get("sensor");
  const setMany = (kv: Record<string, string | null>) => {
    const p = new URLSearchParams(params);
    Object.entries(kv).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
    setParams(p, { replace: true });
  };
  const set = (k: string, v: string | null) => setMany({ [k]: v });
  const sensors = useApi(() => api.sensors(), []);
  const summary = useApi(() => api.anomalySummary(), []);
  const detail = useApi(() => selected ? api.sensor(selected) : Promise.resolve(null), [selected]);

  const anomalyCount = useMemo(() => {
    const m = new Map<string, number>();
    summary.data?.top_sensors.forEach((s) => m.set(s.sensor_id, s.events));
    return m;
  }, [summary.data]);
  const maxAnom = Math.max(1, ...anomalyCount.values());

  const s = useMemo(() => sensors.data ?? [], [sensors.data]);
  const center: [number, number] = s.length ? [s.reduce((a, x) => a + x.latitude, 0) / s.length, s.reduce((a, x) => a + x.longitude, 0) / s.length] : [34.13, -118.35];
  const colorOf = (x: (typeof s)[number]) => view === "latest" ? colors.levels[x.latest_level ?? "none"]
    : view === "chronic" ? ramp(x.share_heavy_severe_peak, 0.8) : (anomalyCount.has(x.sensor_id) ? ramp(anomalyCount.get(x.sensor_id)!, maxAnom) : colors.empty);
  const sel = s.find((x) => x.sensor_id === selected);
  const clusters = useMemo(() => {
    const m = new Map<number, number>();
    s.forEach((x) => { if (x.cluster >= 0) m.set(x.cluster, (m.get(x.cluster) ?? 0) + 1); });
    return m;
  }, [s]);

  return (
    <div>
      <PageHeader title="Geographic intelligence"
        intro="Where congestion sits across the Los Angeles detector network."
        about={<p>Every value is a measurement at one sensor point; nothing is interpolated onto the roads between them. Base map © OpenStreetMap contributors.</p>}>
        <Segmented label="Map colouring" options={VIEWS} value={view} onChange={(v) => set("view", v)} format={(v) => VIEW_LABEL[v]} />
      </PageHeader>
      {sensors.error && <ErrorState error={sensors.error} />}
      {!sensors.data ? (!sensors.error && <LoadingState />) : (
        <div className="grid gap-10 xl:grid-cols-[1fr_360px]">
          <Panel title={VIEW_LABEL[view]} subtitle={view === "latest" ? `Congestion level at ${formatTimestamp(s[0]?.latest_timestamp)}` : view === "chronic" ? "Share of weekday-peak readings at heavy or severe, 1 March to 27 June 2012. Ringed sensors belong to a hotspot cluster." : "Detected traffic and single-sensor anomaly events per sensor (top 15 sensors shaded)."}
            actions={view === "latest" ? <LevelLegend /> : (
              <div className="flex items-center gap-2 text-xs text-ink-2">Low{RAMP.map((c) => <span key={c} className="h-3 w-5 rounded-sm" style={{ background: c }} />)}High</div>)}>
            <div className="h-[600px] overflow-hidden rounded">
              <MapContainer center={center} zoom={11} scrollWheelZoom className="h-full w-full">
                <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" className="uf-basemap"
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
                {sel && detail.data?.neighbours.map((n) => (
                  <Polyline key={n.sensor_id} positions={[[sel.latitude, sel.longitude], [n.latitude, n.longitude]]} pathOptions={{ color: colors.accent, weight: 2, dashArray: "4 4" }} />
                ))}
                {s.map((x) => (
                  <CircleMarker key={x.sensor_id} center={[x.latitude, x.longitude]} radius={x.sensor_id === selected ? 10 : 6}
                    pathOptions={{ color: x.sensor_id === selected ? colors.ink : view === "chronic" && x.cluster >= 0 ? colors.levels.Severe : colors.surface, weight: x.sensor_id === selected || (view === "chronic" && x.cluster >= 0) ? 2.5 : 1.5, fillColor: colorOf(x), fillOpacity: 0.95 }}
                    eventHandlers={{ click: () => set("sensor", x.sensor_id) }}>
                    <LTooltip>
                      <strong>Sensor {x.sensor_id}</strong><br />
                      {view === "latest" ? `${formatSpeed(x.latest_speed)} (${x.latest_level ?? "no reading"})`
                        : view === "chronic" ? `${formatPct(x.share_heavy_severe_peak, 0)} of peak readings heavy or severe`
                        : `${anomalyCount.get(x.sensor_id) ?? "fewer"} anomaly events`}
                    </LTooltip>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>
            <div className="mt-3"><DataNote>Dashed lines join a selected sensor to its three nearest sensors by driving distance; they are drawn straight and do not trace the road.</DataNote></div>
          </Panel>
          <div className="space-y-5">
            <Panel title={sel ? `Sensor ${sel.sensor_id}` : "Select a sensor"}>
              {!sel ? <p className="text-sm text-ink-2">Select a dot on the map to see its readings and neighbours.</p> : (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                  <dt className="text-ink-2">Latest reading</dt><dd>{formatSpeed(sel.latest_speed)}</dd>
                  <dt className="text-ink-2">Level</dt><dd><CongestionBadge level={sel.latest_level} /></dd>
                  <dt className="text-ink-2">Free-flow speed</dt><dd>{formatSpeed(sel.free_flow)}</dd>
                  <dt className="text-ink-2">Weekday peak mean</dt><dd>{formatSpeed(sel.peak_mean)}</dd>
                  <dt className="text-ink-2">Off-peak mean</dt><dd>{formatSpeed(sel.offpeak_mean)}</dd>
                  <dt className="text-ink-2">Peak readings heavy or severe</dt><dd>{formatPct(sel.share_heavy_severe_peak, 0)}</dd>
                  <dt className="text-ink-2">Congestion rank</dt><dd>{sel.rank} of {s.length}{sel.cluster >= 0 ? `, hotspot cluster ${sel.cluster + 1}` : ""}</dd>
                  <dt className="text-ink-2">Missing readings</dt><dd>{sel.missing_pct.toFixed(1)}%</dd>
                  <dt className="text-ink-2">Coordinates</dt><dd>{sel.latitude.toFixed(4)}, {sel.longitude.toFixed(4)}</dd>
                </dl>
              )}
              {sel && detail.data && (
                <>
                  <h3 className="mt-4 text-sm font-semibold">Road neighbours now</h3>
                  <ul className="mt-1 divide-y divide-rule text-sm">
                    {detail.data.neighbours.map((n) => (
                      <li key={n.sensor_id} className="flex justify-between py-1.5">
                        <button className="text-shield hover:underline" onClick={() => set("sensor", n.sensor_id)}>{n.sensor_id}</button>
                        <span>{formatSpeed(n.latest_speed)}</span><CongestionBadge level={n.latest_level} />
                      </li>
                    ))}
                  </ul>
                  <Link className="mt-3 inline-block text-sm text-shield underline" to={`/forecast?sensor=${sel.sensor_id}`}>Forecast this sensor</Link>
                </>
              )}
            </Panel>
            <Panel title="Hotspot clusters" subtitle="Groups of at least three chronic hotspots within 2 km (DBSCAN).">
              {clusters.size === 0 ? <p className="text-sm text-ink-2">No clusters found.</p> : (
                <ul className="divide-y divide-rule text-sm">
                  {[...clusters.entries()].sort((a, b) => b[1] - a[1]).map(([c, n]) => {
                    const first = s.filter((x) => x.cluster === c).sort((a, b) => a.rank - b.rank)[0];
                    return (
                      <li key={c} className="flex justify-between py-1.5">
                        <span>Cluster {c + 1}: {n} sensor{n === 1 ? "" : "s"}</span>
                        <button className="text-shield hover:underline" onClick={() => setMany({ view: "chronic", sensor: first.sensor_id })}>Show {first.sensor_id}</button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
