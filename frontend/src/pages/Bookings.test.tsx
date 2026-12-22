import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  booking, errorResponse, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession,
} from "../test/utils";

const B1 = booking();
const B2 = booking({ id: "b2000000-aaaa-bbbb-cccc-000000000000", status: "cancelled", cancelled_at: "2030-05-02T10:00:00Z" });
const page = (items: unknown[]) => jsonResponse({ items, total: items.length, limit: 10, offset: 0 });

describe("BookingsPage", () => {
  it("lists bookings with venue, total and status", async () => {
    mockFetch(withSession(routes({ "GET /bookings": () => page([B1, B2]) })));
    renderApp("/bookings");
    expect(await screen.findAllByText("Central Library")).toHaveLength(2);
    expect(screen.getAllByText("confirmed").length).toBeGreaterThan(0);
    expect(screen.getAllByText("cancelled").length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: "Details" })[0]).toHaveAttribute("href", `/bookings/${B1.id}`);
  });

  it("filters by status through the query string", async () => {
    const fetchMock = mockFetch(withSession(routes({ "GET /bookings": () => page([B1]) })));
    renderApp("/bookings");
    await screen.findAllByText("Central Library");
    await userEvent.setup().selectOptions(screen.getByLabelText("Status"), "cancelled");
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/bookings").some((r) => r.url.searchParams.get("status") === "cancelled")).toBe(true));
  });

  it("shows an empty state", async () => {
    mockFetch(withSession(routes({ "GET /bookings": () => page([]) })));
    renderApp("/bookings");
    expect(await screen.findByText("No bookings found.")).toBeInTheDocument();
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
