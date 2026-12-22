import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  booking, errorResponse, jsonResponse, mockFetch, preview, renderApp, requestsTo, routes, withSession,
} from "../test/utils";

const B = booking();
const path = `/bookings/${B.id}`;
const previewPath = `${path}/cancellation-preview`;

const open = async () => {
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
  return user;
};

afterEach(() => {
  Reflect.deleteProperty(URL, "createObjectURL");
  Reflect.deleteProperty(URL, "revokeObjectURL");
  vi.restoreAllMocks();
});

describe("cancellation preview", () => {
  it("tells the user the refund before they confirm", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`GET ${previewPath}`]: () => jsonResponse(preview()),
    })));
    renderApp(path);
    await open();
    const text = await screen.findByText(/you will be refunded/i);
    expect(text).toHaveTextContent("₹500.00");
    expect(text).toHaveTextContent("100%");
  });

  it("explains when no refund applies", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`GET ${previewPath}`]: () => jsonResponse(preview({ refund_cents: 0, refund_percent: 0, reason: "late_cancellation" })),
    })));
    renderApp(path);
    await open();
    expect(await screen.findByText(/no refund applies at this point/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm cancellation" })).toBeEnabled();
  });

  it("blocks cancellation once the slot has started", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`GET ${previewPath}`]: () => jsonResponse(preview({ cancellable: false, reason: "slot_started", refund_cents: 0, refund_percent: 0 })),
    })));
    renderApp(path);
    await open();
    expect(await screen.findByText(/already started/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm cancellation" })).toBeDisabled();
  });

  it("falls back to the server's decision when the preview is unavailable", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`GET ${previewPath}`]: () => errorResponse(500, "internal_error", "boom"),
    })));
    renderApp(path);
    await open();
    expect(await screen.findByLabelText(/reason/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm cancellation" })).toBeEnabled();
  });

  it("only asks for a preview once the user opens the cancel dialog", async () => {
    const fetchMock = mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(B),
      [`GET ${previewPath}`]: () => jsonResponse(preview()),
    })));
    renderApp(path);
    await screen.findByRole("button", { name: "Cancel booking" });
    expect(requestsTo(fetchMock, "GET", previewPath)).toHaveLength(0);
    await open();
    await screen.findByText(/you will be refunded/i);
    expect(requestsTo(fetchMock, "GET", previewPath)).toHaveLength(1);
  });
});

describe("add to calendar", () => {
  it("downloads an .ics file for the booking", async () => {
    const create = vi.fn(() => "blob:test");
    Object.defineProperty(URL, "createObjectURL", { value: create, configurable: true, writable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: vi.fn(), configurable: true, writable: true });
    const names: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      names.push(this.download);
    });

    mockFetch(withSession(routes({ [`GET ${path}`]: () => jsonResponse(B) })));
    renderApp(path);
    await userEvent.setup().click(await screen.findByRole("button", { name: "Add to calendar" }));

    expect(create).toHaveBeenCalledTimes(1);
    expect(names).toEqual(["seatsync-b1000000.ics"]);
    const blob = (create.mock.calls[0] as unknown as [Blob])[0];
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.readAsText(blob);
    });
    expect(text).toContain("BEGIN:VCALENDAR");
    expect(text).toContain("SUMMARY:Seats at Central Library");
    expect(text).toContain("DTSTART:20300601T043000Z");
    expect(text).toContain("LOCATION:Central Library\\, Gorakhpur");
  });

  it("is not offered for cancelled bookings", async () => {
    mockFetch(withSession(routes({
      [`GET ${path}`]: () => jsonResponse(booking({ status: "cancelled", cancelled_at: "2030-05-02T10:00:00Z" })),
    })));
    renderApp(path);
    await screen.findByText("cancelled");
    expect(screen.queryByRole("button", { name: "Add to calendar" })).not.toBeInTheDocument();
  });
});
