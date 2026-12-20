import type { ReactNode } from "react";

export function PageHeader({ title, intro, children }: { title: string; intro?: ReactNode; children?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <h1 className="text-[30px] font-bold leading-tight tracking-tight">{title}</h1>
        {intro && <p className="mt-1.5 text-[15px] text-ink-2">{intro}</p>}
      </div>
      {children}
    </header>
  );
}
