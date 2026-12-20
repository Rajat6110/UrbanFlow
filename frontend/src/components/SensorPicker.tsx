import { useMemo, useState } from "react";
import type { SensorItem } from "../types/api";

/** Searchable sensor selector; options list the sensor id with its weekday-peak mean speed. */
export function SensorPicker({ sensors, value, onChange, id = "sensor" }: {
  sensors: SensorItem[]; value: string; onChange: (id: string) => void; id?: string;
}) {
  const [q, setQ] = useState("");
  const opts = useMemo(() => {
    const s = [...sensors].sort((a, b) => a.rank - b.rank);
    return q ? s.filter((x) => x.sensor_id.includes(q.trim())) : s;
  }, [sensors, q]);
  return (
    <div className="flex flex-wrap items-end gap-2">
      <label className="text-sm" htmlFor={`${id}-q`}>
        <span className="block text-ink-2">Find sensor</span>
        <input id={`${id}-q`} value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. 7174"
          inputMode="numeric" className="mt-1 w-28 rounded border border-rule bg-surface px-2 py-1.5" />
      </label>
      <label className="text-sm" htmlFor={id}>
        <span className="block text-ink-2">Sensor</span>
        <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
          className="mt-1 max-w-[18rem] rounded border border-rule bg-surface px-2 py-1.5">
          {!opts.some((o) => o.sensor_id === value) && <option value={value}>{value}</option>}
          {opts.map((s) => (
            <option key={s.sensor_id} value={s.sensor_id}>
              {s.sensor_id} (peak {s.peak_mean.toFixed(0)} mph{s.is_hotspot ? ", hotspot" : ""})
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
