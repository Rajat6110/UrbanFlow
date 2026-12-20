import type { ReactNode } from "react";

export function KpiTile({ label, value, detail }: { label: string; value: ReactNode; detail?: ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="text-sm text-ink-2">{label}</div>
      <div className="font-display mt-1 text-[28px] font-semibold leading-none tracking-tight">{value}</div>
      {detail && <div className="mt-1.5 text-sm text-ink-2">{detail}</div>}
    </div>
  );
}
