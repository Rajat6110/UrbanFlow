import { useEffect, useRef, useState } from "react";
import type { Level, TimeSpace } from "../types/api";
import { formatClock, formatDate, LEVEL_HEX } from "../lib/format";

const BANDS = [0.85, 0.65, 0.45];
function levelOf(r: number | null): Level | null {
  if (r == null) return null;
  return r >= BANDS[0] ? "Free flow" : r >= BANDS[1] ? "Moderate" : r >= BANDS[2] ? "Heavy" : "Severe";
}

/**
 * Time-space diagram: one row per sensor (ordered so road neighbours sit together), one column per
 * 15-minute interval, coloured by congestion level. Congestion waves appear as diagonal or vertical bands.
 */
export function TimeSpaceDiagram({ data, height = 300, onSelect }: { data: TimeSpace; height?: number; onSelect?: (sensorId: string) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [hover, setHover] = useState<{ x: number; y: number; row: number; col: number } | null>(null);
  const rows = data.sensors.length;
  const cols = data.timestamps.length;
  const AXIS = 22;

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth || 800);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const c = canvas.current;
    const ctx = c?.getContext?.("2d");
    if (!c || !ctx || !cols || !rows) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = width * dpr;
    c.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const cw = width / cols;
    const ch = (height - AXIS) / rows;
    for (let i = 0; i < rows; i++) {
      for (let j = 0; j < cols; j++) {
        const lv = levelOf(data.ratio[i][j]);
        ctx.fillStyle = lv ? LEVEL_HEX[lv] : "#e3e7eb";
        ctx.fillRect(j * cw, i * ch, Math.ceil(cw), Math.ceil(ch));
      }
    }
    // hour ticks
    ctx.fillStyle = "#5a6673";
    ctx.font = "11px 'Public Sans', sans-serif";
    ctx.textBaseline = "top";
    data.timestamps.forEach((t, j) => {
      if (t.endsWith(":00:00") && Number(t.slice(11, 13)) % 3 === 0) {
        ctx.fillRect(j * cw, height - AXIS, 1, 4);
        const label = t.slice(11, 13) === "00" ? formatDate(t) : formatClock(t);
        ctx.fillText(label, Math.min(j * cw + 3, width - 40), height - AXIS + 6);
      }
    });
  }, [data, width, height, rows, cols]);

  const onMove = (e: React.MouseEvent) => {
    const r = (e.target as HTMLElement).getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    const col = Math.floor((x / width) * cols);
    const row = Math.floor((y / (height - AXIS)) * rows);
    if (row < 0 || row >= rows || col < 0 || col >= cols) return setHover(null);
    setHover({ x, y, row, col });
  };

  const h = hover && { s: data.sensors[hover.row], t: data.timestamps[hover.col], r: data.ratio[hover.row][hover.col] };
  return (
    <div ref={wrap} className="relative">
      <canvas ref={canvas} style={{ width: "100%", height }} onMouseMove={onMove} onMouseLeave={() => setHover(null)}
        onClick={() => h && onSelect?.(h.s.sensor_id)} className={onSelect ? "cursor-pointer" : ""}
        role="img" aria-label={`Time-space diagram of congestion level for ${rows} sensors over ${cols} fifteen-minute intervals`} />
      {h && (
        <div className="pointer-events-none absolute z-10 rounded border border-rule bg-surface px-2.5 py-1.5 text-xs shadow-sm"
          style={{ left: Math.min(hover!.x + 12, width - 190), top: Math.max(hover!.y - 54, 0) }}>
          <div className="font-semibold">Sensor {h.s.sensor_id}</div>
          <div className="text-ink-2">{formatDate(h.t)}, {formatClock(h.t)}</div>
          <div>{h.r == null ? "No reading" : `${Math.round(h.r * 100)}% of free-flow speed, ${levelOf(h.r)}`}</div>
        </div>
      )}
    </div>
  );
}
