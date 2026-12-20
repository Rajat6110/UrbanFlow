import type { Level } from "../types/api";
import { LEVELS, levelColor } from "../lib/format";

type Dist = Record<Level | "No data", number>;

/** Horizontal stacked bar of sensor counts per congestion level, with a 2px surface gap between segments. */
export function LevelBar({ label, dist }: { label: string; dist: Dist }) {
  const total = Object.values(dist).reduce((a, b) => a + b, 0) || 1;
  const keys = [...LEVELS, "No data"] as (Level | "No data")[];
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm"><span>{label}</span><span className="text-ink-2">{total} sensors</span></div>
      <div className="flex h-5 gap-[2px] overflow-hidden rounded" role="img"
        aria-label={`${label}: ${keys.map((k) => `${k} ${dist[k] ?? 0}`).join(", ")}`}>
        {keys.map((k) => (dist[k] ?? 0) > 0 && (
          <div key={k} title={`${k}: ${dist[k]}`} className={k === "No data" ? "nodata-hatch" : ""}
            style={{ width: `${(100 * dist[k]) / total}%`, background: k === "No data" ? undefined : levelColor(k) }} />
        ))}
      </div>
      <div className="mt-1.5 grid grid-cols-5 text-xs text-ink-2">
        {keys.map((k) => <span key={k}><span className="font-semibold text-ink">{dist[k] ?? 0}</span> {k.toLowerCase()}</span>)}
      </div>
    </div>
  );
}
