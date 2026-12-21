export function Segmented<T extends string | number>({ label, options, value, onChange, format }: {
  label: string; options: readonly T[]; value: T; onChange: (v: T) => void; format?: (v: T) => string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-md border border-rule bg-surface p-0.5 text-sm">
      {options.map((o) => (
        <button key={String(o)} role="radio" aria-checked={o === value} onClick={() => onChange(o)}
          className={`rounded px-3 py-1 ${o === value ? "bg-ink font-semibold text-paper" : "text-ink-2 hover:text-ink"}`}>
          {format ? format(o) : String(o)}
        </button>
      ))}
    </div>
  );
}
