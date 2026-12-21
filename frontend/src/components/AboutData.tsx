import type { ReactNode } from "react";

/** Collapsed provenance notes: keeps page intros to one line without hiding the caveats. */
export function AboutData({ children, label = "About this data" }: { children: ReactNode; label?: string }) {
  return (
    <details className="group mt-2 text-sm text-ink-2">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 text-shield hover:underline [&::-webkit-details-marker]:hidden">
        <svg aria-hidden viewBox="0 0 12 12" className="h-3 w-3 fill-current transition-transform group-open:rotate-90"><path d="M4 2l5 4-5 4z" /></svg>
        {label}
      </summary>
      <div className="mt-2 max-w-3xl space-y-1.5 leading-relaxed">{children}</div>
    </details>
  );
}
