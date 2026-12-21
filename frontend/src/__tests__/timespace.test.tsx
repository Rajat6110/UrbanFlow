import { fireEvent, render } from "@testing-library/react";
import { act } from "react";
import { TimeSpaceDiagram } from "../components/TimeSpaceDiagram";
import { aggregateRows, rowGroupFor } from "../lib/timespace";
import { themeColors } from "../lib/theme";
import type { TimeSpace } from "../types/api";

describe("time-space helpers", () => {
  it("aggregateRows groups and averages ignoring gaps", () => {
    expect(aggregateRows([[0.5, null], [0.7, null], [null, null]], 2)).toEqual([[0.6, null], [null, null]]);
  });

  it("rowGroupFor keeps rows at least 3px", () => {
    expect(rowGroupFor(207, 420)).toBe(2);
    expect(rowGroupFor(207, 1000)).toBe(1);
  });
});

describe("TimeSpaceDiagram", () => {
  const data: TimeSpace = {
    start: "2012-06-27T00:00:00", end: "2012-06-27T01:00:00", resample: "15min",
    timestamps: ["2012-06-27T00:00:00", "2012-06-27T00:15:00"],
    sensors: [{ sensor_id: "a", corridor_position: 0, latitude: 34, longitude: -118 }],
    ratio: [[0.95, 0.95]], ordering: "x",
  };

  it("canvas palette follows theme", () => {
    const fills: string[] = [];
    const ctx = new Proxy({} as CanvasRenderingContext2D, {
      get: (_t, k) => (k === "fillStyle" ? fills.at(-1) : () => undefined),
      set: (_t, k, v) => { if (k === "fillStyle") fills.push(String(v)); return true; },
    });
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(ctx as never);
    for (const theme of ["dark", "light"] as const) {
      fills.length = 0;
      act(() => { document.documentElement.dataset.theme = theme; });
      const { unmount } = render(<TimeSpaceDiagram data={data} />);
      expect(fills).toContain(themeColors(theme).levels["Free flow"]);
      unmount();
    }
    vi.restoreAllMocks();
  });
});

describe("TimeSpaceDiagram touch", () => {
  const data: TimeSpace = {
    start: "2012-06-27T00:00:00", end: "2012-06-27T01:00:00", resample: "15min",
    timestamps: ["2012-06-27T00:00:00", "2012-06-27T00:15:00"],
    sensors: [
      { sensor_id: "a", corridor_position: 0, latitude: 34, longitude: -118 },
      { sensor_id: "b", corridor_position: 1, latitude: 34, longitude: -118 },
    ],
    ratio: [[0.9, 0.9], [0.3, 0.3]], ordering: "x",
  };

  it("a tap without a preceding hover selects the tapped sensor", () => {
    const onSelect = vi.fn();
    const { getByRole } = render(<TimeSpaceDiagram data={data} height={222} onSelect={onSelect} />);
    const canvas = getByRole("img");
    vi.spyOn(canvas, "getBoundingClientRect").mockReturnValue({ left: 0, top: 0, right: 800, bottom: 222, width: 800, height: 222, x: 0, y: 0, toJSON: () => ({}) });
    // plot height = 222 - 22 axis = 200; second row starts at y = 100
    fireEvent.click(canvas, { clientX: 10, clientY: 150 });
    expect(onSelect).toHaveBeenCalledWith("b");
  });
});
