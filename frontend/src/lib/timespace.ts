/** Average consecutive groups of `group` rows, ignoring missing cells (all missing -> null). */
export function aggregateRows(ratio: (number | null)[][], group: number): (number | null)[][] {
  if (group <= 1) return ratio;
  const out: (number | null)[][] = [];
  for (let i = 0; i < ratio.length; i += group) {
    const rows = ratio.slice(i, i + group);
    out.push(rows[0].map((_, j) => {
      let sum = 0, n = 0;
      for (const r of rows) if (r[j] != null) { sum += r[j] as number; n += 1; }
      return n ? Math.round((sum / n) * 1e6) / 1e6 : null;
    }));
  }
  return out;
}

/** Smallest row-grouping factor that keeps each drawn row at least `minRowPx` tall. */
export function rowGroupFor(rows: number, heightPx: number, minRowPx = 3): number {
  return Math.max(1, Math.ceil((rows * minRowPx) / heightPx));
}
