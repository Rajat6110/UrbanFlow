import { Link, useNavigate } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CongestionBadge } from "../components/CongestionBadge";
import { DataNote } from "../components/DataNote";
import { KpiTile } from "../components/KpiTile";
import { LevelLegend } from "../components/Legend";
import { LevelBar } from "../components/LevelBar";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, LoadingState } from "../components/States";
import { TimeSpaceDiagram } from "../components/TimeSpaceDiagram";
import { axis, grid, tooltipStyle } from "../components/charts";
import { useApi } from "../hooks/useApi";
import { formatClock, formatPct, formatSpeed, formatTimestamp } from "../lib/format";
import { api } from "../services/api";

const CATEGORY_LABEL: Record<string, string> = { traffic: "Network slowdown", local: "Single-sensor deviation", sensor_fault: "Sensor fault" };

export function Overview() {
  const ov = useApi(() => api.overview(), []);
  const ts = useApi(() => api.timespace({ hours: 24 }), []);
  const nav = useNavigate();
  const o = ov.data;
  return (
    <div>
      <PageHeader title="Network overview"
        intro={o ? <>Conditions across {o.n_sensors} highway detectors up to the last recorded reading, {formatTimestamp(o.latest_timestamp)}. This is a historical dataset, so “now” means the end of the recording.</> : "Loading the network summary."} />
      {ov.error && <ErrorState error={ov.error} />}

      <Panel title="The last 24 recorded hours, sensor by sensor"
        subtitle="Each row is one detector, each column 15 minutes. Rows are ordered so that sensors close together on the road network sit next to each other, so a jam that spreads along a corridor shows as a band."
        actions={<LevelLegend />}>
        {ts.error ? <ErrorState error={ts.error} /> : ts.data ? (
          <TimeSpaceDiagram data={ts.data} height={320} onSelect={(id) => nav(`/forecast?sensor=${id}`)} />
        ) : <LoadingState />}
        <div className="mt-3"><DataNote>Colour shows speed as a share of each sensor’s own free-flow speed (project-defined levels). Grey cells had no reading. Select a cell to forecast that sensor.</DataNote></div>
      </Panel>

      {!o ? (!ov.error && <LoadingState />) : (
        <>
          <div className="mt-5 grid grid-cols-2 gap-x-6 gap-y-5 rounded-md border border-rule bg-surface p-5 md:grid-cols-4">
            <KpiTile label="Sensors monitored" value={o.n_sensors} detail={`${o.observed_sensors} reporting at the last reading`} />
            <KpiTile label="Network mean speed" value={formatSpeed(o.network_mean_speed)} detail={`at ${formatClock(o.latest_timestamp)}, sensor average`} />
            <KpiTile label="Forecast in 30 minutes" value={formatSpeed(o.predicted_30min.network_mean_speed)} detail="XGBoost, mean of all sensors" />
            <KpiTile label="Anomaly events detected" value={Object.values(o.anomaly_counts).reduce((a, b) => a + b, 0).toLocaleString()}
              detail={<Link className="text-shield underline" to="/anomalies">{(o.anomaly_counts.traffic ?? 0).toLocaleString()} network slowdowns</Link>} />
          </div>

          <div className="mt-5 grid gap-5 xl:grid-cols-[1.2fr_1fr]">
            <Panel title="Network speed, last 24 hours" subtitle="Mean of reporting sensors, against the typical speed for the same time of the week (training period).">
              <div className="h-60">
                <ResponsiveContainer>
                  <LineChart data={o.trend_24h} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                    <CartesianGrid {...grid} />
                    <XAxis dataKey="timestamp" {...axis} tickFormatter={formatClock} minTickGap={40} />
                    <YAxis {...axis} domain={["auto", "auto"]} unit=" mph" width={70} />
                    <Tooltip {...tooltipStyle} labelFormatter={(l) => formatTimestamp(String(l))} formatter={(v) => formatSpeed(Number(v))} />
                    <Line dataKey="typical" name="Typical" stroke="#8a94a0" strokeDasharray="4 3" strokeWidth={2} dot={false} />
                    <Line dataKey="speed" name="Recorded" stroke="#257de0" strokeWidth={2} dot={false} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex gap-5 text-sm text-ink-2">
                <span className="flex items-center gap-2"><span className="h-0.5 w-5 bg-[#257de0]" />Recorded</span>
                <span className="flex items-center gap-2"><span className="h-0 w-5 border-t-2 border-dashed border-ink-3" />Typical</span>
              </div>
            </Panel>
            <Panel title="Congestion now and in 30 minutes" subtitle="Number of sensors at each level.">
              <div className="space-y-5">
                <LevelBar label={`Recorded at ${formatClock(o.latest_timestamp)}`} dist={o.congestion_distribution} />
                <LevelBar label={`Forecast for ${formatClock(o.predicted_30min.target_time)} (XGBoost)`} dist={o.predicted_30min.distribution} />
              </div>
              <div className="mt-4"><DataNote>Sensors with no reading in the previous 30 minutes get no forecast.</DataNote></div>
            </Panel>
          </div>

          <div className="mt-5 grid gap-5 xl:grid-cols-3">
            <Panel title="Slowest sensors at the last reading">
              <ul className="divide-y divide-rule text-sm">
                {o.most_congested_now.slice(0, 8).map((s) => (
                  <li key={s.sensor_id} className="flex items-center justify-between py-2">
                    <Link to={`/forecast?sensor=${s.sensor_id}`} className="font-medium text-shield hover:underline">{s.sensor_id}</Link>
                    <span>{formatSpeed(s.speed, 0)} <span className="text-ink-2">of {s.free_flow.toFixed(0)}</span></span>
                    <CongestionBadge level={s.level} />
                  </li>
                ))}
              </ul>
            </Panel>
            <Panel title="Chronic hotspots" subtitle="Share of weekday peak readings at heavy or severe, whole period.">
              <ul className="divide-y divide-rule text-sm">
                {o.chronic_hotspots.slice(0, 8).map((s) => (
                  <li key={s.sensor_id} className="flex items-center justify-between gap-3 py-2">
                    <Link to={`/map?sensor=${s.sensor_id}`} className="font-medium text-shield hover:underline">{s.sensor_id}</Link>
                    <div className="h-1.5 flex-1 rounded bg-paper"><div className="h-1.5 rounded bg-severe" style={{ width: formatPct(s.share_heavy_severe_peak, 0) }} /></div>
                    <span className="w-12 text-right">{formatPct(s.share_heavy_severe_peak, 0)}</span>
                  </li>
                ))}
              </ul>
            </Panel>
            <Panel title="Recent anomalies" subtitle="Medium and high severity, newest first.">
              <ul className="divide-y divide-rule text-sm">
                {o.recent_anomalies.slice(0, 8).map((a) => (
                  <li key={`${a.timestamp}-${a.sensor_id}`} className="py-2">
                    <div className="flex justify-between"><span className="font-medium">{a.sensor_id}</span><span className="text-ink-2">{formatTimestamp(a.timestamp)}</span></div>
                    <div className="text-ink-2">{CATEGORY_LABEL[a.category]}, {a.severity} severity: {formatSpeed(a.mean_speed, 0)} against {formatSpeed(a.expected_speed, 0)} typical</div>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
