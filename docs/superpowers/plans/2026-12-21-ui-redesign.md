# UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-skin the UrbanFlow dashboard as a dark-by-default operations room with a light switch, an Overview led by the congestion chart, fewer boxes, short intros, unified charts, and a real phone layout.

**Architecture:** Colours become CSS variables keyed by `html[data-theme]`; Tailwind's existing colour names (`bg-surface`, `text-ink-2`, …) point at those variables, so every page re-themes without per-element edits. A small `useTheme` hook owns the choice and persists it; chart, canvas and Leaflet code read resolved colours from one helper. Layout changes live in `AppLayout`, `PageHeader`, `Panel` and the Overview page.

**Tech Stack:** React 19, TypeScript, Tailwind v4 (`@theme` + CSS variables), Recharts, React Leaflet, Vitest + Testing Library, Playwright for visual checks.

**Spec:** `docs/superpowers/specs/2026-12-21-ui-redesign-design.md`

## Global Constraints

- No API, data or feature changes; every page keeps its content and honesty labels ("recorded, not live", "sensor-level", "project-defined").
- Default theme `dark`; switch persisted in `localStorage` key `urbanflow-theme` (`"dark"|"light"`).
- Congestion status colours keep their meaning in both themes and always ship with a text label.
- Body text contrast ≥ 4.5:1 and secondary text ≥ 4.5:1 against the surface in both themes.
- Phone breakpoint: below Tailwind `lg` (1024px) the side rail is replaced by a bottom navigation bar.
- `npx tsc -b`, `npm run lint`, `npx vitest run`, `npm run build` stay clean.

## Review Focus

1. **Stored theme value is corrupt** (e.g. `"blue"`): the dashboard falls back to dark and does not crash. → `useTheme ignores invalid stored value` (Task 1).
2. **`localStorage` throws** (private mode / blocked storage): the theme still works for the session. → `useTheme survives storage errors` (Task 1).
3. **Theme switched while the time-space canvas and map are on screen**: they redraw with the new colours instead of keeping the old ones. → `canvas palette follows theme` (Task 3).
4. **Phone user opens a page from the bottom bar**: the active item is marked for screen readers. → `bottom nav marks current page` (Task 2).
5. **207 sensors on a 390px-wide phone**: rows stay at least 3px tall, by grouping neighbouring sensors. → `aggregateRows groups and averages ignoring gaps` (Task 3).

---

## File Structure

```
frontend/src/
  index.css                 # tokens: light + dark variable sets, Tailwind @theme mapping
  hooks/useTheme.ts         # NEW: theme state + persistence
  lib/theme.ts              # NEW: resolved colours for canvas/Leaflet/Recharts
  components/charts.ts      # becomes useChartStyle() (theme-aware axis/grid/tooltip)
  components/ThemeToggle.tsx# NEW
  components/AboutData.tsx  # NEW: "About this data" disclosure
  components/PageHeader.tsx # one-line intro + optional AboutData
  components/Panel.tsx      # variant "plain" (default, unboxed) | "boxed"
  components/TimeSpaceDiagram.tsx  # theme colours, taller, mobile grouping + horizontal scroll
  layouts/AppLayout.tsx     # full-height rail, bottom nav < lg, theme toggle
  pages/*.tsx               # shorter intros, plain sections, direct labels, chart style
```

### Task 1: Theme tokens and `useTheme`

**Files:** Modify `frontend/src/index.css`, `frontend/src/main.tsx`; Create `frontend/src/hooks/useTheme.ts`, `frontend/src/lib/theme.ts`, `frontend/src/components/ThemeToggle.tsx`; Test `frontend/src/__tests__/theme.test.tsx`

**Interfaces:**
- Produces: `type Theme = "dark" | "light"`; `useTheme(): { theme: Theme; setTheme(t: Theme): void; toggle(): void }` (sets `document.documentElement.dataset.theme`, persists to `localStorage["urbanflow-theme"]`, reads it on first mount, default `"dark"`); `themeColors(theme: Theme): { surface, paper, ink, ink2, ink3, rule, grid, axis, accent, nodata, levels: Record<Level|"none", string>, series: Record<string,string> }` in `lib/theme.ts`; `<ThemeToggle />` (button, `aria-pressed` reflecting dark).
- Theme tokens: light keeps today's values; dark uses asphalt-family surfaces (`paper #10171f`, `surface #18212b`, `rule #2a3644`, `ink #e8edf2`, `ink-2 #a9b4c0`, `ink-3 #7d8a98`, `shield #6ea8ff`); status colours stepped for dark (free `#43b583`, moderate `#e8bd4a`, heavy `#ec8a3d`, severe `#e0525a`), validated with the dataviz validator.

- [ ] **Step 1: Tests** — `defaults to dark and sets data-theme` (`document.documentElement.dataset.theme === "dark"`), `toggle switches and persists` (`localStorage.getItem("urbanflow-theme") === "light"`), `reads stored light`, `useTheme ignores invalid stored value` (`"blue"` → dark), `useTheme survives storage errors` (stub `localStorage.getItem/setItem` to throw → toggle still flips `data-theme`), `themeColors differ between themes` (`themeColors("dark").surface !== themeColors("light").surface`).
- [ ] **Step 2:** `npx vitest run src/__tests__/theme.test.tsx` → FAIL (module missing).
- [ ] **Step 3:** Implement; tokens as `:root[data-theme="light"]{--c-surface:…}` / `[data-theme="dark"]` blocks, `@theme { --color-surface: var(--c-surface); … }`; apply theme before first paint with an inline script in `index.html` reading the same key.
- [ ] **Step 4:** Run tests → PASS; run the dataviz validator on both status palettes against both surfaces (`node <dataviz>/scripts/validate_palette.js "<hexes>" --mode dark --surface #18212b`, and light) → no FAIL.
- [ ] **Step 5: Commit** `UI: theme tokens, dark default with persisted light switch`.

