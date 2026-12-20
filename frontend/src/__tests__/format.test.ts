import { formatSpeed, formatPct, formatTimestamp, levelColor } from "../lib/format";

describe("format", () => {
  it("formats speeds with one decimal and unit", () => {
    expect(formatSpeed(58.456)).toBe("58.5 mph");
    expect(formatSpeed(null)).toBe("No reading");
  });
  it("formats shares as percentages", () => {
    expect(formatPct(0.1234)).toBe("12.3%");
  });
  it("formats naive timestamps without timezone shifts", () => {
    expect(formatTimestamp("2012-06-27T23:55:00")).toBe("27 Jun 2012, 23:55");
  });
  it("maps congestion levels to the reserved status colours", () => {
    expect(levelColor("Severe")).toBe("var(--color-severe)");
    expect(levelColor(null)).toBe("var(--color-nodata)");
  });
});
