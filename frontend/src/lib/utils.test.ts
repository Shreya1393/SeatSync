import { describe, expect, it } from "vitest";
import { cn } from "./utils";

describe("cn", () => {
  it("lets later Tailwind utilities override earlier conflicting ones", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
  });

  it("drops falsy values and keeps conditional classes", () => {
    const active = false;
    expect(cn("a", active && "b", undefined, null, "c")).toBe("a c");
    expect(cn("a", !active && "b")).toBe("a b");
  });
});
