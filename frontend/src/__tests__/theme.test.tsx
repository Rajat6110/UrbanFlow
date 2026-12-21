import { act, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeToggle } from "../components/ThemeToggle";
import { useTheme } from "../hooks/useTheme";
import { themeColors } from "../lib/theme";

const KEY = "urbanflow-theme";

describe("theme", () => {
  beforeEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });
  afterEach(() => vi.restoreAllMocks());

  it("defaults to dark and sets data-theme", () => {
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("toggle switches and persists", () => {
    const { result } = renderHook(() => useTheme());
    act(() => result.current.toggle());
    expect(result.current.theme).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem(KEY)).toBe("light");
  });

  it("reads stored light", () => {
    localStorage.setItem(KEY, "light");
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("light");
  });

  it("useTheme ignores invalid stored value", () => {
    localStorage.setItem(KEY, "blue");
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("dark");
  });

  it("useTheme survives storage errors", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe("dark");
    act(() => result.current.toggle());
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("themeColors differ between themes", () => {
    expect(themeColors("dark").surface).not.toBe(themeColors("light").surface);
    expect(themeColors("dark").levels.Severe).toMatch(/^#[0-9a-f]{6}$/);
  });

  it("toggle button reports and switches the theme", async () => {
    render(<ThemeToggle />);
    const btn = screen.getByRole("button", { name: /theme/i });
    expect(btn).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(btn);
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});
