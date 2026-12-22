import { describe, expect, it } from "vitest";
import { formatDateTime, formatDuration, formatMoney, formatPercent, formatSlotTime, shortId } from "./format";

describe("format", () => {
  it("formats cents as currency", () => {
    expect(formatMoney(25000, "INR")).toMatch(/250\.00/);
  });

  it("renders slot times in the venue timezone, not the browser's", () => {
    const text = formatSlotTime("2030-06-01T04:30:00Z", "2030-06-01T05:30:00Z", "Asia/Kolkata");
    expect(text).toContain("10:00");
    expect(text).toContain("11:00");
    const utc = formatSlotTime("2030-06-01T04:30:00Z", "2030-06-01T05:30:00Z", "UTC");
    expect(utc).toContain("04:30");
  });

  it("formats date-times, percentages and short ids", () => {
    expect(formatDateTime("2030-06-01T04:30:00Z", "UTC")).toContain("04:30");
    expect(formatPercent(0.6167)).toBe("61.7%");
    expect(formatPercent(0)).toBe("0.0%");
    expect(shortId("b1000000-aaaa-bbbb-cccc-000000000000")).toBe("b1000000");
  });

  it("describes durations", () => {
    expect(formatDuration("2030-06-01T04:30:00Z", "2030-06-01T05:30:00Z")).toBe("1 hr");
    expect(formatDuration("2030-06-01T04:30:00Z", "2030-06-01T05:15:00Z")).toBe("45 min");
    expect(formatDuration("2030-06-01T04:30:00Z", "2030-06-01T06:00:00Z")).toBe("1 hr 30 min");
  });
});
