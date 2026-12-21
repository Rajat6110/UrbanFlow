import { render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { routes } from "../router";
import { mockFetch } from "../test/fixtures";

const go = (path: string) => render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />);

describe("page content from the API", () => {
  beforeEach(() => vi.stubGlobal("fetch", mockFetch()));
  afterEach(() => vi.unstubAllGlobals());

  it("overview shows KPIs and labels data as recorded, not live", async () => {
    go("/");
    expect(await screen.findByText("207")).toBeInTheDocument();
    expect(screen.getByText("61.2 mph")).toBeInTheDocument();
    expect(screen.getByText(/not live traffic/i)).toBeInTheDocument(); // honesty label kept, now under About this data
    expect(screen.getByRole("img", { name: /time-space diagram/i })).toBeInTheDocument();
  });

  it("forecast studio shows predictions, actual and explanation", async () => {
    go("/forecast?sensor=716339&h=30");
    expect(await screen.findByText("What actually happened")).toBeInTheDocument();
    expect(screen.getByText("29.0 mph")).toBeInTheDocument();
    expect(screen.getByText(/why xgboost forecast this speed/i)).toBeInTheDocument();
    expect(screen.getAllByText("Current speed").length).toBeGreaterThan(0);
  });

  it("forecast studio warns that training-period errors are in-sample", async () => {
    go("/forecast?sensor=716339&h=30");
    expect(await screen.findByText(/inside the training period/i)).toBeInTheDocument();
  });

  it("latest conditions lists sensors with levels", async () => {
    go("/latest");
    expect(await screen.findByRole("link", { name: "716339" })).toBeInTheDocument();
    expect(screen.getAllByText(/project-defined/i).length).toBeGreaterThan(0);
  });

  it("model performance shows the comparison table and walk-forward results", async () => {
    go("/models");
    expect(await screen.findByText("Walk-forward validation")).toBeInTheDocument();
    expect(screen.getAllByText("XGBoost").length).toBeGreaterThan(0);
    expect(screen.getByRole("table", { name: /confusion matrix/i })).toBeInTheDocument();
  });

  it("anomaly monitor shows category counts and events", async () => {
    go("/anomalies");
    expect(await screen.findByText("Anomalous sensor-hours")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "717462" })).toBeInTheDocument();
  });

  it("traffic analytics shows peak and off-peak means", async () => {
    go("/analytics");
    expect(await screen.findByText("50.1 mph")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /mean speed by day of week and hour/i })).toBeInTheDocument();
  });

  it("geographic page lists hotspot clusters", async () => {
    go("/map");
    expect(await screen.findByText("Hotspot clusters")).toBeInTheDocument();
    expect(screen.getByText("Cluster 1: 1 sensor")).toBeInTheDocument();
  });

  it.each(["/", "/latest", "/forecast?sensor=716339&h=30", "/map", "/analytics", "/anomalies", "/models"])(
    "%s has an About this data section", async (path) => {
      go(path);
      expect(await screen.findByText("About this data")).toBeInTheDocument();
    });

});
