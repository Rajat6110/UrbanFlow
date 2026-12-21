import { useState } from "react";
import { useTheme } from "../hooks/useTheme";
import { themeColors } from "../lib/theme";

const DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Mean speed by weekday and hour; darker cells are slower. Hover for the value. */
export function DayHourHeatmap({ cells }: { cells: { dow: number; hour: number; mean_speed: number | null }[] }) {
  const colors = themeColors(useTheme().theme);
  const RAMP = colors.ramp; // low -> high slowness
  const vals = cells.map((c) => c.mean_speed).filter((v): v is number => v != null);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  // slower = stronger colour, in both themes
  const color = (v: number | null) => v == null ? colors.empty : RAMP[Math.min(RAMP.length - 1, Math.floor(((hi - v) / (hi - lo || 1)) * RAMP.length))];
  const [hover, setHover] = useState<string | null>(null);
  return (
    <div>
      <div className="grid grid-cols-[2.5rem_repeat(24,minmax(0,1fr))] gap-[2px] text-xs" role="img" aria-label="Mean speed by day of week and hour">
        <span />
        {Array.from({ length: 24 }, (_, h) => <span key={h} className="text-center text-ink-2">{h % 3 === 0 ? h : ""}</span>)}
        {DOW.map((d, i) => (
          <div key={d} className="contents">
            <span className="self-center text-ink-2">{d}</span>
            {Array.from({ length: 24 }, (_, h) => {
              const c = cells.find((x) => x.dow === i && x.hour === h);
              const label = `${d} ${String(h).padStart(2, "0")}:00, ${c?.mean_speed?.toFixed(1) ?? "–"} mph`;
              return <span key={h} className="h-6 rounded-[2px]" style={{ background: color(c?.mean_speed ?? null) }} title={label}
                onMouseEnter={() => setHover(label)} onMouseLeave={() => setHover(null)} />;
            })}
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-ink-2">
        <span className="flex items-center gap-1">{hi.toFixed(0)} mph{RAMP.map((c) => <span key={c} className="h-3 w-4 rounded-sm" style={{ background: c }} />)}{lo.toFixed(0)} mph</span>
        <span aria-live="polite">{hover ?? "Hover a cell for its value"}</span>
      </div>
    </div>
  );
}
