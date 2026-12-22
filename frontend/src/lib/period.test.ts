import { describe, expect, it } from "vitest";
import { describeDelta, percentChange, presetRange, previousPeriod } from "./period";

describe("previousPeriod", () => {
  it("returns the equally long window before the given one", () => {
    expect(previousPeriod("2030-05-01", "2030-05-30")).toEqual({ from: "2030-04-01", to: "2030-04-30" });
    expect(previousPeriod("2030-06-10", "2030-06-10")).toEqual({ from: "2030-06-09", to: "2030-06-09" });
  });

  it("crosses month and year boundaries", () => {
    expect(previousPeriod("2031-01-01", "2031-01-07")).toEqual({ from: "2030-12-25", to: "2030-12-31" });
    expect(previousPeriod("2030-03-01", "2030-03-31")).toEqual({ from: "2030-01-29", to: "2030-02-28" });
  });
});

describe("percentChange", () => {
  it("handles growth, decline and a zero baseline", () => {
    expect(percentChange(150, 100)).toBeCloseTo(0.5);
    expect(percentChange(50, 100)).toBeCloseTo(-0.5);
    expect(percentChange(0, 0)).toBe(0);
    expect(percentChange(5, 0)).toBeNull();
  });
});

describe("describeDelta", () => {
  it("reports percentage points for rates", () => {
    expect(describeDelta("points", 61.67, 50)).toEqual({ text: "▲ 11.7 pts vs previous period", tone: "up" });
    expect(describeDelta("points", 40, 50)).toEqual({ text: "▼ 10.0 pts vs previous period", tone: "down" });
    expect(describeDelta("points", 50, 50.01).tone).toBe("flat");
  });

  it("reports relative change for counts and money", () => {
    expect(describeDelta("percent", 20, 10)).toEqual({ text: "▲ 100% vs previous period", tone: "up" });
    expect(describeDelta("percent", 105, 100).text).toBe("▲ 5.0% vs previous period");
    expect(describeDelta("percent", 5, 10)).toEqual({ text: "▼ 50% vs previous period", tone: "down" });
    expect(describeDelta("percent", 3, 0).text).toBe("▲ new vs previous period");
    expect(describeDelta("percent", 0, 0).tone).toBe("flat");
  });
});

describe("presetRange", () => {
  const now = new Date(2030, 5, 15, 13, 0);
  it("builds forward and backward windows around today", () => {
    expect(presetRange("next7", now)).toEqual({ from: "2030-06-15", to: "2030-06-21" });
    expect(presetRange("next30", now)).toEqual({ from: "2030-06-15", to: "2030-07-14" });
    expect(presetRange("last7", now)).toEqual({ from: "2030-06-09", to: "2030-06-15" });
    expect(presetRange("last30", now)).toEqual({ from: "2030-05-17", to: "2030-06-15" });
  });

  it("covers the whole current month", () => {
    expect(presetRange("month", now)).toEqual({ from: "2030-06-01", to: "2030-06-30" });
    expect(presetRange("month", new Date(2032, 1, 10))).toEqual({ from: "2032-02-01", to: "2032-02-29" });
  });
});
