import { describe, expect, it } from "vitest";
import { ApiError } from "./client";
import { shouldRetry } from "./queryClient";

const err = (status: number) => new ApiError(status, "x", "x");

describe("shouldRetry", () => {
  it("never retries client errors", () => {
    for (const status of [400, 401, 404, 409, 422, 429]) expect(shouldRetry(0, err(status))).toBe(false);
  });

  it("retries server errors and network failures twice", () => {
    for (const status of [0, 500, 502, 503]) {
      expect(shouldRetry(0, err(status))).toBe(true);
      expect(shouldRetry(1, err(status))).toBe(true);
      expect(shouldRetry(2, err(status))).toBe(false);
    }
  });

  it("retries unknown errors the same way", () => {
    expect(shouldRetry(0, new Error("boom"))).toBe(true);
    expect(shouldRetry(2, new Error("boom"))).toBe(false);
  });
});
