import type { ReactNode } from "react";

/**
 * A titled section. "plain" (default) separates content by spacing and a heading only;
 * "boxed" keeps a bordered surface, used where it groups controls or dense tables.
 */
export function Panel({ title, subtitle, actions, children, className = "", variant = "plain" }: {
  title?: string; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string;
  variant?: "plain" | "boxed";
}) {
  const boxed = variant === "boxed";
  return (
    <section className={`min-w-0 ${boxed ? "rounded-lg border border-rule bg-surface" : ""} ${className}`}>
      {(title || actions) && (
        <header className={`flex flex-wrap items-start justify-between gap-3 ${boxed ? "border-b border-rule px-4 py-3" : "mb-3"}`}>
          <div className="min-w-0">
            {title && <h2 className="text-[16px] font-semibold leading-tight">{title}</h2>}
            {subtitle && <p className="mt-0.5 max-w-3xl text-sm text-ink-2">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      <div className={boxed ? "p-4" : ""}>{children}</div>
    </section>
  );
}
