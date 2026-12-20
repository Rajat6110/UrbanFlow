import { render, screen } from "@testing-library/react";
import { CongestionBadge } from "../components/CongestionBadge";

describe("CongestionBadge", () => {
  it("renders the level label with its status swatch", () => {
    render(<CongestionBadge level="Heavy" />);
    const badge = screen.getByText("Heavy");
    expect(badge.closest("[data-level]")).toHaveAttribute("data-level", "Heavy");
  });
  it("renders no-data state in words, not colour alone", () => {
    render(<CongestionBadge level={null} />);
    expect(screen.getByText("No reading")).toBeInTheDocument();
  });
});
