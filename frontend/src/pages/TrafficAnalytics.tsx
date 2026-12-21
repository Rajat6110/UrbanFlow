import { useEffect, useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DataNote } from "../components/DataNote";
import { DayHourHeatmap } from "../components/DayHourHeatmap";
import { KpiTile } from "../components/KpiTile";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, LoadingState } from "../components/States";
import { endLabel, useChartStyle } from "../components/charts";
import { useApi } from "../hooks/useApi";
import { formatDate, formatSpeed, LEVELS, levelColor } from "../lib/format";
import { api } from "../services/api";
import type { SensorDetail } from "../types/api";


export function TrafficAnalytics() {
  const chart = useChartStyle();
  const colors = chart.colors;
  const COMPARE_COLORS = [colors.series.xgboost, colors.series.persistence, colors.series.linear];
  const a = useApi(() => api.analytics(), []);
  const d = a.data;
  const [picked, setCompare] = useState<string[] | null>(null);
  const compare = useMemo(() => picked ?? (d && d.sensor_ranking.length >= 2
    ? [d.sensor_ranking[0].sensor_id, d.sensor_ranking[d.sensor_ranking.length - 1].sensor_id] : []), [picked, d]);
  const [profiles, setProfiles] = useState<Record<string, SensorDetail>>({});

  useEffect(() => {
    compare.filter((id) => !profiles[id]).forEach((id) => api.sensor(id).then((p) => setProfiles((x) => ({ ...x, [id]: p }))).catch(() => undefined));
  }, [compare, profiles]);

  const compareData = useMemo(() => Array.from({ length: 24 }, (_, h) => {
    const row: Record<string, number | null> = { hour: h };
    compare.forEach((id) => { row[id] = profiles[id]?.hourly_profile.find((x) => x.hour === h)?.weekday ?? null; });
    return row;
  }), [compare, profiles]);

  const dailyLevels = useMemo(() => {
    if (!d) return [];
    const by = new Map<string, { n: number } & Record<string, number>>();
    d.congestion_timeline.forEach((r) => {
      const k = r.timestamp.slice(0, 10);
      const cur = by.get(k) ?? ({ n: 0, "Free flow": 0, Moderate: 0, Heavy: 0, Severe: 0 } as { n: number } & Record<string, number>);
      if (r["Free flow"] != null) { LEVELS.forEach((l) => { cur[l] += r[l] ?? 0; }); cur.n += 1; }
      by.set(k, cur);
    });
    return [...by.entries()].map(([date, v]) => ({ date, ...Object.fromEntries(LEVELS.map((l) => [l, v.n ? v[l] / v.n : null])) }));
  }, [d]);

  const st = d?.stats as Record<string, number> | undefined;
  return (
    <div>
      <PageHeader title="Traffic analytics" intro="How speed varies with the hour, the day and the location."
        about={<p>Aggregates cover the full recording, 1 March to 27 June 2012, and use observed readings only (missing readings are excluded, not filled).</p>} />
      {a.error && <ErrorState error={a.error} />}
      {!d ? (!a.error && <LoadingState />) : (
        <>
          <div className="mb-10 grid grid-cols-2 gap-y-6 md:grid-cols-4 md:divide-x md:divide-rule">
            <KpiTile size="lg" label="Weekday peak mean" value={formatSpeed(st?.network_peak_mean)} detail="07:00–10:00 and 16:00–19:00" />
            <KpiTile size="lg" label="Off-peak mean" value={formatSpeed(st?.network_offpeak_mean)} detail="all other hours" />
            <KpiTile size="lg" label="Weekday mean" value={formatSpeed(st?.weekday_mean)} />
            <KpiTile size="lg" label="Weekend mean" value={formatSpeed(st?.weekend_mean)} />
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title="Speed by hour of day" subtitle="All sensors and days. The band covers the middle 80% of readings.">
              <div className="h-64">
                <ResponsiveContainer>
                  <ComposedChart data={d.hourly_profile.map((h) => ({ ...h, band: [h.p10, h.p90] }))} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="hour" {...chart.axis} />
                    <YAxis {...chart.axis} unit=" mph" width={70} domain={[0, 75]} />
                    <Tooltip {...chart.tooltip} labelFormatter={(h) => `${String(h).padStart(2, "0")}:00`}
                      formatter={(v, n) => [Array.isArray(v) ? `${Number(v[0]).toFixed(1)} – ${Number(v[1]).toFixed(1)} mph` : formatSpeed(Number(v)), n]} />
                    <Area dataKey="band" name="10th–90th percentile" fill={colors.series.xgboost} fillOpacity={0.15} stroke="none" />
                    <Line dataKey="mean" name="Mean" stroke={colors.series.xgboost} strokeWidth={2} dot={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel title="Day and hour" subtitle="Mean network speed. Weekday evening peaks are the slowest periods.">
              <DayHourHeatmap cells={d.day_hour} />
            </Panel>
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title="Weekdays against weekends" subtitle="Network mean speed through the day.">
              <div className="h-64">
                <ResponsiveContainer>
                  <LineChart data={d.weekday_weekend} margin={{ top: 8, right: 76, bottom: 0, left: -12 }}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="time_of_day" {...chart.axis} interval={35} />
                    <YAxis {...chart.axis} unit=" mph" width={70} domain={["auto", "auto"]} />
                    <Tooltip {...chart.tooltip} formatter={(v) => formatSpeed(Number(v))} />
                    <Line dataKey="weekday" name="Weekday" stroke={colors.series.xgboost} strokeWidth={2} dot={false}
                      label={endLabel(d.weekday_weekend.length, "Weekday", colors.series.xgboost, 8)} />
                    <Line dataKey="weekend" name="Weekend" stroke={colors.series.persistence} strokeWidth={2} dot={false}
                      label={endLabel(d.weekday_weekend.length, "Weekend", colors.series.persistence, -8)} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel title="Compare sensors" subtitle="Weekday mean speed by hour. Pick up to three sensors."
              actions={
                <select aria-label="Add sensor to comparison" className="rounded border border-rule px-2 py-1 text-sm" value=""
                  onChange={(e) => e.target.value && setCompare([...compare.filter((x) => x !== e.target.value), e.target.value].slice(-3))}>
                  <option value="">Add a sensor</option>
                  {d.sensor_ranking.map((s) => <option key={s.sensor_id} value={s.sensor_id}>{s.sensor_id}</option>)}
                </select>}>
              <div className="h-56">
                <ResponsiveContainer>
                  <LineChart data={compareData} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="hour" {...chart.axis} />
                    <YAxis {...chart.axis} unit=" mph" width={70} domain={[0, 75]} />
                    <Tooltip {...chart.tooltip} formatter={(v, n) => [formatSpeed(Number(v)), `Sensor ${n}`]} labelFormatter={(h) => `${String(h).padStart(2, "0")}:00`} />
                    {compare.map((id, i) => <Line key={id} dataKey={id} stroke={COMPARE_COLORS[i]} strokeWidth={2} dot={false} />)}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap gap-3 text-sm">
                {compare.map((id, i) => (
                  <button key={id} onClick={() => setCompare(compare.filter((x) => x !== id))} className="flex items-center gap-1.5 rounded border border-rule px-2 py-0.5" aria-label={`Remove sensor ${id}`}>
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: COMPARE_COLORS[i] }} />{id} <span aria-hidden className="text-ink-3">×</span>
                  </button>
                ))}
              </div>
            </Panel>
          </div>

          <Panel className="mt-12" title="Congestion through the recording" subtitle="Daily share of sensor readings at each level (hours with readings only).">
            <div className="h-64">
              <ResponsiveContainer>
                <AreaChart data={dailyLevels} margin={{ top: 8, right: 12, bottom: 0, left: 4 }} stackOffset="expand">
                  <CartesianGrid {...chart.grid} />
                  <XAxis dataKey="date" {...chart.axis} tickFormatter={formatDate} minTickGap={40} />
                  <YAxis {...chart.axis} tickFormatter={(v) => `${Math.round(v * 100)}%`} width={50} />
                  <Tooltip {...chart.tooltip} formatter={(v, n) => [`${(Number(v) * 100).toFixed(1)}%`, n]} labelFormatter={(l) => formatDate(String(l))} />
                  {LEVELS.map((l) => <Area key={l} dataKey={l} stackId="1" stroke={colors.surface} strokeWidth={1} fill={levelColor(l)} fillOpacity={1} />)}
                  <Legend {...chart.legend} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2"><DataNote>Weekend days show as tall free-flow bands. Days with long data outages are averaged over fewer hours.</DataNote></div>
          </Panel>

          <Panel className="mt-12" title="Sensors with the slowest weekday peaks">
            <div className="max-h-96 overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-paper text-left text-ink-2"><tr className="border-b border-rule">
                  <th className="py-2 font-medium">Sensor</th><th className="py-2 text-right font-medium">Peak mean</th><th className="py-2 text-right font-medium">Off-peak mean</th><th className="py-2 text-right font-medium">Peak drop</th><th className="py-2 text-right font-medium">Missing</th></tr></thead>
                <tbody>
                  {d.sensor_ranking.map((s) => (
                    <tr key={s.sensor_id} className="border-b border-rule/70">
                      <td className="py-1.5">{s.sensor_id}</td><td className="py-1.5 text-right">{formatSpeed(s.peak_mean)}</td>
                      <td className="py-1.5 text-right">{formatSpeed(s.offpeak_mean)}</td><td className="py-1.5 text-right">{s.peak_drop.toFixed(1)} mph</td>
                      <td className="py-1.5 text-right">{s.missing_pct.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
