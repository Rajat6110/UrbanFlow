import type { ReactNode } from "react";

export function KpiTile({ label, value, detail, size = "md" }: { label: string; value: ReactNode; detail?: ReactNode; size?: "md" | "lg" }) {
  return (
    <div className={`min-w-0 ${size === "lg" ? "md:px-6 md:first:pl-0" : ""}`}>
      <div className="text-sm text-ink-2">{label}</div>
      <div className={`font-display mt-1 font-semibold leading-none tracking-tight ${size === "lg" ? "text-[28px] sm:text-[40px]" : "text-[28px]"}`}>{value}</div>
      {detail && <div className="mt-1.5 text-sm text-ink-2">{detail}</div>}
    </div>
  );
}
