import { useCallback, useEffect, useSyncExternalStore } from "react";

export type Theme = "dark" | "light";
export const THEME_KEY = "urbanflow-theme";
const DEFAULT: Theme = "dark";
const listeners = new Set<() => void>();

const isTheme = (v: unknown): v is Theme => v === "dark" || v === "light";

function readStored(): Theme | null {
  try {
    const v = localStorage.getItem(THEME_KEY);
    return isTheme(v) ? v : null;
  } catch {
    return null; // storage blocked (private mode etc.): theme still works for this session
  }
}

/** The page's data-theme attribute is the source of truth; storage only seeds it. */
function current(): Theme {
  const attr = document.documentElement.dataset.theme;
  return isTheme(attr) ? attr : readStored() ?? DEFAULT;
}

function apply(t: Theme) {
  document.documentElement.dataset.theme = t;
  try {
    localStorage.setItem(THEME_KEY, t);
  } catch {
    /* not persisted, still applied */
  }
  listeners.forEach((l) => l());
}

function subscribe(l: () => void) {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useTheme() {
  const theme = useSyncExternalStore(subscribe, current, () => DEFAULT);
  useEffect(() => {
    if (document.documentElement.dataset.theme !== theme) document.documentElement.dataset.theme = theme;
  }, [theme]);
  const setTheme = useCallback((t: Theme) => apply(t), []);
  const toggle = useCallback(() => apply(current() === "dark" ? "light" : "dark"), []);
  return { theme, setTheme, toggle };
}
