import type { Level } from "../types/api";
import { levelColor } from "../lib/format";

export function CongestionBadge({ level, size = "sm" }: { level: Level | null | undefined; size?: "sm" | "lg" }) {
  return (
    <span
      data-level={level ?? "none"}
      className={`inline-flex items-center gap-1.5 whitespace-nowrap ${size === "lg" ? "text-base font-semibold" : "text-sm"}`}
    >
      <span
        aria-hidden
        className={`inline-block rounded-sm ${size === "lg" ? "h-3.5 w-3.5" : "h-2.5 w-2.5"} ${level ? "" : "nodata-hatch"}`}
        style={{ background: level ? levelColor(level) : undefined }}
      />
      <span>{level ?? "No reading"}</span>
    </span>
  );
}
