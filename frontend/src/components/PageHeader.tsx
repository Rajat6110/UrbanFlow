import type { ReactNode } from "react";
import { AboutData } from "./AboutData";

export function PageHeader({ title, intro, about, children }: {
  title: string; intro?: ReactNode; about?: ReactNode; children?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <h1 className="text-[28px] font-bold leading-tight tracking-tight sm:text-[32px]">{title}</h1>
        {intro && <p className="mt-1 text-[15px] text-ink-2">{intro}</p>}
        {about && <AboutData>{about}</AboutData>}
      </div>
      {children}
    </header>
  );
}
