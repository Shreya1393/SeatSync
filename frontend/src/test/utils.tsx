import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "../App";
import type { Booking, CancellationPolicy, CancellationPreview, Hold, Room, SlotDetail, SlotSearchItem, User, Venue } from "../api/types";
import { AuthProvider } from "../auth/AuthContext";
import { tokenStore } from "../auth/tokenStore";

export const USER: User = {
  id: "u1", email: "ann@example.com", full_name: "Ann Lee", role: "user", created_at: "2030-01-01T00:00:00Z",
};
export const VENUE: Venue = {
  id: "v1", name: "Central Library", address: null, city: "Gorakhpur", timezone: "Asia/Kolkata",
};
export const ROOM: Room = { id: "r1", venue_id: "v1", name: "Room A" };
export const PAIR = { access_token: "a1", refresh_token: "r1", token_type: "bearer", expires_in: 900 };

export const POLICY: CancellationPolicy = {
  tiers: [
    { min_hours_before: 24, refund_percent: 100 },
    { min_hours_before: 2, refund_percent: 50 },
    { min_hours_before: 0, refund_percent: 0 },
  ],
  admin_refund_percent: 100,
};

export function preview(overrides: Partial<CancellationPreview> = {}): CancellationPreview {
  return {
    booking_id: "b1000000-aaaa-bbbb-cccc-000000000000", cancellable: true, reason: "full_refund",
    refund_percent: 100, refund_cents: 50000, amount_cents: 50000, currency: "INR", ...overrides,
  };
}

export const SLOT_DETAIL: SlotDetail = {
  id: "s1", venue_id: "v1", room_id: "r1",
  start_time: "2030-06-01T04:30:00Z", end_time: "2030-06-01T05:30:00Z",
  capacity: 6, booked_count: 1, price_cents: 25000, currency: "INR",
  created_at: "2030-01-01T00:00:00Z", held: 1, available: 4,
};

export function hold(overrides: Partial<Hold> & { expiresInSeconds?: number } = {}): Hold {
  const { expiresInSeconds = 90, ...rest } = overrides;
  return {
    id: "h1", slot_id: "s1", quantity: 2, status: "active",
    expires_at: new Date(Date.now() + expiresInSeconds * 1000).toISOString(),
    ...rest,
  };
}

export function booking(overrides: Partial<Booking> = {}): Booking {
  return {
    id: "b1000000-aaaa-bbbb-cccc-000000000000", user_id: "u1000000-aaaa-bbbb-cccc-000000000000",
    slot_id: "s1", hold_id: "h1", quantity: 2, status: "confirmed", total_cents: 50000,
    created_at: "2030-05-01T10:00:00Z", cancelled_at: null,
    slot: {
      id: "s1", venue_id: "v1", room_id: "r1",
      start_time: "2030-06-01T04:30:00Z", end_time: "2030-06-01T05:30:00Z",
      price_cents: 25000, currency: "INR",
    },
    payment: {
      id: "p1", status: "succeeded", amount_cents: 50000, refunded_cents: 0, currency: "INR", provider_ref: "sim_abc",
    },
    ...overrides,
  };
}

export function slot(i: number): SlotSearchItem {
  return {
    slot_id: `s${i}`,
    venue: { id: "v1", name: "Central Library", city: "Gorakhpur", timezone: "Asia/Kolkata" },
    room: { id: "r1", name: `Room ${i}` },
    start_time: "2030-06-01T04:30:00Z", end_time: "2030-06-01T05:30:00Z",
    capacity: 6, seats_left: 4, price_cents: 25000, currency: "INR",
  };
}

export function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200, headers: { "Content-Type": "application/json" }, ...init,
  });
}

export function errorResponse(status: number, code: string, message: string, details: unknown = null): Response {
  return jsonResponse({ error: { code, message, details, request_id: "req-1" } }, { status });
}

export type Handler = (url: URL, init: RequestInit) => Response | Promise<Response>;

export function mockFetch(handler: Handler) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => handler(new URL(String(input)), init ?? {}));
  vi.stubGlobal("fetch", fn);
  return fn;
}

/** Serves /venues and a paged /slots with `total` rows. */
export function catalogHandler(total: number) {
  return (url: URL): Response => {
    if (url.pathname === "/venues") return jsonResponse({ items: [VENUE], total: 1, limit: 100, offset: 0 });
    if (url.pathname === "/slots") {
      const limit = Number(url.searchParams.get("limit"));
      const offset = Number(url.searchParams.get("offset") ?? 0);
      const n = Math.max(0, Math.min(limit, total - offset));
      return jsonResponse({ items: Array.from({ length: n }, (_, i) => slot(offset + i)), total, limit, offset });
    }
    return errorResponse(404, "not_found", "Not found");
  };
}

/** Route table keyed by "METHOD /path". Venue endpoints are served by default. */
export function routes(table: Record<string, Handler> = {}): Handler {
  const all: Record<string, Handler> = {
    "GET /venues": () => jsonResponse({ items: [VENUE], total: 1, limit: 100, offset: 0 }),
    "GET /venues/v1": () => jsonResponse(VENUE),
    "GET /venues/v1/rooms": () => jsonResponse([ROOM]),
    "GET /policies/cancellation": () => jsonResponse(POLICY),
    ...table,
  };
  return (url, init) => {
    const key = `${init.method ?? "GET"} ${url.pathname}`;
    const handler = all[key];
    return handler ? handler(url, init) : errorResponse(404, "not_found", `No mock for ${key}`);
  };
}

/** Pretends a refresh token is stored and the server accepts it; /auth/me returns the given role. */
export function withSession(inner: Handler, role: User["role"] = "user"): Handler {
  tokenStore.set("stale", "r-saved");
  return (url, init) => {
    if (url.pathname === "/auth/refresh") return jsonResponse(PAIR);
    if (url.pathname === "/auth/me") return jsonResponse({ ...USER, role });
    return inner(url, init);
  };
}

export function requestsTo(fn: ReturnType<typeof mockFetch>, method: string, pathname: string) {
  return fn.mock.calls
    .map((c) => ({ url: new URL(String(c[0])), init: (c[1] ?? {}) as RequestInit }))
    .filter((r) => r.init.method === method && r.url.pathname === pathname);
}

export function renderApp(route = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
