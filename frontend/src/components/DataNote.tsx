import type { ReactNode } from "react";

/** Plain-language provenance / honesty note shown next to data. */
export function DataNote({ children }: { children: ReactNode }) {
  return (
    <p className="flex gap-2 text-[13px] leading-snug text-ink-2">
      <svg aria-hidden viewBox="0 0 16 16" className="mt-0.5 h-3.5 w-3.5 flex-none fill-ink-3">
        <path d="M8 1a7 7 0 1 0 0 14A7 7 0 0 0 8 1Zm.9 10.6H7.1V7h1.8v4.6ZM8 5.9a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z" />
      </svg>
      <span>{children}</span>
    </p>
  );
}
