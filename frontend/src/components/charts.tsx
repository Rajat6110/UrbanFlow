import { useTheme } from "../hooks/useTheme";
import { themeColors } from "../lib/theme";

/** Theme-aware Recharts styling: recessive axes and grid, tooltips on the surface colour. */
export function useChartStyle() {
  const { theme } = useTheme();
  const c = themeColors(theme);
  return {
    colors: c,
    axis: { stroke: c.axis, tick: { fill: c.ink2, fontSize: 12 }, tickLine: false } as const,
    grid: { stroke: c.grid, vertical: false } as const,
    tooltip: {
      contentStyle: { borderRadius: 6, border: `1px solid ${c.rule}`, background: c.surface, color: c.ink, fontSize: 12, padding: "6px 10px" },
      labelStyle: { color: c.ink, fontWeight: 600 },
      itemStyle: { color: c.ink },
      cursor: { stroke: c.ink3, strokeDasharray: "3 3" },
    },
    /** Legend entries keep the series swatch but use text ink, never the series colour. */
    legend: {
      wrapperStyle: { fontSize: 12 },
      formatter: (value: unknown) => <span style={{ color: c.ink2 }}>{String(value)}</span>,
    },
    legendWith: (fmt: (v: string) => string) => ({
      wrapperStyle: { fontSize: 12 },
      formatter: (value: unknown) => <span style={{ color: c.ink2 }}>{fmt(String(value))}</span>,
    }),
  };
}

/**
 * Direct label at the last point of a line (replaces a legend for charts with up to three series).
 * Use as <Line label={endLabel(data.length, "Weekday", color)} />.
 */
export function endLabel(count: number, text: string, color: string, dy = 0) {
  return function EndLabel(props: { index?: number; x?: number | string; y?: number | string }) {
    if (props.index !== count - 1 || props.x == null || props.y == null) return null;
    return (
      <text x={Number(props.x) + 6} y={Number(props.y) + dy} dy={4} fill={color} fontSize={12} fontWeight={600}>{text}</text>
    );
  };
}
