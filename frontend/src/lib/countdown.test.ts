import { describe, expect, it } from "vitest";
import { formatCountdown, secondsLeft } from "./countdown";

describe("countdown", () => {
  it("formats mm:ss with padding", () => {
    expect(formatCountdown(0)).toBe("00:00");
    expect(formatCountdown(65)).toBe("01:05");
    expect(formatCountdown(600)).toBe("10:00");
    expect(formatCountdown(-4)).toBe("00:00");
  });

  it("rounds partial seconds up and never goes negative", () => {
    const now = Date.parse("2030-01-01T00:00:00Z");
    expect(secondsLeft("2030-01-01T00:00:01.200Z", now)).toBe(2);
    expect(secondsLeft("2030-01-01T00:01:00Z", now)).toBe(60);
    expect(secondsLeft("2029-12-31T23:59:00Z", now)).toBe(0);
  });
});
