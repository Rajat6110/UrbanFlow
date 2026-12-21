import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CongestionBadge } from "../components/CongestionBadge";
import { DataNote } from "../components/DataNote";
import { LevelBar } from "../components/LevelBar";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { formatNumber, formatPct, formatSpeed, formatTimestamp, LEVELS } from "../lib/format";
import { api } from "../services/api";
import type { Level } from "../types/api";

type SortKey = "ratio" | "speed" | "sensor_id";

export function LatestConditions() {
  const health = useApi(() => api.health(), []);
  const [when, setWhen] = useState<string>("");
  const snap = useApi(() => api.congestion(when || undefined), [when]);
  const [filter, setFilter] = useState<Level | "all">("all");
  const [sort, setSort] = useState<SortKey>("ratio");
  const s = snap.data;

  const rows = useMemo(() => {
    if (!s) return [];
    const r = s.sensors.filter((x) => filter === "all" || x.level === filter);
    return [...r].sort((a, b) => sort === "sensor_id" ? a.sensor_id.localeCompare(b.sensor_id)
      : ((a[sort] ?? Infinity) as number) - ((b[sort] ?? Infinity) as number));
  }, [s, filter, sort]);

  const dist = useMemo(() => {
    const d = { "Free flow": 0, Moderate: 0, Heavy: 0, Severe: 0, "No data": 0 } as Record<Level | "No data", number>;
    s?.sensors.forEach((x) => { d[x.level ?? "No data"] += 1; });
    return d;
  }, [s]);

  const period = health.data?.data_period;
  return (
    <div>
      <PageHeader title="Latest recorded conditions"
        intro="Speed and congestion level at every detector for one 5-minute reading."
        about={<p>The dataset ends on 27 June 2012, so the default view is the last recorded reading, not live traffic. Levels compare each reading with that sensor’s own free-flow speed (project-defined).</p>}>
        <label className="text-sm">
          <span className="block text-ink-2">Show another moment</span>
          <input type="datetime-local" step={300} className="mt-1 rounded border border-rule bg-surface px-2 py-1.5"
            min={period?.start.slice(0, 16)} max={period?.end.slice(0, 16)} value={when}
            onChange={(e) => setWhen(e.target.value ? `${e.target.value}:00` : "")} />
        </label>
      </PageHeader>
      {snap.error && <ErrorState error={snap.error} />}
      {!s ? (!snap.error && <LoadingState />) : (
        <>
          <Panel title={`Reading of ${formatTimestamp(s.timestamp)}`}>
            <LevelBar label="Sensors by congestion level" dist={dist} />
            <div className="mt-3"><DataNote>{s.definition.note} A sensor is free flowing at 85% of its free-flow speed or more, moderate from 65%, heavy from 45%, severe below that.</DataNote></div>
          </Panel>
          <Panel className="mt-12" title="Sensor readings" subtitle={`${rows.length} of ${s.sensors.length} sensors`}
            actions={
              <div className="flex flex-wrap gap-3 text-sm">
                <label>Level{" "}
                  <select className="ml-1 rounded border border-rule px-2 py-1" value={filter} onChange={(e) => setFilter(e.target.value as Level | "all")}>
                    <option value="all">All levels</option>
                    {LEVELS.map((l) => <option key={l}>{l}</option>)}
                  </select>
                </label>
                <label>Sort by{" "}
                  <select className="ml-1 rounded border border-rule px-2 py-1" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
                    <option value="ratio">Share of free-flow speed</option>
                    <option value="speed">Speed</option>
                    <option value="sensor_id">Sensor id</option>
                  </select>
                </label>
              </div>}>
            <div className="max-h-[560px] overflow-auto">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-paper text-ink-2">
                  <tr className="border-b border-rule">
                    <th className="py-2 pr-3 font-medium">Sensor</th><th className="py-2 pr-3 text-right font-medium">Speed</th>
                    <th className="py-2 pr-3 text-right font-medium">Free-flow speed</th><th className="py-2 pr-3 text-right font-medium">Share of free flow</th>
                    <th className="py-2 pr-3 font-medium">Level</th><th className="py-2 font-medium">Location</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.sensor_id} className="border-b border-rule/70">
                      <td className="py-1.5 pr-3"><Link className="text-shield hover:underline" to={`/forecast?sensor=${r.sensor_id}`}>{r.sensor_id}</Link></td>
                      <td className="py-1.5 pr-3 text-right">{formatSpeed(r.speed)}</td>
                      <td className="py-1.5 pr-3 text-right">{formatSpeed(r.free_flow)}</td>
                      <td className="py-1.5 pr-3 text-right">{formatPct(r.ratio, 0)}</td>
                      <td className="py-1.5 pr-3"><CongestionBadge level={r.level} /></td>
                      <td className="py-1.5 text-ink-2"><Link className="hover:underline" to={`/map?sensor=${r.sensor_id}`}>{formatNumber(r.latitude, 3)}, {formatNumber(r.longitude, 3)}</Link></td>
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
