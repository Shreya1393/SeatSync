import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import ThemeToggle from "../components/ThemeToggle";
import { ThemeProvider } from "./ThemeProvider";

describe("theme", () => {
  it("toggles the dark class and remembers the choice", async () => {
    render(<ThemeProvider><ThemeToggle /></ThemeProvider>);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(document.documentElement).toHaveClass("dark");
    expect(localStorage.getItem("seatsync.theme")).toBe("dark");

    await user.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(document.documentElement).not.toHaveClass("dark");
    expect(localStorage.getItem("seatsync.theme")).toBe("light");
  });

  it("starts from the stored preference", () => {
    localStorage.setItem("seatsync.theme", "dark");
    render(<ThemeProvider><ThemeToggle /></ThemeProvider>);
    expect(document.documentElement).toHaveClass("dark");
    expect(screen.getByRole("button", { name: "Switch to light theme" })).toBeInTheDocument();
  });
});
