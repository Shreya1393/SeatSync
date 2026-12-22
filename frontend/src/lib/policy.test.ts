import { describe, expect, it } from "vitest";
import { policyLines } from "./policy";

describe("policyLines", () => {
  it("describes the three refund windows in order", () => {
    const lines = policyLines([
      { min_hours_before: 0, refund_percent: 0 },
      { min_hours_before: 24, refund_percent: 100 },
      { min_hours_before: 2, refund_percent: 50 },
    ]);
    expect(lines).toEqual([
      { when: "24 hours or more before the start", refund: "Full refund" },
      { when: "2 to 24 hours before the start", refund: "50% refund" },
      { when: "Less than 2 hours before the start", refund: "No refund" },
    ]);
  });

  it("copes with an empty schedule", () => {
    expect(policyLines([])).toEqual([]);
  });
});
