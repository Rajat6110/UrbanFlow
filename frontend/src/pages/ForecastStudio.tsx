import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from "recharts";
import { CongestionBadge } from "../components/CongestionBadge";
import { DataNote } from "../components/DataNote";
import { KpiTile } from "../components/KpiTile";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { Segmented } from "../components/Segmented";
import { SensorPicker } from "../components/SensorPicker";
import { ShapBars } from "../components/ShapBars";
import { ErrorState, LoadingState } from "../components/States";
import { useChartStyle } from "../components/charts";
import { useApi } from "../hooks/useApi";
import { formatClock, formatPct, formatSpeed, formatTimestamp, LEVELS, levelColor, MODEL_LABELS } from "../lib/format";
import { api } from "../services/api";
import type { Horizon } from "../types/api";

const HORIZONS = [15, 30, 60] as const;

export function ForecastStudio() {
  const cs = useChartStyle();
  const colors = cs.colors;
  const [params, setParams] = useSearchParams();
  const sensors = useApi(() => api.sensors(), []);
  const sensor = params.get("sensor") ?? "";
  const horizon = (Number(params.get("h")) || 30) as Horizon;
  const asOf = params.get("as_of") ?? "";
  const set = (k: string, v: string) => { const p = new URLSearchParams(params); if (v) p.set(k, v); else p.delete(k); setParams(p, { replace: true }); };

  useEffect(() => {
    if (!sensor && sensors.data?.length) set("sensor", [...sensors.data].sort((a, b) => a.rank - b.rank)[0].sensor_id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sensors.data, sensor]);

  const fc = useApi(() => sensor ? api.forecast({ sensor_id: sensor, horizon_minutes: horizon, as_of: asOf || undefined }) : Promise.resolve(null), [sensor, horizon, asOf]);
  const perf = useApi(() => sensor ? api.predictions({ sensor_id: sensor, horizon_minutes: horizon }) : Promise.resolve(null), [sensor, horizon]);
  const detail = useApi(() => sensor ? api.sensor(sensor) : Promise.resolve(null), [sensor]);
  const f = fc.data;

  const chart = useMemo(() => {
    if (!f) return [];
    const rows = f.history.map((p) => ({ t: p.timestamp, observed: p.is_future ? null : p.speed, after: p.is_future || p.timestamp === f.as_of ? p.speed : null }));
    return rows;
  }, [f]);
  const predPoints = f ? Object.entries(f.predictions).map(([m, v]) => ({ t: f.target_time, model: m, v })) : [];
  const models = f ? Object.keys(f.predictions) : [];
  const [shown, setShown] = useState<string[]>(["xgboost", "persistence", "historical_average"]);

  return (
    <div>
      <PageHeader title="Forecasting studio"
        intro="Pick a detector and a horizon to forecast its speed from any recorded moment."
        about={<>
          <p>Forecasts use only data recorded up to the chosen moment, so for past moments you can compare them with what actually happened.</p>
          <p>Models were trained on 1 March to 23 May 2012 and tuned on 23 May to 4 June. Only forecasts from 4 June onwards (the test period) show honest, out-of-sample errors.</p>
        </>} />
      <div className="mb-5 flex flex-wrap items-end gap-4 rounded-md border border-rule bg-surface p-4">
        {sensors.data && <SensorPicker sensors={sensors.data} value={sensor} onChange={(v) => set("sensor", v)} />}
        <div className="text-sm"><span className="mb-1 block text-ink-2">Horizon</span>
          <Segmented label="Forecast horizon" options={HORIZONS} value={horizon} onChange={(v) => set("h", String(v))} format={(v) => `${v} min`} />
        </div>
        <label className="text-sm"><span className="block text-ink-2">Forecast from</span>
          <input type="datetime-local" step={300} value={asOf.slice(0, 16)} onChange={(e) => set("as_of", e.target.value ? `${e.target.value}:00` : "")}
            className="mt-1 rounded border border-rule px-2 py-1.5" min="2012-03-02T00:00" max="2012-06-27T23:55" />
        </label>
        {asOf && <button className="text-sm text-shield underline" onClick={() => set("as_of", "")}>Use last recorded reading</button>}
      </div>
      {sensors.error && <ErrorState error={sensors.error} />}
      {fc.error && <ErrorState error={fc.error} />}
      {fc.loading && !f && !fc.error && <LoadingState label="Running models" />}
      {f && (
        <>
          {f.origin_split && f.origin_split !== "test" && (
            <div role="note" className="mb-5 rounded-md border border-moderate/60 bg-moderate/10 px-4 py-3 text-sm">
              <strong>{f.origin_split === "val" ? "This moment is inside the validation period" : f.origin_split === "train" ? "This moment is inside the training period" : "This moment is in the gap between data splits"}.</strong>{" "}
              The models {f.origin_split === "train" ? "were fitted on these readings" : "were tuned on these readings"}, so the errors shown here are in-sample and look better than real forecasts would.
              For an honest comparison pick a time from 4 June 2012 onwards (the test period).
            </div>
          )}
          <div className="grid gap-10 xl:grid-cols-[1.5fr_1fr]">
            <Panel title={`Sensor ${f.sensor_id}: ${horizon}-minute forecast from ${formatTimestamp(f.as_of)}`}
              subtitle="Recorded speed for the previous three hours. Dots show each model’s forecast for the target time.">
              <div className="h-72">
                <ResponsiveContainer>
                  <ComposedChart data={chart} margin={{ top: 8, right: 16, bottom: 0, left: -12 }}>
                    <CartesianGrid {...cs.grid} />
                    <XAxis dataKey="t" {...cs.axis} type="category" allowDuplicatedCategory={false} tickFormatter={formatClock} minTickGap={36} />
                    <YAxis {...cs.axis} domain={[0, 75]} unit=" mph" width={70} />
                    <Tooltip {...cs.tooltip} labelFormatter={(l) => formatTimestamp(String(l))} formatter={(v, n) => [formatSpeed(Number(v)), n]} />
                    <ReferenceLine x={f.as_of} stroke={colors.ink2} strokeDasharray="3 3" label={{ value: "forecast made", fontSize: 11, fill: colors.ink2, position: "insideTopRight", offset: 6 }} />
                    <ReferenceLine y={f.congestion.free_flow_speed} stroke={colors.levels["Free flow"]} strokeDasharray="2 4" label={{ value: "free flow", fontSize: 11, fill: colors.ink2, position: "insideBottomLeft" }} />
                    <Line dataKey="observed" name="Recorded" stroke={colors.ink} strokeWidth={2} dot={false} />
                    <Line dataKey="after" name="Recorded afterwards" stroke={colors.ink3} strokeWidth={2} strokeDasharray="4 3" dot={false} />
                    {predPoints.filter((p) => shown.includes(p.model)).map((p) => (
                      <Scatter key={p.model} name={MODEL_LABELS[p.model] ?? p.model} data={[{ t: p.t, v: p.v }]} dataKey="v" fill={colors.series[p.model]} shape="circle" />
                    ))}
                    
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
              <fieldset className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                <legend className="sr-only">Models on chart</legend>
                <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 bg-ink" />Recorded</span>
                <span className="flex items-center gap-1.5"><span className="w-5 border-t-2 border-dashed border-ink-3" />Recorded afterwards</span>
                {models.map((m) => (
                  <label key={m} className="flex items-center gap-1.5">
                    <input type="checkbox" checked={shown.includes(m)} onChange={() => setShown((s) => s.includes(m) ? s.filter((x) => x !== m) : [...s, m])} />
                    <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: colors.series[m] }} />{MODEL_LABELS[m] ?? m}
                  </label>
                ))}
              </fieldset>
            </Panel>
            <Panel title="Forecast summary">
              <div className="grid grid-cols-2 gap-5">
                <KpiTile label={`Recorded at ${formatClock(f.as_of)}`} value={formatSpeed(f.current_speed)} detail={<CongestionBadge level={f.current_level} />} />
                <KpiTile label={`XGBoost for ${formatClock(f.target_time)}`} value={formatSpeed(f.predictions[f.primary_model])} detail={<CongestionBadge level={f.congestion.predicted_level} />} />
                <KpiTile label="What actually happened" value={formatSpeed(f.actual)}
                  detail={f.actual == null ? "Not recorded (end of data or missing reading)" : `Error ${(f.predictions[f.primary_model] - f.actual).toFixed(1)} mph`} />
                <KpiTile label="Free-flow speed" value={formatSpeed(f.congestion.free_flow_speed)} detail="85th percentile, training period" />
              </div>
              <h3 className="mt-5 text-sm font-semibold">Chance of each congestion level at {formatClock(f.target_time)}</h3>
              <ul className="mt-2 space-y-1.5 text-sm">
                {LEVELS.map((l) => (
                  <li key={l} className="grid grid-cols-[6rem_1fr_3rem] items-center gap-2">
                    <span>{l}</span>
                    <span className="h-2.5 rounded bg-paper"><span className="block h-2.5 rounded" style={{ width: formatPct(f.congestion.probabilities[l]), background: levelColor(l) }} /></span>
                    <span className="text-right">{formatPct(f.congestion.probabilities[l], 0)}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-3"><DataNote>Based on how far XGBoost forecasts at this level missed during the validation period.</DataNote></div>
            </Panel>
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title="Model comparison for this forecast">
              <table className="w-full text-sm">
                <thead className="text-left text-ink-2"><tr className="border-b border-rule"><th className="py-2 font-medium">Model</th><th className="py-2 text-right font-medium">Forecast</th><th className="py-2 text-right font-medium">Error vs recorded</th><th className="py-2 text-right font-medium">Sensor test MAE</th></tr></thead>
                <tbody>
                  {models.map((m) => {
                    const mae = detail.data?.model_metrics.find((x) => x.model === m && x.horizon === horizon)?.mae;
                    return (
                      <tr key={m} className="border-b border-rule/70">
                        <td className="py-1.5"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: colors.series[m] }} />{MODEL_LABELS[m] ?? m}</td>
                        <td className="py-1.5 text-right">{formatSpeed(f.predictions[m])}</td>
                        <td className="py-1.5 text-right">{f.actual == null ? "–" : `${(f.predictions[m] - f.actual) >= 0 ? "+" : ""}${(f.predictions[m] - f.actual).toFixed(1)} mph`}</td>
                        <td className="py-1.5 text-right">{mae == null ? "–" : `${mae.toFixed(2)} mph`}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div className="mt-3"><DataNote>Sensor test MAE is the mean absolute error for this sensor over the whole test period (4–27 June 2012).</DataNote></div>
            </Panel>
            <Panel title="Why XGBoost forecast this speed"
              subtitle={f.explanation ? `The model starts from its average forecast of ${f.explanation.base_value.toFixed(1)} mph. Each bar shows how much one input moved this forecast.` : undefined}>
              {f.explanation ? (
                <>
                  <p className="mb-3 text-sm">
                    {f.explanation.groups.slice(0, 2).map((g, i) => (
                      <span key={g.group}>{i ? " " : ""}<strong>{g.group}</strong> {g.shap < 0 ? "lowered" : "raised"} the forecast by {Math.abs(g.shap).toFixed(1)} mph.</span>
                    ))}
                  </p>
                  <ShapBars items={f.explanation.contributions.slice(0, 8)} />
                </>
              ) : <p className="text-sm text-ink-2">No explanation available for this model.</p>}
            </Panel>
          </div>
        </>
      )}
      {perf.data && perf.data.points.length > 0 && (
        <Panel className="mt-12" title="Test-period track record for this sensor" subtitle={`Recorded speed and ${horizon}-minute forecasts over the last two days of the test period, plotted at the time being forecast.`}>
          <div className="h-64">
            <ResponsiveContainer>
              <ComposedChart data={perf.data.points} margin={{ top: 8, right: 16, bottom: 0, left: -12 }}>
                <CartesianGrid {...cs.grid} />
                <XAxis dataKey="target_time" {...cs.axis} tickFormatter={(t) => `${formatClock(t)}`} minTickGap={50} />
                <YAxis {...cs.axis} domain={[0, 75]} unit=" mph" width={70} />
                <Tooltip {...cs.tooltip} labelFormatter={(l) => formatTimestamp(String(l))} formatter={(v, n) => [formatSpeed(Number(v)), n]} />
                <Line dataKey="y_true" name="Recorded" stroke={colors.ink} strokeWidth={2} dot={false} />
                {["xgboost", "persistence"].filter((m) => perf.data!.models.includes(m)).map((m) => (
                  <Line key={m} dataKey={m} name={MODEL_LABELS[m]} stroke={colors.series[m]} strokeWidth={1.5} dot={false} />
                ))}
                <Legend {...cs.legend} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      )}
    </div>
  );
}
