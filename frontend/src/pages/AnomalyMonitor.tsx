import { useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DataNote } from "../components/DataNote";
import { KpiTile } from "../components/KpiTile";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, LoadingState } from "../components/States";
import { useChartStyle } from "../components/charts";
import { useApi } from "../hooks/useApi";
import { formatDate, formatSpeed, formatTimestamp } from "../lib/format";
import { api } from "../services/api";
import { CATEGORY, SEVERITY_LABEL } from "../lib/anomaly";
import type { AnomalyCategory, Severity } from "../types/api";

export function AnomalyMonitor() {
  const chart = useChartStyle();
  const sum = useApi(() => api.anomalySummary(), []);
  const [category, setCategory] = useState<AnomalyCategory | "">("traffic");
  const [severity, setSeverity] = useState<Severity | "">("high");
  const [sensor, setSensor] = useState("");
  const list = useApi(() => api.anomalies({ category: category || undefined, severity: severity || undefined, sensor_id: sensor.trim() || undefined, limit: 200 }), [category, severity, sensor]);
  const s = sum.data;

  return (
    <div>
      <PageHeader title="Anomaly monitor"
        intro="Hours when a sensor behaved unlike its own normal pattern for that time of the week."
        about={<>
          <p>Three detectors vote on each sensor-hour: a robust deviation score, Isolation Forest and Local Outlier Factor. Each is tuned to flag about 1% of training hours. Severity is how many agree.</p>
          <p>Rules then sort events into network slowdowns, single-sensor deviations and sensor faults. METR-LA has no incident records, so these categories cannot be checked against ground truth.</p>
        </>} />
      {sum.error && <ErrorState error={sum.error} />}
      {!s ? (!sum.error && <LoadingState />) : (
        <>
          <div className="mb-10 grid grid-cols-2 gap-y-6 md:grid-cols-4 md:divide-x md:divide-rule">
            <KpiTile size="lg" label="Anomalous sensor-hours" value={s.n_events.toLocaleString()} detail={`of ${s.sensor_hours_evaluated.toLocaleString()} evaluated`} />
            {(Object.keys(CATEGORY) as AnomalyCategory[]).map((c) => (
              <KpiTile size="lg" key={c} label={CATEGORY[c].label} value={(s.by_category[c] ?? 0).toLocaleString()}
                detail={c === "sensor_fault" ? Object.entries(s.fault_types).map(([k, v]) => `${v.toLocaleString()} ${k}`).join(", ") : undefined} />
            ))}
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-[1.6fr_1fr]">
            <Panel title="Anomalies per day" subtitle="Stacked by category.">
              <div className="h-64">
                <ResponsiveContainer>
                  <BarChart data={s.daily} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="date" {...chart.axis} tickFormatter={formatDate} minTickGap={40} />
                    <YAxis {...chart.axis} width={50} />
                    <Tooltip {...chart.tooltip} labelFormatter={(l) => formatDate(String(l))} />
                    {(Object.keys(CATEGORY) as AnomalyCategory[]).map((c) => <Bar key={c} dataKey={c} name={CATEGORY[c].label} stackId="a" fill={CATEGORY[c].color} />)}
                    <Legend {...chart.legend} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel title="What the categories mean">
              <dl className="space-y-3 text-sm">
                {(Object.keys(CATEGORY) as AnomalyCategory[]).map((c) => (
                  <div key={c}><dt className="flex items-center gap-2 font-semibold"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: CATEGORY[c].color }} />{CATEGORY[c].label}</dt>
                    <dd className="mt-0.5 text-ink-2">{CATEGORY[c].meaning}</dd></div>
                ))}
              </dl>
              <div className="mt-4"><DataNote>METR-LA has no incident records, so these categories come from rules and cannot be checked against ground truth. Spikes are found using the following reading, so this is a review tool for past data, not a real-time alarm.</DataNote></div>
            </Panel>
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-[1.6fr_1fr]">
            <Panel title="Events" subtitle={list.data ? `${list.data.returned} shown of ${list.data.total.toLocaleString()} matching, newest first` : undefined}
              actions={
                <div className="flex flex-wrap gap-2 text-sm">
                  <select aria-label="Category" className="rounded border border-rule px-2 py-1" value={category} onChange={(e) => setCategory(e.target.value as AnomalyCategory | "")}>
                    <option value="">All categories</option>{(Object.keys(CATEGORY) as AnomalyCategory[]).map((c) => <option key={c} value={c}>{CATEGORY[c].label}</option>)}
                  </select>
                  <select aria-label="Severity" className="rounded border border-rule px-2 py-1" value={severity} onChange={(e) => setSeverity(e.target.value as Severity | "")}>
                    <option value="">All severities</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
                  </select>
                  <input aria-label="Sensor id" placeholder="Sensor id" value={sensor} onChange={(e) => setSensor(e.target.value)} className="w-28 rounded border border-rule px-2 py-1" />
                </div>}>
              {list.error ? <ErrorState error={list.error} /> : !list.data ? <LoadingState /> : (
                <div className="max-h-[480px] overflow-auto">
                  <table className="w-full text-sm">
                    <thead className="sticky top-0 bg-paper text-left text-ink-2"><tr className="border-b border-rule">
                      <th className="py-2 font-medium">Hour starting</th><th className="py-2 font-medium">Sensor</th><th className="py-2 font-medium">Category</th>
                      <th className="py-2 text-right font-medium">Speed</th><th className="py-2 text-right font-medium">Typical</th><th className="py-2 text-right font-medium" title="Mean robust z-score for the hour">Deviation</th><th className="py-2 pl-4 font-medium">Severity</th></tr></thead>
                    <tbody>
                      {list.data.items.map((a) => (
                        <tr key={`${a.timestamp}-${a.sensor_id}`} className="border-b border-rule/70">
                          <td className="py-1.5">{formatTimestamp(a.timestamp)}</td>
                          <td className="py-1.5"><Link className="text-shield hover:underline" to={`/forecast?sensor=${a.sensor_id}&as_of=${a.timestamp}`}>{a.sensor_id}</Link></td>
                          <td className="py-1.5"><span className="mr-1.5 inline-block h-2 w-2 rounded-sm" style={{ background: CATEGORY[a.category].color }} />{CATEGORY[a.category].label}{a.fault_types ? ` (${a.fault_types})` : ""}</td>
                          <td className="py-1.5 text-right">{formatSpeed(a.mean_speed, 0)}</td>
                          <td className="py-1.5 text-right">{formatSpeed(a.expected_speed, 0)}</td>
                          <td className="py-1.5 text-right" title="Mean robust z-score for the hour">{a.z_mean?.toFixed(1) ?? "–"}</td>
                          <td className="py-1.5 pl-4" title={SEVERITY_LABEL[a.severity]}>{a.severity}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {list.data.items.length === 0 && <p className="py-6 text-center text-sm text-ink-2">No events match these filters. Widen the category or severity.</p>}
                </div>
              )}
            </Panel>
            <Panel title="Sensors with most traffic anomalies" subtitle="Network slowdowns and single-sensor deviations.">
              <ul className="divide-y divide-rule text-sm">
                {s.top_sensors.slice(0, 12).map((t) => (
                  <li key={t.sensor_id} className="flex items-center justify-between py-1.5">
                    <button className="text-shield hover:underline" onClick={() => { setSensor(t.sensor_id); setCategory(""); setSeverity(""); }}>{t.sensor_id}</button>
                    <span>{t.events} events, {t.high} high</span>
                  </li>
                ))}
              </ul>
              <h3 className="mt-5 text-sm font-semibold">By hour of day</h3>
              <div className="mt-1 h-40">
                <ResponsiveContainer>
                  <BarChart data={s.by_hour} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                    <XAxis dataKey="hour" {...chart.axis} interval={2} />
                    <YAxis {...chart.axis} width={50} />
                    <Tooltip {...chart.tooltip} labelFormatter={(h) => `${String(h).padStart(2, "0")}:00`} />
                    {(Object.keys(CATEGORY) as AnomalyCategory[]).map((c) => <Bar key={c} dataKey={c} name={CATEGORY[c].label} stackId="a" fill={CATEGORY[c].color} />)}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
