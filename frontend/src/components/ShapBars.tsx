import { useTheme } from "../hooks/useTheme";
import { themeColors } from "../lib/theme";
import type { Contribution } from "../types/api";
import { formatNumber } from "../lib/format";

/** Diverging bars of SHAP contributions (mph). Positive raises the forecast speed, negative lowers it. */
export function ShapBars({ items, max }: { items: Contribution[]; max?: number }) {
  const colors = themeColors(useTheme().theme);
  const m = max ?? Math.max(...items.map((c) => Math.abs(c.shap)), 0.01);
  return (
    <ul className="space-y-1.5 text-sm">
      {items.map((c) => {
        const w = (Math.abs(c.shap) / m) * 50;
        const pos = c.shap >= 0;
        return (
          <li key={c.feature} className="grid grid-cols-[minmax(10rem,17rem)_1fr_5.5rem] items-center gap-3">
            <span className="truncate" title={c.label}>{c.label}<span className="text-ink-3"> {c.value == null ? "(missing)" : `= ${formatNumber(c.value, 1)}`}</span></span>
            <span className="relative h-3.5">
              <span className="absolute inset-y-0 left-1/2 w-px bg-ink-3" />
              <span className="absolute inset-y-0 rounded-sm" style={{
                left: pos ? "50%" : `${50 - w}%`, width: `${w}%`, background: pos ? colors.series.xgboost : colors.series.persistence,
              }} />
            </span>
            <span className="whitespace-nowrap text-right">{pos ? "+" : "−"}{Math.abs(c.shap).toFixed(1)} mph</span>
          </li>
        );
      })}
    </ul>
  );
}
