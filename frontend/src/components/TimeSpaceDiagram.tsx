import { useEffect, useMemo, useRef, useState } from "react";
import { useTheme } from "../hooks/useTheme";
import { formatClock, formatDate } from "../lib/format";
import { themeColors } from "../lib/theme";
import { aggregateRows, rowGroupFor } from "../lib/timespace";
import type { Level, TimeSpace } from "../types/api";

const BANDS = [0.85, 0.65, 0.45];
function levelOf(r: number | null): Level | null {
  if (r == null) return null;
  return r >= BANDS[0] ? "Free flow" : r >= BANDS[1] ? "Moderate" : r >= BANDS[2] ? "Heavy" : "Severe";
}

const AXIS = 22;
const MIN_COL_PX = 8; // phones scroll sideways in time rather than squeezing columns
const NARROW = 640;

/**
 * Time-space diagram: rows are sensors (ordered so road neighbours sit together), columns are
 * 15-minute intervals, colour is congestion level. On narrow screens neighbouring sensors are
 * grouped so rows stay visible, and the chart scrolls sideways (opening at the latest time).
 */
export function TimeSpaceDiagram({ data, height = 300, onSelect }: { data: TimeSpace; height?: number; onSelect?: (sensorId: string) => void }) {
  const { theme } = useTheme();
  const colors = themeColors(theme);
  const canvas = useRef<HTMLCanvasElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const [viewport, setViewport] = useState(800);
  const [hover, setHover] = useState<{ x: number; y: number; row: number; col: number; scroll: number } | null>(null);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setViewport(el.clientWidth));
    ro.observe(el);
    setViewport(el.clientWidth || 800);
    return () => ro.disconnect();
  }, []);

  const narrow = viewport < NARROW;
  const plotH = height - AXIS;
  const group = narrow ? rowGroupFor(data.sensors.length, plotH) : 1;
  const grid = useMemo(() => aggregateRows(data.ratio, group), [data.ratio, group]);
  const rows = grid.length;
  const cols = data.timestamps.length;
  const width = narrow ? Math.max(viewport, cols * MIN_COL_PX) : viewport;

  useEffect(() => {
    if (narrow && wrap.current) wrap.current.scrollLeft = wrap.current.scrollWidth;
  }, [narrow, width]);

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
    const ch = plotH / rows;
    for (let i = 0; i < rows; i++) {
      for (let j = 0; j < cols; j++) {
        const lv = levelOf(grid[i][j]);
        ctx.fillStyle = lv ? colors.levels[lv] : colors.empty;
        ctx.fillRect(j * cw, i * ch, Math.ceil(cw), Math.ceil(ch));
      }
    }
    ctx.fillStyle = colors.ink2;
    ctx.font = "11px 'Public Sans', sans-serif";
    ctx.textBaseline = "top";
    data.timestamps.forEach((t, j) => {
      if (t.endsWith(":00:00") && Number(t.slice(11, 13)) % 3 === 0) {
        ctx.fillRect(j * cw, height - AXIS, 1, 4);
        ctx.fillText(t.slice(11, 13) === "00" ? formatDate(t) : formatClock(t), Math.min(j * cw + 3, width - 40), height - AXIS + 6);
      }
    });
  }, [grid, data.timestamps, width, height, plotH, rows, cols, colors]);

  /** Cell under a pointer or click event, computed from the event itself (taps have no prior hover). */
  const cellAt = (e: { clientX: number; clientY: number; currentTarget: EventTarget }) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    const col = Math.floor((x / width) * cols);
    const row = Math.floor((y / plotH) * rows);
    if (row < 0 || row >= rows || col < 0 || col >= cols) return null;
    return { x, y, row, col, scroll: wrap.current?.scrollLeft ?? 0 };
  };
  const onPointer = (e: React.PointerEvent) => setHover(cellAt(e));
  // keep the readout after a tap; only a mouse leaving the chart clears it
  const onLeave = (e: React.PointerEvent) => { if (e.pointerType !== "touch") setHover(null); };
  const onClick = (e: React.MouseEvent) => {
    const c = cellAt(e);
    if (!c) return;
    setHover(c);
    onSelect?.(data.sensors[c.row * group].sensor_id);
  };

  const h = hover && {
    sensors: data.sensors.slice(hover.row * group, hover.row * group + group),
    t: data.timestamps[hover.col],
    r: grid[hover.row][hover.col],
  };
  return (
    <div ref={wrap} className="relative overflow-x-auto">
      <canvas ref={canvas} style={{ width, height }} onPointerMove={onPointer} onPointerDown={onPointer} onPointerLeave={onLeave}
        onClick={onClick} className={onSelect ? "cursor-pointer" : ""}
        role="img" aria-label={`Time-space diagram of congestion level for ${data.sensors.length} sensors over ${cols} fifteen-minute intervals`} />
      {h && (
        <div className="pointer-events-none absolute z-10 rounded-md border border-rule bg-surface px-2.5 py-1.5 text-xs text-ink shadow-lg"
          style={{ left: Math.min(hover!.x + 12, hover!.scroll + viewport - 200), top: Math.max(hover!.y - 58, 0) }}>
          <div className="font-semibold">
            {h.sensors.length === 1 ? `Sensor ${h.sensors[0].sensor_id}` : `Sensors ${h.sensors[0].sensor_id} and ${h.sensors.length - 1} more`}
          </div>
          <div className="text-ink-2">{formatDate(h.t)}, {formatClock(h.t)}</div>
          <div>{h.r == null ? "No reading" : `${Math.round(h.r * 100)}% of free-flow speed, ${levelOf(h.r)}`}</div>
        </div>
      )}
    </div>
  );
}
