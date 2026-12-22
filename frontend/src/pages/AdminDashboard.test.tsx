import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { presetRange, previousPeriod } from "../lib/period";
import { jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession, type Handler } from "../test/utils";

const SUMMARY = {
  window: { date_from: "2030-05-01", date_to: "2030-06-30" },
  occupancy: { slots: 10, capacity: 60, seats_booked: 37, occupancy_rate: 0.6167 },
  bookings: { confirmed: 20, cancelled: 5, cancellation_rate: 0.2 },
  revenue: { gross_cents: 500000, refunded_cents: 50000, net_cents: 450000 },
};
const PREVIOUS = {
  window: { date_from: "2030-03-01", date_to: "2030-04-30" },
  occupancy: { slots: 10, capacity: 60, seats_booked: 30, occupancy_rate: 0.5 },
  bookings: { confirmed: 10, cancelled: 2, cancellation_rate: 0.1667 },
  revenue: { gross_cents: 350000, refunded_cents: 50000, net_cents: 300000 },
};
const OCCUPANCY = [
  { key: "v1", label: "Occ One", slots: 5, capacity: 30, seats_booked: 20, occupancy_rate: 0.6667 },
  { key: "v2", label: "Occ Two", slots: 5, capacity: 30, seats_booked: 17, occupancy_rate: 0.5667 },
];
const REVENUE = [
  { key: "v2", label: "Beta Hall", bookings: 3, gross_cents: 300000, refunded_cents: 0, net_cents: 300000 },
  { key: "v1", label: "Alpha Hall", bookings: 1, gross_cents: 120000, refunded_cents: 20000, net_cents: 100000 },
];
const CANCELLATIONS = {
  total: 1, refunded_cents: 25000, cancelled_by_user: 1, cancelled_by_admin: 0, limit: 10, offset: 0,
  items: [{
    booking_id: "c1000000-aaaa-bbbb-cccc-000000000000", user_id: "u1000000-aaaa-bbbb-cccc-000000000000",
    slot_id: "s1", venue_id: "v1", slot_start: "2030-06-01T04:30:00Z", quantity: 1, amount_cents: 25000,
    refunded_cents: 25000, cancelled_at: "2030-05-02T10:00:00Z", cancelled_by: "u1", cancelled_by_role: "user",
  }],
};

const dashboard = (overrides: Record<string, Handler> = {}) => routes({
  "GET /admin/dashboard/summary": () => jsonResponse(SUMMARY),
  "GET /admin/dashboard/occupancy": () => jsonResponse(OCCUPANCY),
  "GET /admin/dashboard/revenue": () => jsonResponse(REVENUE),
  "GET /admin/dashboard/cancellations": () => jsonResponse(CANCELLATIONS),
  ...overrides,
});

function captureDownloads() {
  const blobs: Blob[] = [];
  const names: string[] = [];
  Object.defineProperty(URL, "createObjectURL", { value: (b: Blob) => (blobs.push(b), "blob:test"), configurable: true, writable: true });
  Object.defineProperty(URL, "revokeObjectURL", { value: vi.fn(), configurable: true, writable: true });
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    names.push(this.download);
  });
  // FileReader strips a leading byte-order mark when decoding; csv.test.ts covers the BOM itself.
  const text = (i = 0) => new Promise<string>((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).replace(/^\ufeff/, ""));
    reader.readAsText(blobs[i]);
  });
  return { names, text };
}

afterEach(() => {
  Reflect.deleteProperty(URL, "createObjectURL");
  Reflect.deleteProperty(URL, "revokeObjectURL");
  vi.restoreAllMocks();
});

describe("admin dashboard: charts and comparisons", () => {
  it("draws a chart for occupancy and for revenue", async () => {
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    expect(await screen.findByRole("img", { name: /^Occupancy by venue/ })).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: /^Revenue by venue/ })).toBeInTheDocument();
  });

  it("uses short day labels in the charts when grouped by day", async () => {
    mockFetch(withSession(dashboard({
      "GET /admin/dashboard/occupancy": () => jsonResponse([{ ...OCCUPANCY[0], key: "2030-06-01", label: "2030-06-01" }]),
    }), "admin"));
    renderApp("/admin?group_by=day");
    expect(await screen.findByText("01 Jun")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /^Occupancy by day/ })).toBeInTheDocument();
  });

  it("compares each KPI with the previous period", async () => {
    const before = previousPeriod("2030-05-01", "2030-06-30");
    mockFetch(withSession(dashboard({
      "GET /admin/dashboard/summary": (url) =>
        jsonResponse(url.searchParams.get("date_from") === before.from ? PREVIOUS : SUMMARY),
    }), "admin"));
    renderApp("/admin");
    expect(await screen.findByText("▲ 11.7 pts vs previous period")).toBeInTheDocument();
    expect(screen.getByText("▲ 100% vs previous period")).toBeInTheDocument();
    expect(screen.getByText("▲ 50% vs previous period")).toBeInTheDocument();
  });

  it("asks for the previous window with the same venue filter", async () => {
    const before = previousPeriod("2030-05-01", "2030-06-30");
    const fetchMock = mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin?venue_id=v1");
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/admin/dashboard/summary").some((r) =>
        r.url.searchParams.get("date_from") === before.from &&
        r.url.searchParams.get("date_to") === before.to &&
        r.url.searchParams.get("venue_id") === "v1")).toBe(true));
  });
});

