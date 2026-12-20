import { render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { routes } from "../router";
import { mockFetch } from "../test/fixtures";

const PAGES: [string, RegExp][] = [
  ["/", /network overview/i],
  ["/latest", /latest recorded conditions/i],
  ["/forecast", /forecasting studio/i],
  ["/map", /geographic intelligence/i],
  ["/analytics", /traffic analytics/i],
  ["/anomalies", /anomaly monitor/i],
  ["/models", /model performance/i],
];

describe("routes", () => {
  beforeEach(() => vi.stubGlobal("fetch", mockFetch()));
  afterEach(() => vi.unstubAllGlobals());

  it.each(PAGES)("renders %s", async (path, heading) => {
    const router = createMemoryRouter(routes, { initialEntries: [path] });
    render(<RouterProvider router={router} />);
    expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows a not-found page for unknown routes", async () => {
    const router = createMemoryRouter(routes, { initialEntries: ["/nope"] });
    render(<RouterProvider router={router} />);
    expect(await screen.findByRole("heading", { level: 1, name: /page not found/i })).toBeInTheDocument();
  });
});
