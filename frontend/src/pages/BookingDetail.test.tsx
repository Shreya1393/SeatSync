import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { booking, errorResponse, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession } from "../test/utils";

const B = booking();
const path = `/bookings/${B.id}`;

describe("BookingDetailPage", () => {
  it("shows the booking and payment details", async () => {
    mockFetch(withSession(routes({ [`GET ${path}`]: () => jsonResponse(B) })));
    renderApp(path);
    expect(await screen.findByRole("heading", { name: /booking details/i })).toBeInTheDocument();
    expect(screen.getByText("Central Library")).toBeInTheDocument();
    expect(screen.getByText("confirmed")).toBeInTheDocument();
    expect(screen.getByText("succeeded")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
  });

  it("cancels with a reason after an explicit confirmation and shows the refund", async () => {
    const cancelled = booking({
      status: "cancelled", cancelled_at: "2030-05-02T10:00:00Z",
      payment: { id: "p1", status: "refunded", amount_cents: 50000, refunded_cents: 50000, currency: "INR", provider_ref: "sim_abc" },
    });
    const fetchMock = mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`POST ${path}/cancel`]: () => jsonResponse(cancelled),
    })));
    renderApp(path);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    expect(requestsTo(fetchMock, "POST", `${path}/cancel`)).toHaveLength(0); // nothing sent yet
    await user.type(screen.getByLabelText(/reason/i), "Change of plans");
    await user.click(screen.getByRole("button", { name: "Confirm cancellation" }));

    expect(await screen.findByText("cancelled")).toBeInTheDocument();
    expect(screen.getByText("Refunded")).toBeInTheDocument();
    const [req] = requestsTo(fetchMock, "POST", `${path}/cancel`);
    expect(JSON.parse(String(req.init.body))).toEqual({ reason: "Change of plans" });
    expect(screen.queryByRole("button", { name: "Cancel booking" })).not.toBeInTheDocument();
  });

  it("shows the server message when the cancellation window has closed", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`POST ${path}/cancel`]: () => errorResponse(409, "cancellation_window_closed", "The cancellation window has closed"),
    })));
    renderApp(path);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    await user.click(screen.getByRole("button", { name: "Confirm cancellation" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The cancellation window has closed");
  });

  it("lets the user back out without sending anything", async () => {
    const fetchMock = mockFetch(withSession(routes({ [`GET ${path}`]: () => jsonResponse(B) })));
    renderApp(path);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    await user.click(screen.getByRole("button", { name: "Keep booking" }));
    expect(screen.getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
    expect(requestsTo(fetchMock, "POST", `${path}/cancel`)).toHaveLength(0);
  });
});
