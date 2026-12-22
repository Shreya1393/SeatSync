import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  SLOT_DETAIL, booking, errorResponse, hold, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession,
} from "../test/utils";

const BOOKING = booking();
const keyOf = (init: RequestInit) => (init.headers as Record<string, string>)["Idempotency-Key"];

describe("CheckoutPage", () => {
  it("counts down, pays with an idempotency key and lands on the booking", async () => {
    const fetchMock = mockFetch(withSession(routes({
      "GET /holds/h1": () => jsonResponse(hold()),
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "POST /bookings": () => jsonResponse(BOOKING, { status: 201 }),
      [`GET /bookings/${BOOKING.id}`]: () => jsonResponse(BOOKING),
    })));
    renderApp("/checkout/h1");
    expect(await screen.findByText(/^\d{2}:\d{2}$/)).toBeInTheDocument();
    await userEvent.setup().click(await screen.findByRole("button", { name: /^pay/i }));

    expect(await screen.findByRole("heading", { name: /booking details/i })).toBeInTheDocument();
    const [req] = requestsTo(fetchMock, "POST", "/bookings");
    expect(JSON.parse(String(req.init.body))).toEqual({ hold_id: "h1" });
    expect(keyOf(req.init).length).toBeGreaterThan(0);
  });

  it("reuses the same idempotency key when retrying after a payment failure", async () => {
    let attempts = 0;
    const fetchMock = mockFetch(withSession(routes({
      "GET /holds/h1": () => jsonResponse(hold()),
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "POST /bookings": () => {
        attempts += 1;
        return attempts === 1
          ? errorResponse(402, "payment_failed", "Payment could not be processed")
          : jsonResponse(BOOKING, { status: 201 });
      },
      [`GET /bookings/${BOOKING.id}`]: () => jsonResponse(BOOKING),
    })));
    renderApp("/checkout/h1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /^pay/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Payment could not be processed");
    expect(screen.getByText(/cannot be charged twice/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^pay/i }));
    await screen.findByRole("heading", { name: /booking details/i });

    const keys = requestsTo(fetchMock, "POST", "/bookings").map((r) => keyOf(r.init));
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  it("shows an expired hold with a way back and no pay button", async () => {
    mockFetch(withSession(routes({
      "GET /holds/h1": () => jsonResponse(hold({ status: "expired", expiresInSeconds: -5 })),
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
    })));
    renderApp("/checkout/h1");
    expect(await screen.findByText(/your hold has expired/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /choose seats again/i })).toHaveAttribute("href", "/slots/s1");
    expect(screen.queryByRole("button", { name: /^pay/i })).not.toBeInTheDocument();
  });

  it("releases the seats and returns to the slot page", async () => {
    const fetchMock = mockFetch(withSession(routes({
      "GET /holds/h1": () => jsonResponse(hold()),
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "DELETE /holds/h1": () => new Response(null, { status: 204 }),
    })));
    renderApp("/checkout/h1");
    await userEvent.setup().click(await screen.findByRole("button", { name: /release seats/i }));
    expect(await screen.findByText("Available now")).toBeInTheDocument();
    expect(requestsTo(fetchMock, "DELETE", "/holds/h1")).toHaveLength(1);
  });
});
