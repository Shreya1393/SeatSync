import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { catalogHandler, errorResponse, mockFetch, renderApp } from "../test/utils";

const slotCalls = (fn: ReturnType<typeof mockFetch>) =>
  fn.mock.calls.map((c) => new URL(String(c[0]))).filter((u) => u.pathname === "/slots");

describe("SearchPage", () => {
  it("lists slots with the venue-local time, seats and price", async () => {
    mockFetch(catalogHandler(3));
    renderApp("/");
    expect(await screen.findAllByRole("heading", { name: "Central Library" })).toHaveLength(3);
    expect(screen.getAllByText(/4 seats left/)).toHaveLength(3);
    expect(screen.getAllByText(/10:00 - 11:00/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/250\.00/).length).toBeGreaterThan(0);
  });

  it("filters by venue through the query string", async () => {
    const fetchMock = mockFetch(catalogHandler(3));
    renderApp("/");
    await screen.findAllByRole("heading", { name: "Central Library" });
    await userEvent.setup().selectOptions(screen.getByLabelText("Venue"), "v1");
    await waitFor(() => expect(slotCalls(fetchMock).some((u) => u.searchParams.get("venue_id") === "v1")).toBe(true));
  });

  it("restores filters from the URL", async () => {
    const fetchMock = mockFetch(catalogHandler(3));
    renderApp("/?min_capacity=5&date=2030-06-01");
    await screen.findAllByRole("heading", { name: "Central Library" });
    const last = slotCalls(fetchMock).at(-1)!;
    expect(last.searchParams.get("min_capacity")).toBe("5");
    expect(last.searchParams.get("date")).toBe("2030-06-01");
  });

  it("paginates with limit/offset", async () => {
    const fetchMock = mockFetch(catalogHandler(30));
    renderApp("/");
    const user = userEvent.setup();
    expect(await screen.findByText("Page 1 of 3")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByText("Page 2 of 3")).toBeInTheDocument();
    expect(slotCalls(fetchMock).at(-1)!.searchParams.get("offset")).toBe("12");
    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByText("Page 3 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /next/i })).toBeDisabled();
  });

  it("shows an empty state", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    expect(await screen.findByText(/no slots match/i)).toBeInTheDocument();
  });

  it("shows the server's error message and request id", async () => {
    mockFetch((url) => url.pathname === "/slots"
      ? errorResponse(500, "internal_error", "Internal server error")
      : catalogHandler(0)(url));
    renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Internal server error");
    expect(screen.getByRole("alert")).toHaveTextContent("req-1");
  });
});
