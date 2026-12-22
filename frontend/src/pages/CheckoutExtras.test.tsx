import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  SLOT_DETAIL, booking, errorResponse, hold, jsonResponse, mockFetch, renderApp, routes, withSession,
} from "../test/utils";

const BOOKING = booking();
const base = {
  "GET /holds/h1": () => jsonResponse(hold()),
  "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
  "POST /bookings": () => jsonResponse(BOOKING, { status: 201 }),
  [`GET /bookings/${BOOKING.id}`]: () => jsonResponse(BOOKING),
};
const currentStep = () => document.querySelector('[aria-current="step"]');

describe("Checkout cancellation policy and progress", () => {
  it("shows the refund schedule before paying", async () => {
    mockFetch(withSession(routes(base)));
    renderApp("/checkout/h1");
    expect(await screen.findByRole("heading", { name: "Cancellation policy" })).toBeInTheDocument();
    expect(screen.getByText("24 hours or more before the start")).toBeInTheDocument();
    expect(screen.getByText("Full refund")).toBeInTheDocument();
    expect(screen.getByText("50% refund")).toBeInTheDocument();
    expect(screen.getByText("No refund")).toBeInTheDocument();
  });

  it("marks Pay as the current step", async () => {
    mockFetch(withSession(routes(base)));
    renderApp("/checkout/h1");
    const steps = within(await screen.findByRole("list", { name: "Booking progress" })).getAllByRole("listitem");
    expect(steps).toHaveLength(4);
    expect(steps[2]).toHaveAttribute("aria-current", "step");
    expect(steps[0]).not.toHaveAttribute("aria-current");
  });

  it("still lets the user pay when the policy cannot be loaded", async () => {
    mockFetch(withSession(routes({ ...base, "GET /policies/cancellation": () => errorResponse(500, "internal_error", "boom") })));
    renderApp("/checkout/h1");
    expect(await screen.findByRole("button", { name: /^pay/i })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Cancellation policy" })).not.toBeInTheDocument();
  });

  it("moves back to the Hold step and hides the policy when the hold has expired", async () => {
    mockFetch(withSession(routes({ ...base, "GET /holds/h1": () => jsonResponse(hold({ status: "expired", expiresInSeconds: -5 })) })));
    renderApp("/checkout/h1");
    await screen.findByText(/your hold has expired/i);
    expect(currentStep()).toHaveTextContent("Hold");
    expect(screen.queryByRole("heading", { name: "Cancellation policy" })).not.toBeInTheDocument();
  });

  it("celebrates a fresh booking and offers the calendar file", async () => {
    mockFetch(withSession(routes(base)));
    renderApp("/checkout/h1");
    await userEvent.setup().click(await screen.findByRole("button", { name: /^pay/i }));
    expect(await screen.findByRole("heading", { name: "You are booked" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add to calendar" })).toBeInTheDocument();
    expect(currentStep()).toBeNull(); // every step is complete
  });
});
