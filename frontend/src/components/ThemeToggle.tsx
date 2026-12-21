import { useTheme } from "../hooks/useTheme";

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { theme, toggle } = useTheme();
  const dark = theme === "dark";
  return (
    <button type="button" onClick={toggle} aria-pressed={dark} aria-label="Dark theme"
      title={dark ? "Switch to light theme" : "Switch to dark theme"}
      className={`inline-flex items-center gap-2 rounded-md px-2.5 py-1.5 text-sm text-rail-ink hover:bg-asphalt-2 ${className}`}>
      <svg aria-hidden viewBox="0 0 20 20" className="h-4 w-4 fill-current">
        {dark
          ? <path d="M15.5 12.6A6.5 6.5 0 0 1 7.4 4.5a6.5 6.5 0 1 0 8.1 8.1Z" />
          : <path d="M10 6a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-4 1 2.5H9L10 2Zm0 16-1-2.5h2L10 18ZM2 10l2.5-1v2L2 10Zm16 0-2.5 1V9l2.5 1Z" />}
      </svg>
      <span>{dark ? "Dark" : "Light"}</span>
    </button>
  );
}
