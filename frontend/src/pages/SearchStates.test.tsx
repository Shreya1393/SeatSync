import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { catalogHandler, jsonResponse, mockFetch, renderApp, slot } from "../test/utils";

const slotCalls = (fn: ReturnType<typeof mockFetch>) =>
  fn.mock.calls.map((c) => new URL(String(c[0]))).filter((u) => u.pathname === "/slots");

describe("SearchPage states", () => {
  it("shows skeleton placeholders while slots load", async () => {
    mockFetch((url) =>
      url.pathname === "/slots" ? new Promise<Response>(() => undefined) : catalogHandler(0)(url));
    renderApp("/");
    expect(await screen.findByLabelText("Loading slots")).toHaveAttribute("aria-busy", "true");
  });

  it("reports how many slots were found", async () => {
    mockFetch(catalogHandler(3));
    renderApp("/");
    expect(await screen.findByText("3 slots found")).toBeInTheDocument();
  });

  it("flags nearly full slots", async () => {
    mockFetch((url) =>
      url.pathname === "/slots"
        ? jsonResponse({ items: [{ ...slot(0), seats_left: 1 }], total: 1, limit: 12, offset: 0 })
        : catalogHandler(1)(url));
    renderApp("/");
    expect(await screen.findByText("Almost full")).toBeInTheDocument();
    expect(screen.getByText("1 seat left")).toBeInTheDocument();
  });

  it("offers to clear filters when nothing matches", async () => {
    const fetchMock = mockFetch(catalogHandler(0));
    renderApp("/?min_capacity=5");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Clear filters" }));
   await waitFor(() =>
  expect(slotCalls(fetchMock).at(-1)!.searchParams.get("min_capacity")).toBe("1"));
  });

  it("keeps Reset disabled until a filter is set", async () => {
    mockFetch(catalogHandler(2));
    renderApp("/");
    expect(await screen.findByRole("button", { name: "Reset filters" })).toBeDisabled();
  });

  it("dims the previous results while the next page loads", async () => {
    mockFetch((url) =>
      url.pathname === "/slots" && url.searchParams.get("offset") === "12"
        ? new Promise<Response>((resolve) => setTimeout(() => resolve(catalogHandler(30)(url)), 80))
        : catalogHandler(30)(url));
    renderApp("/");
    await screen.findByText("Page 1 of 3");
    await userEvent.setup().click(screen.getByRole("button", { name: /next/i }));
    await waitFor(() => expect(screen.getByLabelText("Search results")).toHaveAttribute("aria-busy", "true"));
    await waitFor(() => expect(screen.getByLabelText("Search results")).toHaveAttribute("aria-busy", "false"));
    expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
  });
});
