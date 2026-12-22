import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  booking, errorResponse, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession,
} from "../test/utils";

const B1 = booking();
const B2 = booking({ id: "b2000000-aaaa-bbbb-cccc-000000000000", status: "cancelled", cancelled_at: "2030-05-02T10:00:00Z" });
const page = (items: unknown[]) => jsonResponse({ items, total: items.length, limit: 10, offset: 0 });
const lastParams = (fn: ReturnType<typeof mockFetch>) => requestsTo(fn, "GET", "/bookings").at(-1)!.url.searchParams;

describe("BookingsPage", () => {
  it("lists bookings with venue, total and status", async () => {
    mockFetch(withSession(routes({ "GET /bookings": () => page([B1, B2]) })));
    renderApp("/bookings");
    expect(await screen.findAllByText("Central Library")).toHaveLength(2);
    expect(screen.getAllByText("confirmed").length).toBeGreaterThan(0);
    expect(screen.getAllByText("cancelled").length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: "Details" })[0]).toHaveAttribute("href", `/bookings/${B1.id}`);
  });

  it("starts on the Upcoming tab", async () => {
    const fetchMock = mockFetch(withSession(routes({ "GET /bookings": () => page([B1]) })));
    renderApp("/bookings");
    await screen.findAllByText("Central Library");
    expect(screen.getByRole("tab", { name: "Upcoming" })).toHaveAttribute("aria-selected", "true");
    const p = lastParams(fetchMock);
    expect(p.get("when")).toBe("upcoming");
    expect(p.get("status")).toBeNull();
  });

  it("loads the right bookings for each tab", async () => {
    const fetchMock = mockFetch(withSession(routes({ "GET /bookings": () => page([B1]) })));
    renderApp("/bookings");
    const user = userEvent.setup();
    await screen.findAllByText("Central Library");

    await user.click(screen.getByRole("tab", { name: "Past" }));
    await screen.findByRole("tab", { name: "Past", selected: true });
    expect(lastParams(fetchMock).get("when")).toBe("past");

    await user.click(screen.getByRole("tab", { name: "Cancelled" }));
    await screen.findByRole("tab", { name: "Cancelled", selected: true });
    expect(lastParams(fetchMock).get("status")).toBe("cancelled");
    expect(lastParams(fetchMock).get("when")).toBeNull();

    await user.click(screen.getByRole("tab", { name: "All" }));
    await screen.findByRole("tab", { name: "All", selected: true });
    expect(lastParams(fetchMock).get("status")).toBeNull();
    expect(lastParams(fetchMock).get("when")).toBeNull();
  });

  it("moves between tabs with the arrow keys", async () => {
    mockFetch(withSession(routes({ "GET /bookings": () => page([B1]) })));
    renderApp("/bookings");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("tab", { name: "Upcoming" }));
    await user.keyboard("{ArrowRight}");
    expect(await screen.findByRole("tab", { name: "Past", selected: true })).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(await screen.findByRole("tab", { name: "Upcoming", selected: true })).toBeInTheDocument();
  });

  it("opens the tab named in the URL", async () => {
    const fetchMock = mockFetch(withSession(routes({ "GET /bookings": () => page([B2]) })));
    renderApp("/bookings?view=cancelled");
    await screen.findAllByText("Central Library");
    expect(screen.getByRole("tab", { name: "Cancelled" })).toHaveAttribute("aria-selected", "true");
    expect(lastParams(fetchMock).get("status")).toBe("cancelled");
  });

  it("shows a tab-specific empty state", async () => {
    mockFetch(withSession(routes({ "GET /bookings": () => page([]) })));
    renderApp("/bookings");
    expect(await screen.findByText("No bookings found.")).toBeInTheDocument();
    expect(screen.getByText(/nothing coming up/i)).toBeInTheDocument();
  });

  it("sends anonymous visitors to the login page", async () => {
    mockFetch(routes());
    renderApp("/bookings");
    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
  });

  it("shows the server error for a booking that is not the user's", async () => {
    mockFetch(withSession(routes({
      "GET /bookings/nope": () => errorResponse(404, "booking_not_found", "Booking not found"),
    })));
    renderApp("/bookings/nope");
    expect(await screen.findByRole("alert")).toHaveTextContent("Booking not found");
  });
});
