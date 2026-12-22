import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { booking, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession } from "../test/utils";

const SUMMARY = {
  window: { date_from: "2030-05-01", date_to: "2030-06-30" },
  occupancy: { slots: 10, capacity: 60, seats_booked: 37, occupancy_rate: 0.6167 },
  bookings: { confirmed: 20, cancelled: 5, cancellation_rate: 0.2 },
  revenue: { gross_cents: 500000, refunded_cents: 50000, net_cents: 450000 },
};
const OCCUPANCY = [{ key: "v1", label: "Central Library", slots: 10, capacity: 60, seats_booked: 37, occupancy_rate: 0.6167 }];
const REVENUE = [{ key: "v1", label: "Central Library", bookings: 20, gross_cents: 500000, refunded_cents: 50000, net_cents: 450000 }];
const CANCELLATIONS = {
  total: 1, refunded_cents: 25000, cancelled_by_user: 1, cancelled_by_admin: 0, limit: 10, offset: 0,
  items: [{
    booking_id: "c1000000-aaaa-bbbb-cccc-000000000000", user_id: "u1", slot_id: "s1", venue_id: "v1",
    slot_start: "2030-06-01T04:30:00Z", quantity: 1, amount_cents: 25000, refunded_cents: 25000,
    cancelled_at: "2030-05-02T10:00:00Z", cancelled_by: "u1", cancelled_by_role: "user",
  }],
};
const dashboard = {
  "GET /admin/dashboard/summary": () => jsonResponse(SUMMARY),
  "GET /admin/dashboard/occupancy": () => jsonResponse(OCCUPANCY),
  "GET /admin/dashboard/revenue": () => jsonResponse(REVENUE),
  "GET /admin/dashboard/cancellations": () => jsonResponse(CANCELLATIONS),
};

describe("admin screens", () => {
  it("blocks non-admin users", async () => {
    mockFetch(withSession(routes(dashboard), "user"));
    renderApp("/admin");
    expect(await screen.findByRole("heading", { name: "Not authorised" })).toBeInTheDocument();
  });

  it("shows the KPI cards and report tables to admins", async () => {
    mockFetch(withSession(routes(dashboard), "admin"));
    renderApp("/admin");
    expect((await screen.findAllByText("61.7%")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/37 of 60 seats/)).toBeInTheDocument();
    expect((await screen.findAllByText(/4,500\.00/)).length).toBeGreaterThan(0);
    expect(screen.getByText(/20% rate|20\.0% rate/)).toBeInTheDocument();
    expect(await screen.findByText(/Total 1 · Refunded/)).toBeInTheDocument();
    expect(screen.getByText("c1000000")).toBeInTheDocument();
  });

  it("regroups the reports by day", async () => {
    const fetchMock = mockFetch(withSession(routes(dashboard), "admin"));
    renderApp("/admin");
    await screen.findAllByText("61.7%");
    await userEvent.setup().selectOptions(screen.getByLabelText("Group by"), "day");
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/admin/dashboard/occupancy").some((r) => r.url.searchParams.get("group_by") === "day")).toBe(true));
  });

  it("lists all bookings with the user column and a status filter", async () => {
    const fetchMock = mockFetch(withSession(routes({
      "GET /admin/bookings": () => jsonResponse({ items: [booking()], total: 1, limit: 15, offset: 0 }),
    }), "admin"));
    renderApp("/admin/bookings");
    expect(await screen.findByText("Central Library")).toBeInTheDocument();
    expect(screen.getByText("u1000000")).toBeInTheDocument();
    await userEvent.setup().selectOptions(screen.getByLabelText("Status"), "confirmed");
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/admin/bookings").some((r) => r.url.searchParams.get("status") === "confirmed")).toBe(true));
  });
});