### Task 2: Shell — rail, bottom nav, short intros, plain sections

**Files:** Modify `layouts/AppLayout.tsx`, `components/PageHeader.tsx`, `components/Panel.tsx`; Create `components/AboutData.tsx`; Test `src/__tests__/layout.test.tsx`

**Interfaces:**
- Consumes: `ThemeToggle` (Task 1).
- Produces: `PageHeader({ title, intro, about?, children })` — `intro` one sentence; `about` (ReactNode) rendered inside `<AboutData>` collapsed by default; `AboutData({ children, label = "About this data" })` as `<details>/<summary>`; `Panel({ title, subtitle, actions, children, variant = "plain" | "boxed", className })` — `plain` = no border/background, heading + content; `boxed` = today's bordered card.
- Bottom nav: `<nav aria-label="Sections">` fixed at bottom below `lg`, 7 items (Overview, Latest, Forecast, Map, Analytics, Anomalies, Models) each icon + short label, horizontally scrollable, `aria-current="page"` on the active item; main content gets bottom padding so it is never hidden. Rail stays `lg+`, full height (sticky inner column).

- [ ] **Step 1: Tests** — `about this data is collapsed until opened` (text not visible → click summary → visible), `bottom nav lists seven sections` (`within(getByRole("navigation",{name:"Sections"})).getAllByRole("link")` length 7), `bottom nav marks current page` (`/models` → Models link has `aria-current="page"`), `theme toggle is in the layout` (`getByRole("button",{name:/theme/i})`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run full `npx vitest run` → PASS (existing route/page tests still green).
- [ ] **Step 5: Commit** `UI: full-height rail, phone bottom navigation, short intros with About this data`.

### Task 3: Overview hero and time-space chart

**Files:** Modify `pages/Overview.tsx`, `components/TimeSpaceDiagram.tsx`; Create `lib/timespace.ts`; Test `src/__tests__/timespace.test.ts`

**Interfaces:**
- Consumes: `themeColors`, `useTheme` (Task 1); `Panel`, `PageHeader` (Task 2).
- Produces: `aggregateRows(ratio: (number|null)[][], group: number): (number|null)[][]` — consecutive rows averaged ignoring nulls, all-null → null; `rowGroupFor(rows: number, heightPx: number, minRowPx = 3): number` = `max(1, ceil(rows*minRowPx/heightPx))`.
- Overview layout: header line → four KPIs unboxed in a row (large Overpass figures) → time-space chart full width, height `max(360, 55vh)` on desktop, 420px on phones with grouped rows and a min column width of 8px inside a horizontally scrollable container (scrolled to the right end = latest) → two-column section (trend + congestion now/forecast) → three lists, all `variant="plain"`.

- [ ] **Step 1: Tests** — `aggregateRows groups and averages ignoring gaps` (`[[0.5,null],[0.7,null],[null,null]]`, group 2 → `[[0.6,null],[null,null]]`), `rowGroupFor keeps rows at least 3px` (`rowGroupFor(207, 420) === 2`, `rowGroupFor(207, 1000) === 1`), `canvas palette follows theme` (render `TimeSpaceDiagram` under each theme with a spied `getContext` → first `fillStyle` set equals `themeColors(theme).levels["Free flow"]` for a free-flow cell).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement (tooltip keeps sensor list for grouped rows: "Sensors 716339 and 3 more"). **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `UI: overview led by the congestion chart; phone-friendly time-space view`.

### Task 4: Unified chart style and page clean-up

**Files:** Modify `components/charts.ts` (→ `useChartStyle`), all `pages/*.tsx`, `pages/GeoIntelligence.tsx` (Leaflet colours from `themeColors`, dark-filtered tiles in dark mode); Test `src/__tests__/pages.test.tsx` (existing, extended)

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `useChartStyle(): { axis, grid, tooltip, colors }` replacing the constants `axis`, `grid`, `tooltipStyle`.
- Rules: every page intro ≤ 1 sentence with longer notes moved to `about`; sections `plain` except control groups; direct end labels for ≤ 3-series line charts (Overview trend, weekday/weekend, model by-hour) replacing Recharts `<Legend>`; Forecast Studio "forecast made" label moved inside the plot (`position: "insideTopRight"` with offset) so it is never clipped; KPI rows unboxed on every page.

- [ ] **Step 1: Test** — extend `pages.test.tsx`: `every page has an About this data section` (for each route, `findByText("About this data")`), `forecast reference label present` (`findByText("forecast made")`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement page by page. **Step 4:** `npx vitest run && npx tsc -b && npm run lint && npm run build` → all clean.
- [ ] **Step 5: Commit** `UI: one chart style, direct labels, unboxed sections across pages`.

### Task 5: Visual QA, screenshots, push

**Files:** Modify `scripts/screenshots.mjs` (both themes + phone), `docs/screenshots/*`, `README.md` (screenshots section, theme note)

- [ ] **Step 1:** Run API + Vite; Playwright check of all 7 pages at 1440×1000 in dark and light and at iPhone 13 in dark: no `[role=alert]`, no page errors, `scrollWidth === innerWidth` on phone; look at every screenshot and fix what looks wrong.
- [ ] **Step 2:** Regenerate README screenshots (dark desktop set + one light + one phone), update README §13.
- [ ] **Step 3:** Full verification: `pytest -q` (unchanged backend), frontend suite, build.
- [ ] **Step 4: Commit + push** `claude/wonderful-carson-vx02ps` (force-with-lease is acceptable: the branch was restarted from merged `main`).
