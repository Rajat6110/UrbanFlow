# UrbanFlow UI redesign: short design (approved 2026-12-21)

## Intent
Make the dashboard feel like a traffic operations room rather than a stock admin template, and make
it work properly on phones. Data, pages, API and features do not change. Only look and layout do.

## Approved design (as proposed to and accepted by the user)
- **Dark theme by default**, plus a light-theme switch that remembers the choice (localStorage). The
  congestion status colours keep their meaning in both themes.
- **Overview leads with the time-space congestion chart**, full width and taller. The four headline
  numbers sit directly above it, large and unboxed.
- **Fewer boxes**: sections are separated by spacing and headings. Borders stay only where they group
  controls.
- **One-line page intros.** Longer data notes move behind an "About this data" toggle.
- **One chart style everywhere**: theme-aware axes, grid and tooltips. Lines are labelled directly
  instead of with a legend where that's practical, and every chart has a hover readout.
- **Phone layout**: a bottom navigation bar, and a congestion chart with fewer, thicker rows that
  scrolls sideways in time.
- **Glitch fixes**: the clipped "forecast made" chart label, and the side menu not reaching the
  bottom of long pages.

## Non-goals
New pages, new data, API changes, a new chart library.

## Anti-goals
- Losing any honesty labels: "recorded, not live", "sensor-level", "project-defined".
- Colour-only meaning.
- Unreadable contrast in either theme.

## Approaches considered
1. **Theme tokens as CSS variables, switched by a `data-theme` attribute** (chosen). Tailwind
   colours point at variables, so every existing class re-themes without touching each component.
   Canvas and Leaflet colours read the same tokens from a JS helper.
2. Tailwind `dark:` variants on every element. This doubles every class and is easy to miss
   in places.
3. A component library (MUI or Mantine). This is a rewrite that discards the existing
   identity, and it is out of proportion.

## Left to the builder
Exact dark palette values (validated for contrast), the icon style in the bottom bar, and the
mobile row aggregation for the time-space chart.
