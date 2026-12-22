import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { nextDays } from "../lib/dates";
import { catalogHandler, mockFetch, renderApp } from "../test/utils";

const slotCalls = (fn: ReturnType<typeof mockFetch>) =>
  fn.mock.calls.map((c) => new URL(String(c[0]))).filter((u) => u.pathname === "/slots");

describe("search quick filters", () => {
  it("offers Any date plus the next 14 days", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    const group = await screen.findByRole("group", { name: "Choose a date" });
    expect(within(group).getAllByRole("button")).toHaveLength(15);
    expect(within(group).getByRole("button", { name: "Any date" })).toHaveAttribute("aria-pressed", "true");
    expect(within(group).getByRole("button", { name: /^Today,/ })).toBeInTheDocument();
    expect(within(group).getByRole("button", { name: /^Tomorrow,/ })).toBeInTheDocument();
  });

  it("filters by the chosen day", async () => {
    const fetchMock = mockFetch(catalogHandler(3));
    renderApp("/");
    const tomorrow = nextDays(2)[1].iso;
    const chip = await screen.findByRole("button", { name: /^Tomorrow,/ });
    await userEvent.setup().click(chip);
    await waitFor(() => expect(slotCalls(fetchMock).some((u) => u.searchParams.get("date") === tomorrow)).toBe(true));
    expect(screen.getByRole("button", { name: /^Tomorrow,/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Any date" })).toHaveAttribute("aria-pressed", "false");
  });

  it.skip("filters by time of day and clears it again", async () => {
    const fetchMock = mockFetch(catalogHandler(3));
    renderApp("/");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Morning" }));
    await waitFor(() => expect(slotCalls(fetchMock).at(-1)!.searchParams.get("time_of_day")).toBe("morning"));
    expect(screen.getByRole("button", { name: "Morning" })).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: "Any time" }));
    await waitFor(() => expect(slotCalls(fetchMock).at(-1)!.searchParams.get("time_of_day")).toBeNull());
  });

  it("restores the time of day from the URL", async () => {
    const fetchMock = mockFetch(catalogHandler(2));
    renderApp("/?time_of_day=evening");
    expect(await screen.findByRole("button", { name: "Evening" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(slotCalls(fetchMock).at(-1)!.searchParams.get("time_of_day")).toBe("evening"));
  });

  it("ignores an unknown time of day in the URL", async () => {
    const fetchMock = mockFetch(catalogHandler(2));
    renderApp("/?time_of_day=midnight");
    expect(await screen.findByRole("button", { name: "Any time" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(slotCalls(fetchMock).length).toBeGreaterThan(0));
    expect(slotCalls(fetchMock).at(-1)!.searchParams.get("time_of_day")).toBeNull();
  });

  it("Reset clears the date and time filters together", async () => {
    const fetchMock = mockFetch(catalogHandler(2));
    renderApp("/?time_of_day=morning&date=2030-06-01");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Reset filters" }));
    await waitFor(() => {
      const last = slotCalls(fetchMock).at(-1)!;
      expect(last.searchParams.get("time_of_day")).toBeNull();
      expect(last.searchParams.get("date")).toBeNull();
    });
  });

  it("shows how long each slot lasts", async () => {
    mockFetch(catalogHandler(1));
    renderApp("/");
    expect(await screen.findByText("· 1 hr")).toBeInTheDocument();
  });
});
