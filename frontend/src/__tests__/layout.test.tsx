import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { AboutData } from "../components/AboutData";
import { routes } from "../router";
import { mockFetch } from "../test/fixtures";

const go = (path: string) => render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />);

describe("layout", () => {
  beforeEach(() => vi.stubGlobal("fetch", mockFetch()));
  afterEach(() => vi.unstubAllGlobals());

  it("about this data is collapsed until opened", async () => {
    render(<AboutData><p>Zeros mean missing readings.</p></AboutData>);
    expect(screen.getByText("Zeros mean missing readings.")).not.toBeVisible();
    await userEvent.click(screen.getByText("About this data"));
    expect(screen.getByText("Zeros mean missing readings.")).toBeVisible();
  });

  it("bottom nav lists seven sections", async () => {
    go("/");
    const nav = await screen.findByRole("navigation", { name: "Sections" });
    expect(within(nav).getAllByRole("link")).toHaveLength(7);
  });

  it("bottom nav marks current page", async () => {
    go("/models");
    const nav = await screen.findByRole("navigation", { name: "Sections" });
    expect(within(nav).getByRole("link", { name: /models/i })).toHaveAttribute("aria-current", "page");
  });

  it("theme toggle is in the layout", async () => {
    go("/");
    expect((await screen.findAllByRole("button", { name: /theme/i })).length).toBeGreaterThan(0);
  });

  it("phone top bar says the data is historical, outside any collapsed notes", async () => {
    go("/");
    const label = await screen.findByText("Recorded 2012 data, not live");
    expect(label.closest("details")).toBeNull();
    expect(label.closest("header")).not.toBeNull();
  });
});
