import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ErrorBoundary from "./ErrorBoundary";

let explode = true;

function Bomb() {
  if (explode) throw new Error("kaboom");
  return <p>All good</p>;
}

beforeEach(() => {
  explode = true;
  vi.spyOn(console, "error").mockImplementation(() => undefined); // React logs caught errors
});
afterEach(() => vi.restoreAllMocks());

describe("ErrorBoundary", () => {
  it("shows a friendly fallback instead of a blank page", () => {
    render(<ErrorBoundary><Bomb /></ErrorBoundary>);
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.getByRole("link", { name: "Back to search" })).toHaveAttribute("href", "/");
    expect(screen.queryByText("kaboom")).not.toBeInTheDocument(); // internals are not shown to users
  });

  it("recovers when the user tries again after the cause is gone", async () => {
    render(<ErrorBoundary><Bomb /></ErrorBoundary>);
    explode = false;
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("All good")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("clears the error when the reset key changes", () => {
    const { rerender } = render(<ErrorBoundary resetKey="/a"><Bomb /></ErrorBoundary>);
    expect(screen.getByRole("alert")).toBeInTheDocument();
    explode = false;
    rerender(<ErrorBoundary resetKey="/b"><Bomb /></ErrorBoundary>);
    expect(screen.getByText("All good")).toBeInTheDocument();
  });

  it("renders children untouched when nothing fails", () => {
    explode = false;
    render(<ErrorBoundary><Bomb /></ErrorBoundary>);
    expect(screen.getByText("All good")).toBeInTheDocument();
  });
});
