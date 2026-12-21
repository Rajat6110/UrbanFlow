import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { DataNote } from "../components/DataNote";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { Segmented } from "../components/Segmented";
import { ErrorState, LoadingState } from "../components/States";
import { useChartStyle } from "../components/charts";
import { useApi } from "../hooks/useApi";
import { formatNumber, formatPct, formatTimestamp, LEVELS, MODEL_LABELS } from "../lib/format";
import { withAlpha } from "../lib/theme";
import { api } from "../services/api";
import type { Horizon, Metrics } from "../types/api";

const HORIZONS = [15, 30, 60] as const;
const ORDER = ["persistence", "moving_average", "historical_average", "linear", "random_forest", "xgboost"];
const label = (m: string) => MODEL_LABELS[m] ?? m;

export function ModelPerformance() {
  const chart = useChartStyle();
  const colors = chart.colors;
  const [h, setH] = useState<Horizon>(30);
  const perf = useApi(() => api.performance(), []);
  const shap = useApi(() => api.explainability(h), [h]);
  const [sensor] = useState("717462");
  const preds = useApi(() => api.predictions({ sensor_id: sensor, horizon_minutes: h }), [sensor, h]);
  const [dep, setDep] = useState(0);
  const p = perf.data;

  const rows = useMemo(() => {
    if (!p) return [];
    const hm = p.horizons[String(h)] ?? {};
    return ORDER.filter((m) => hm[m]).map((m) => ({ model: m, ...hm[m] }));
  }, [p, h]);
  const best = rows.length ? rows.reduce((a, b) => (b.test.mae < a.test.mae ? b : a)) : null;
  const persistence = rows.find((r) => r.model === "persistence");
  const bestBaseline = rows.filter((r) => ["persistence", "moving_average", "historical_average"].includes(r.model)).reduce<typeof rows[number] | null>((a, b) => (!a || b.test.mae < a.test.mae ? b : a), null);

  const maeByHorizon = useMemo(() => p ? HORIZONS.map((hz) => ({ horizon: `${hz} min`, ...Object.fromEntries(ORDER.filter((m) => p.horizons[String(hz)]?.[m]).map((m) => [m, p.horizons[String(hz)][m].test.mae])) })) : [], [p]);
  const byHour = useMemo(() => {
    const bh = p?.by_hour[String(h)];
    if (!bh) return [];
    return Array.from({ length: 24 }, (_, hr) => ({ hour: hr, ...Object.fromEntries(Object.entries(bh).map(([m, v]) => [m, v[String(hr)]])) }));
  }, [p, h]);
  const hist = useMemo(() => {
    const e = preds.data?.error_histogram;
    if (!e) return [];
    return e.bin_edges.slice(0, -1).map((lo, i) => ({ bin: lo + 1, xgboost: e.counts.xgboost?.[i], persistence: e.counts.persistence?.[i] }));
  }, [preds.data]);
  const cls = p?.congestion_classification[String(h)] as Record<string, { accuracy: number; macro_f1: number; recall_by_level: Record<string, number | null>; confusion: number[][]; n: number }> | undefined;
  const xgbCls = cls?.xgboost;
  const persCls = cls?.persistence;
  const ts = p?.timeseries_sample?.horizons[String(h)];

  const metricCell = (m: Metrics | undefined, k: keyof Metrics, digits = 2) => m ? formatNumber(m[k] as number, digits) : "–";

  return (
    <div>
      <PageHeader title="Model performance"
        intro="How accurately each model forecast the held-out test period, 4 to 27 June 2012."
        about={<p>All models were trained on 1 March to 23 May 2012, tuned on 23 May to 4 June and scored once on the test period. Every model is scored on the same rows. Errors are in mph.</p>}>
        <Segmented label="Forecast horizon" options={HORIZONS} value={h} onChange={setH} format={(v) => `${v} min`} />
      </PageHeader>
      {perf.error && <ErrorState error={perf.error} />}
      {!p ? (!perf.error && <LoadingState />) : (
        <>
          <Panel title={`Test-period accuracy, ${h}-minute forecasts`}
            subtitle={best && persistence && bestBaseline ? `${label(best.model)} has the lowest error: MAE ${best.test.mae.toFixed(2)} mph, ${formatPct(1 - best.test.mae / persistence.test.mae, 0)} below persistence${bestBaseline.model !== "persistence" ? ` and ${formatPct(1 - best.test.mae / bestBaseline.test.mae, 0)} below the best baseline, ${label(bestBaseline.model).toLowerCase()}` : ", the best baseline at this horizon"}.` : undefined}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-ink-2"><tr className="border-b border-rule">
                  <th className="py-2 font-medium">Model</th><th className="py-2 text-right font-medium">MAE</th><th className="py-2 text-right font-medium">RMSE</th>
                  <th className="py-2 text-right font-medium">MAPE</th><th className="py-2 text-right font-medium">R²</th><th className="py-2 text-right font-medium">MAE, peak hours</th>
                  <th className="py-2 text-right font-medium">MAE, validation</th></tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.model} className={`border-b border-rule/70 ${r.model === best?.model ? "font-semibold" : ""}`}>
                      <td className="py-1.5"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: colors.series[r.model] }} />{label(r.model)}{["persistence", "moving_average", "historical_average"].includes(r.model) && <span className="ml-1.5 text-xs font-normal text-ink-3">baseline</span>}</td>
                      <td className="py-1.5 text-right">{metricCell(r.test, "mae")}</td><td className="py-1.5 text-right">{metricCell(r.test, "rmse")}</td>
                      <td className="py-1.5 text-right">{metricCell(r.test, "mape", 1)}%</td><td className="py-1.5 text-right">{metricCell(r.test, "r2", 3)}</td>
                      <td className="py-1.5 text-right">{metricCell(r.test_segments.peak, "mae")}</td><td className="py-1.5 text-right">{metricCell(r.val, "mae")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3"><DataNote>{p.evaluation_rows_note} {rows[0] ? `${rows[0].test.n.toLocaleString()} test rows.` : ""} MAPE leaves out readings below 5 mph.</DataNote></div>
          </Panel>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title="Error grows with the horizon" subtitle="Test MAE by model and horizon.">
              <div className="h-64">
                <ResponsiveContainer>
                  <BarChart data={maeByHorizon} margin={{ top: 8, right: 12, bottom: 0, left: -12 }} barCategoryGap="22%" barGap={2}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="horizon" {...chart.axis} />
                    <YAxis {...chart.axis} unit=" mph" width={70} />
                    <Tooltip {...chart.tooltip} formatter={(v, n) => [`${Number(v).toFixed(2)} mph`, label(String(n))]} />
                    {ORDER.filter((m) => maeByHorizon[0] && m in maeByHorizon[0]).map((m) => <Bar key={m} dataKey={m} name={m} fill={colors.series[m]} radius={[3, 3, 0, 0]} />)}
                    <Legend {...chart.legendWith((v) => label(v))} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel title="Error by hour of day" subtitle={`Test MAE by the hour being forecast, ${h}-minute horizon.`}>
              <div className="h-64">
                <ResponsiveContainer>
                  <LineChart data={byHour} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="hour" {...chart.axis} />
                    <YAxis {...chart.axis} unit=" mph" width={70} />
                    <Tooltip {...chart.tooltip} labelFormatter={(x) => `${String(x).padStart(2, "0")}:00`} formatter={(v, n) => [`${Number(v).toFixed(2)} mph`, label(String(n))]} />
                    {["persistence", "historical_average", "xgboost"].map((m) => (
                      <Line key={m} dataKey={m} stroke={colors.series[m]} strokeWidth={2} dot={false} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap gap-4 text-sm text-ink-2">
                {["persistence", "historical_average", "xgboost"].map((m) => (
                  <span key={m} className="flex items-center gap-2"><span className="h-0.5 w-5" style={{ background: colors.series[m] }} />{label(m)}</span>
                ))}
              </div>
            </Panel>
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title="Walk-forward validation" subtitle={p.walk_forward ? `${p.walk_forward.folds.length} expanding-window folds of ${p.walk_forward.val_days} days before the test period, ${p.walk_forward.horizon}-minute horizon.` : "Not run."}>
              {p.walk_forward && (
                <table className="w-full text-sm">
                  <thead className="text-left text-ink-2"><tr className="border-b border-rule"><th className="py-2 font-medium">Model</th>
                    {p.walk_forward.folds.map((f) => <th key={f.fold} className="py-2 text-right font-medium">Fold {f.fold}</th>)}<th className="py-2 text-right font-medium">Mean ± sd</th></tr></thead>
                  <tbody>{Object.entries(p.walk_forward.summary).map(([m, s]) => (
                    <tr key={m} className="border-b border-rule/70"><td className="py-1.5">{label(m)}</td>
                      {p.walk_forward!.folds.map((f) => <td key={f.fold} className="py-1.5 text-right">{f.models[m]?.mae.toFixed(2)}</td>)}
                      <td className="py-1.5 text-right">{s.mae_mean.toFixed(2)} ± {s.mae_std.toFixed(2)}</td></tr>
                  ))}</tbody>
                </table>
              )}
              <div className="mt-3"><DataNote>MAE in mph on each fold’s validation week. A model is only trusted if it wins on every fold, not just on the single test period.</DataNote></div>
            </Panel>
            <Panel title="Classical time-series models" subtitle={p.timeseries_sample ? `SARIMA and Prophet on ${p.timeseries_sample.sensors.length} sample sensors, forecasts every ${p.timeseries_sample.origin_every_steps * 5} minutes in the test period, scored on the same points as the other models.` : "Not run yet."}>
              {ts ? (
                <table className="w-full text-sm">
                  <thead className="text-left text-ink-2"><tr className="border-b border-rule"><th className="py-2 font-medium">Model</th><th className="py-2 text-right font-medium">MAE</th><th className="py-2 text-right font-medium">RMSE</th><th className="py-2 text-right font-medium">Points</th></tr></thead>
                  <tbody>{Object.entries(ts).sort((a, b) => a[1].mae - b[1].mae).map(([m, v]) => (
                    <tr key={m} className="border-b border-rule/70"><td className="py-1.5">{label(m)}</td><td className="py-1.5 text-right">{v.mae.toFixed(2)}</td><td className="py-1.5 text-right">{v.rmse.toFixed(2)}</td><td className="py-1.5 text-right">{v.n.toLocaleString()}</td></tr>
                  ))}</tbody>
                </table>
              ) : <p className="text-sm text-ink-2">Run the pipeline step “ts” to add this comparison.</p>}
              <div className="mt-3"><DataNote>Prophet does not look at the latest reading, so it cannot react to a jam that has already started.</DataNote></div>
            </Panel>
          </div>

          <div className="mt-12 grid gap-10 xl:grid-cols-2">
            <Panel title={`Forecast against recorded speed, sensor ${sensor}`} subtitle="Last two days of the test period.">
              {preds.data ? (
                <div className="h-64">
                  <ResponsiveContainer>
                    <LineChart data={preds.data.points} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
                      <CartesianGrid {...chart.grid} />
                      <XAxis dataKey="target_time" {...chart.axis} tickFormatter={(t) => String(t).slice(11, 16)} minTickGap={50} />
                      <YAxis {...chart.axis} unit=" mph" width={70} domain={[0, 75]} />
                      <Tooltip {...chart.tooltip} labelFormatter={(l) => formatTimestamp(String(l))} formatter={(v, n) => [`${Number(v).toFixed(1)} mph`, n === "y_true" ? "Recorded" : label(String(n))]} />
                      <Line dataKey="y_true" name="y_true" stroke={colors.ink} strokeWidth={2} dot={false} />
                      <Line dataKey="xgboost" stroke={colors.series.xgboost} strokeWidth={1.5} dot={false} />
                      <Line dataKey="persistence" stroke={colors.series.persistence} strokeWidth={1.5} dot={false} />
                      <Legend {...chart.legendWith((v) => (v === "y_true" ? "Recorded" : label(v)))} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : <LoadingState />}
            </Panel>
            <Panel title="Error distribution" subtitle="Forecast minus recorded speed, all sensors, test period. Most errors are small; the tails are jams that start or clear suddenly.">
              <div className="h-64">
                <ResponsiveContainer>
                  <BarChart data={hist} margin={{ top: 8, right: 12, bottom: 0, left: -6 }} barGap={1}>
                    <CartesianGrid {...chart.grid} />
                    <XAxis dataKey="bin" {...chart.axis} unit=" mph" />
                    <YAxis {...chart.axis} scale="sqrt" width={64} tickFormatter={(v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : String(v))} />
                    <Tooltip {...chart.tooltip} labelFormatter={(b) => `${Number(b) - 1} to ${Number(b) + 1} mph`} formatter={(v, n) => [Number(v).toLocaleString(), label(String(n))]} />
                    <Bar dataKey="xgboost" fill={colors.series.xgboost} />
                    <Bar dataKey="persistence" fill={colors.series.persistence} />
                    <Legend {...chart.legendWith((v) => label(v))} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <DataNote>Vertical axis uses a square-root scale so the tails stay visible. Errors beyond ±30 mph are counted in the end bins.</DataNote>
            </Panel>
          </div>

          {xgbCls && (
            <Panel className="mt-12" title="Congestion level forecasts"
              subtitle={`Predicted level against recorded level, ${h}-minute horizon. XGBoost gets ${formatPct(xgbCls.accuracy, 1)} of levels right (macro F1 ${xgbCls.macro_f1.toFixed(2)})${persCls ? `; persistence gets ${formatPct(persCls.accuracy, 1)} (macro F1 ${persCls.macro_f1.toFixed(2)})` : ""}.`}>
              <div className="grid gap-6 lg:grid-cols-[auto_1fr]">
                <table className="text-sm" aria-label="Confusion matrix">
                  <thead><tr><th /><th colSpan={4} className="pb-1 text-center font-medium text-ink-2">Forecast level</th></tr>
                    <tr><th className="pr-2 text-left font-medium text-ink-2">Recorded</th>{LEVELS.map((l) => <th key={l} className="px-2 pb-1 font-medium">{l}</th>)}</tr></thead>
                  <tbody>{xgbCls.confusion.map((row, i) => {
                    const tot = row.reduce((a, b) => a + b, 0) || 1;
                    return (
                      <tr key={i}><th className="pr-2 text-left font-medium">{LEVELS[i]}</th>
                        {row.map((v, j) => <td key={j} className="px-1 py-0.5"><div className="rounded px-2 py-1.5 text-center" style={{ background: withAlpha(colors.accent, (v / tot) * 0.85), color: v / tot > 0.5 ? "white" : undefined }}>{formatPct(v / tot, 0)}</div></td>)}
                      </tr>
                    );
                  })}</tbody>
                </table>
                <div className="text-sm">
                  <p>Rows sum to 100%: each shows where recorded readings at that level were forecast. The diagonal is correct.</p>
                  <ul className="mt-3 space-y-1">{LEVELS.map((l) => <li key={l}>Recall for {l.toLowerCase()}: <strong>{formatPct(xgbCls.recall_by_level[l], 0)}</strong>{persCls ? <span className="text-ink-2"> (persistence {formatPct(persCls.recall_by_level[l], 0)})</span> : null}</li>)}</ul>
                  {p.probability_calibration[String(h)] && <p className="mt-3 text-ink-2">Level probabilities: Brier score {p.probability_calibration[String(h)].brier.toFixed(3)} (0 is perfect). {p.probability_calibration[String(h)].reliability.filter((r) => r.n > 1000).slice(-1).map((r) => `When the top level was given ${formatPct(r.mean_confidence, 0)} probability, it was right ${formatPct(r.accuracy, 0)} of the time.`)}</p>}
                </div>
              </div>
            </Panel>
          )}

          <Panel className="mt-12" title="What drives the XGBoost forecasts" subtitle={shap.data ? `Average size of each input’s effect on the ${h}-minute forecast (SHAP values, ${shap.data.n_rows.toLocaleString()} test rows). Bigger means the input moves forecasts more.` : undefined}>
            {shap.error ? <ErrorState error={shap.error} /> : !shap.data ? <LoadingState /> : (
              <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
                <div>
                  <div className="h-80">
                    <ResponsiveContainer>
                      <BarChart data={shap.data.features.slice(0, 12)} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 0 }}>
                        <CartesianGrid stroke={colors.grid} horizontal={false} />
                        <XAxis type="number" {...chart.axis} tickFormatter={(v) => `${Number(v).toFixed(1)} mph`} />
                        <YAxis type="category" dataKey="label" {...chart.axis} tick={{ fill: colors.ink2, fontSize: 11.5 }} width={280} interval={0} />
                        <Tooltip {...chart.tooltip} formatter={(v) => [`${Number(v).toFixed(2)} mph`, "Mean |SHAP|"]} />
                        <Bar dataKey="mean_abs_shap" radius={[0, 3, 3, 0]}>
                          {shap.data.features.slice(0, 12).map((f, i) => <Cell key={f.feature} fill={i === dep ? colors.accent : colors.ramp[1]} cursor="pointer" onClick={() => setDep(Math.min(i, shap.data!.dependence.length - 1))} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <h3 className="mt-3 text-sm font-semibold">By type of input</h3>
                  <ul className="mt-1 space-y-1 text-sm">{shap.data.groups.map((g) => {
                    const tot = shap.data!.groups.reduce((a, b) => a + b.mean_abs_shap, 0);
                    return <li key={g.group} className="grid grid-cols-[13rem_1fr_3rem] items-center gap-2"><span>{g.group}</span><span className="h-2 rounded bg-paper"><span className="block h-2 rounded bg-shield" style={{ width: formatPct(g.mean_abs_shap / tot) }} /></span><span className="text-right">{formatPct(g.mean_abs_shap / tot, 0)}</span></li>;
                  })}</ul>
                </div>
                <div>
                  {shap.data.dependence[dep] && (
                    <>
                      <h3 className="text-sm font-semibold">How “{shap.data.dependence[dep].label}” changes the forecast</h3>
                      <p className="text-sm text-ink-2">Each dot is one test forecast: the input’s value (across) and how many mph it added or removed (up). Select a bar to switch input.</p>
                      <div className="mt-2 h-72">
                        <ResponsiveContainer>
                          <ScatterChart margin={{ top: 8, right: 12, bottom: 0, left: -6 }}>
                            <CartesianGrid {...chart.grid} />
                            <XAxis type="number" dataKey="x" {...chart.axis} name={shap.data.dependence[dep].label} domain={["auto", "auto"]} />
                            <YAxis type="number" dataKey="shap" {...chart.axis} unit=" mph" width={72} />
                            <ZAxis range={[14, 14]} />
                            <Tooltip {...chart.tooltip} formatter={(v) => Number(v).toFixed(2)} />
                            <Scatter data={shap.data.dependence[dep].points} fill={colors.series.xgboost} fillOpacity={0.45} />
                          </ScatterChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
            <div className="mt-3"><DataNote>SHAP splits each forecast into the model’s average plus one contribution per input. It explains what the model uses, not what causes traffic.</DataNote></div>
          </Panel>
        </>
      )}
    </div>
  );
}