describe("admin dashboard: date presets", () => {
  it("applies a preset range and highlights it", async () => {
    const fetchMock = mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    const range = presetRange("last7");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Last 7 days" }));
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/admin/dashboard/summary").some((r) =>
        r.url.searchParams.get("date_from") === range.from && r.url.searchParams.get("date_to") === range.to)).toBe(true));
    expect(screen.getByRole("button", { name: "Last 7 days" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Next 7 days" })).toHaveAttribute("aria-pressed", "false");
  });

  it("clears the dates with Reset dates", async () => {
    const fetchMock = mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin?date_from=2030-06-01&date_to=2030-06-30");
    const reset = await screen.findByRole("button", { name: "Reset dates" });
    await waitFor(() => expect(reset).toBeEnabled());
    const before = requestsTo(fetchMock, "GET", "/admin/dashboard/occupancy").length;
    await userEvent.setup().click(reset);
    await waitFor(() =>
      expect(requestsTo(fetchMock, "GET", "/admin/dashboard/occupancy").slice(before)
        .some((r) => !r.url.searchParams.get("date_from"))).toBe(true));
    expect(screen.getByRole("button", { name: "Reset dates" })).toBeDisabled();
  });
});

describe("admin dashboard: sorting", () => {
  const rowsOf = (tableIndex: number) =>
    within(screen.getAllByRole("table")[tableIndex]).getAllByRole("row").slice(1);

  it("sorts the revenue table by a column and flips the direction", async () => {
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    const user = userEvent.setup();
    await screen.findAllByText("Beta Hall");
    expect(within(rowsOf(1)[0]).getByText("Beta Hall")).toBeInTheDocument(); // server order

    await user.click(screen.getByRole("button", { name: "Net" }));
    expect(screen.getByRole("columnheader", { name: "Net" })).toHaveAttribute("aria-sort", "ascending");
    expect(within(rowsOf(1)[0]).getByText("Alpha Hall")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Net" }));
    expect(screen.getByRole("columnheader", { name: "Net" })).toHaveAttribute("aria-sort", "descending");
    expect(within(rowsOf(1)[0]).getByText("Beta Hall")).toBeInTheDocument();
  });

  it("sorts the occupancy table independently", async () => {
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    const user = userEvent.setup();
    await screen.findAllByText("Occ One");
    await user.click(screen.getByRole("button", { name: "Occupancy" }));
    expect(within(rowsOf(0)[0]).getByText("Occ Two")).toBeInTheDocument(); // lowest rate first
    expect(within(rowsOf(1)[0]).getByText("Beta Hall")).toBeInTheDocument(); // revenue unchanged
  });
});

describe("admin dashboard: CSV export", () => {
  it("exports the revenue table in the order currently shown", async () => {
    const { names, text } = captureDownloads();
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    const user = userEvent.setup();
    await screen.findAllByText("Beta Hall");
    await user.click(screen.getByRole("button", { name: "Net" }));
    await user.click(screen.getByRole("button", { name: "Export revenue CSV" }));

    expect(names).toEqual(["revenue-by-venue.csv"]);
    expect(await text()).toBe(
      "Venue,Bookings,Gross (INR),Refunded (INR),Net (INR)\r\n" +
      "Alpha Hall,1,1200.00,200.00,1000.00\r\n" +
      "Beta Hall,3,3000.00,0.00,3000.00\r\n");
  });

  it("exports occupancy as percentages", async () => {
    const { names, text } = captureDownloads();
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Export occupancy CSV" }));
    expect(names).toEqual(["occupancy-by-venue.csv"]);
    expect(await text()).toBe(
      "Venue,Slots,Seats booked,Capacity,Occupancy %\r\n" +
      "Occ One,5,20,30,66.7\r\n" +
      "Occ Two,5,17,30,56.7\r\n");
  });

  it("exports the cancellations page with full ids", async () => {
    const { names, text } = captureDownloads();
    mockFetch(withSession(dashboard(), "admin"));
    renderApp("/admin");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Export this page as CSV" }));
    expect(names).toEqual(["cancellations-page-1.csv"]);
    const csv = await text();
    expect(csv).toContain("c1000000-aaaa-bbbb-cccc-000000000000,u1000000-aaaa-bbbb-cccc-000000000000");
    expect(csv).toContain(",250.00,250.00,");
    expect(csv.trimEnd().endsWith(",user")).toBe(true);
  });

  it("offers no export when there is nothing to export", async () => {
    mockFetch(withSession(dashboard({ "GET /admin/dashboard/occupancy": () => jsonResponse([]) }), "admin"));
    renderApp("/admin");
    await screen.findByText("No data in this range.");
    expect(screen.queryByRole("button", { name: "Export occupancy CSV" })).not.toBeInTheDocument();
  });
});
