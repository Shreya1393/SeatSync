import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  SLOT_DETAIL, VENUE, errorResponse, hold, jsonResponse, mockFetch, renderApp, requestsTo, routes, withSession,
} from "../test/utils";

describe("SlotPage", () => {
  it("shows availability and asks anonymous visitors to log in", async () => {
    mockFetch(routes({
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "GET /venues/v1": () => jsonResponse(VENUE),
      "GET /venues/v1/rooms": () => jsonResponse([{ id: "r1", venue_id: "v1", name: "Room A" }]),
    }));
    renderApp("/slots/s1");
    expect(await screen.findByRole("heading", { name: "Central Library" })).toBeInTheDocument();
    expect(await screen.findByText(/Room A/)).toBeInTheDocument();
    expect(screen.getByText("Available now")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /log in to hold seats/i })).toBeInTheDocument();
  });

  it("places a hold for the chosen quantity and goes to checkout", async () => {
    const fetchMock = mockFetch(withSession(routes({
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "POST /holds": () => jsonResponse(hold(), { status: 201 }),
      "GET /holds/h1": () => jsonResponse(hold()),
    })));
    renderApp("/slots/s1");
    fireEvent.change(await screen.findByLabelText("Seats"), { target: { value: "2" } });
    await userEvent.setup().click(screen.getByRole("button", { name: "Hold seats" }));

    expect(await screen.findByText(/seats held for/i)).toBeInTheDocument();
    const [req] = requestsTo(fetchMock, "POST", "/holds");
    expect(JSON.parse(String(req.init.body))).toEqual({ slot_id: "s1", quantity: 2 });
  });

  it("resumes the existing hold when the server says the user already has one", async () => {
    mockFetch(withSession(routes({
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "POST /holds": () => errorResponse(409, "already_held", "You already hold a seat in this slot", { hold_id: "h1" }),
      "GET /holds/h1": () => jsonResponse(hold()),
    })));
    renderApp("/slots/s1");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Hold seats" }));
    expect(await screen.findByText(/seats held for/i)).toBeInTheDocument();
  });

  it("shows the server message when capacity ran out", async () => {
    mockFetch(withSession(routes({
      "GET /slots/s1": () => jsonResponse(SLOT_DETAIL),
      "POST /holds": () => errorResponse(409, "insufficient_capacity", "Not enough capacity left in this slot"),
    })));
    renderApp("/slots/s1");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Hold seats" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not enough capacity left in this slot");
  });

  it("disables holding when nothing is available", async () => {
    mockFetch(withSession(routes({
      "GET /slots/s1": () => jsonResponse({ ...SLOT_DETAIL, available: 0, booked_count: 6, held: 0 }),
    })));
    renderApp("/slots/s1");
    expect(await screen.findByRole("button", { name: "Sold out" })).toBeDisabled();
  });
});
