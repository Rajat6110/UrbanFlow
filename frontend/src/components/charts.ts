// Shared Recharts styling: recessive axes and grid, text in ink tokens.
export const axis = { stroke: "#b5bec8", tick: { fill: "#5a6673", fontSize: 12 }, tickLine: false } as const;
export const grid = { stroke: "#e6eaee", vertical: false } as const;
export const tooltipStyle = {
  contentStyle: { borderRadius: 6, border: "1px solid #dde2e7", fontSize: 12, padding: "6px 10px" },
  labelStyle: { color: "#1b232c", fontWeight: 600 },
} as const;
