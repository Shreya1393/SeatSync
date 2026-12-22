import { describe, expect, it } from "vitest";
import { nextDays, shortDayLabel, toISODate } from "./dates";

describe("dates", () => {
  it("formats the local calendar date with zero padding", () => {
    expect(toISODate(new Date(2030, 0, 5, 23, 59))).toBe("2030-01-05");
    expect(toISODate(new Date(2030, 11, 31, 0, 0))).toBe("2030-12-31");
  });

  it("lists consecutive days starting today, crossing month and year ends", () => {
    const days = nextDays(4, new Date(2030, 11, 30, 15, 0));
    expect(days.map((d) => d.iso)).toEqual(["2030-12-30", "2030-12-31", "2031-01-01", "2031-01-02"]);
    expect(days[0].top).toBe("Today");
    expect(days[1].top).toBe("Tomorrow");
    expect(days[2].top).toMatch(/^[A-Z][a-z]{2}$/);
  });

  it("shortens plain dates for chart labels and leaves other labels alone", () => {
    expect(shortDayLabel("2030-06-01")).toBe("01 Jun");
    expect(shortDayLabel("Central Library")).toBe("Central Library");
  });
});
