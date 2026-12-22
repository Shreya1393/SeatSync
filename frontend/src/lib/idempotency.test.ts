import { describe, expect, it } from "vitest";
import { clearIdempotencyKey, getIdempotencyKey } from "./idempotency";

describe("idempotency keys", () => {
  it("returns the same key for the same hold", () => {
    expect(getIdempotencyKey("h1")).toBe(getIdempotencyKey("h1"));
  });

  it("uses different keys for different holds", () => {
    expect(getIdempotencyKey("h1")).not.toBe(getIdempotencyKey("h2"));
  });

  it("issues a fresh key after clearing, within the server's 1-128 char limit", () => {
    const first = getIdempotencyKey("h1");
    clearIdempotencyKey("h1");
    const second = getIdempotencyKey("h1");
    expect(second).not.toBe(first);
    expect(second.length).toBeGreaterThanOrEqual(1);
    expect(second.length).toBeLessThanOrEqual(128);
  });
});
