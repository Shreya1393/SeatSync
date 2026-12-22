import { describe, expect, it, vi } from "vitest";
import { tokenStore } from "../auth/tokenStore";
import { errorResponse, jsonResponse, mockFetch } from "../test/utils";
import { ApiError, apiFetch, buildUrl, setAuthLostHandler } from "./client";

const PAIR = { access_token: "new", refresh_token: "r2", token_type: "bearer", expires_in: 900 };
const authHeader = (init: RequestInit) => (init.headers as Record<string, string>).Authorization;

describe("apiFetch", () => {
  it("adds the bearer token and builds the query string, skipping empty values", async () => {
    tokenStore.set("tok", "r1");
    const fetchMock = mockFetch(() => jsonResponse({ ok: true }));
    await apiFetch("/x", { auth: true, query: { a: 1, b: undefined, c: "z", d: "" } });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(new URL(url).search).toBe("?a=1&c=z");
    expect(authHeader(init)).toBe("Bearer tok");
  });

  it("does not send the token on unauthenticated calls", async () => {
    tokenStore.set("tok", "r1");
    const fetchMock = mockFetch(() => jsonResponse({}));
    await apiFetch("/public");
    expect(authHeader((fetchMock.mock.calls[0] as [string, RequestInit])[1])).toBeUndefined();
  });

  it("turns the server error envelope into an ApiError", async () => {
    mockFetch(() => errorResponse(409, "sold_out", "No capacity left", { slot: "s1" }));
    await expect(apiFetch("/x")).rejects.toMatchObject({
      name: "ApiError", status: 409, code: "sold_out", message: "No capacity left", requestId: "req-1",
    });
  });

  it("captures Retry-After on rate-limit errors", async () => {
    mockFetch(() => new Response(
      JSON.stringify({ error: { code: "rate_limited", message: "Slow down", details: null, request_id: null } }),
      { status: 429, headers: { "Content-Type": "application/json", "Retry-After": "7" } }));
    const err = await apiFetch("/x").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).retryAfter).toBe(7);
  });

  it("returns undefined for 204 responses", async () => {
    mockFetch(() => new Response(null, { status: 204 }));
    await expect(apiFetch("/x", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("maps validation details to field errors", () => {
    const err = new ApiError(422, "validation_error", "bad", [
      { field: "body.email", message: "invalid email" }, { field: "body.password", message: "too short" },
    ]);
    expect(err.fieldErrors()).toEqual({ email: "invalid email", password: "too short" });
  });

  it("refreshes once on 401 and retries the request", async () => {
    tokenStore.set("old", "r1");
    const calls: string[] = [];
    mockFetch((url, init) => {
      calls.push(url.pathname);
      if (url.pathname === "/auth/refresh") return jsonResponse(PAIR);
      return authHeader(init) === "Bearer new" ? jsonResponse({ ok: true }) : errorResponse(401, "invalid_token", "expired");
    });
    await expect(apiFetch("/me", { auth: true })).resolves.toEqual({ ok: true });
    expect(calls).toEqual(["/me", "/auth/refresh", "/me"]);
    expect(tokenStore.getRefresh()).toBe("r2");
  });

  it("shares a single refresh between concurrent 401s", async () => {
    tokenStore.set("old", "r1");
    let refreshCalls = 0;
    mockFetch(async (url, init) => {
      if (url.pathname === "/auth/refresh") {
        refreshCalls += 1;
        await new Promise((r) => setTimeout(r, 20));
        return jsonResponse(PAIR);
      }
      return authHeader(init) === "Bearer new" ? jsonResponse({ ok: true }) : errorResponse(401, "invalid_token", "expired");
    });
    const results = await Promise.all([1, 2, 3].map(() => apiFetch("/x", { auth: true })));
    expect(results).toHaveLength(3);
    expect(refreshCalls).toBe(1);
  });

  it("clears the session and notifies when the refresh token is rejected", async () => {
    tokenStore.set("old", "r1");
    const lost = vi.fn();
    setAuthLostHandler(lost);
    mockFetch((url) => url.pathname === "/auth/refresh"
      ? errorResponse(401, "invalid_token", "revoked")
      : errorResponse(401, "invalid_token", "expired"));
    await expect(apiFetch("/x", { auth: true })).rejects.toMatchObject({ status: 401 });
    expect(tokenStore.getAccess()).toBeNull();
    expect(tokenStore.getRefresh()).toBeNull();
    expect(lost).toHaveBeenCalledTimes(1);
  });

  it("never attempts a refresh for unauthenticated requests", async () => {
    tokenStore.set("old", "r1");
    const fetchMock = mockFetch(() => errorResponse(401, "invalid_credentials", "Invalid email or password"));
    await expect(apiFetch("/auth/login", { method: "POST", body: {} })).rejects.toMatchObject({ code: "invalid_credentials" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("buildUrl", () => {
  it("supports a same-origin relative base such as /api", () => {
    const url = new URL(buildUrl("/slots", { limit: 5, date: undefined }, "/api"));
    expect(url.origin).toBe(window.location.origin);
    expect(url.pathname).toBe("/api/slots");
    expect(url.search).toBe("?limit=5");
  });

  it("supports an absolute base and tolerates a trailing slash", () => {
    expect(buildUrl("/x", undefined, "https://api.example.com/")).toBe("https://api.example.com/x");
  });
});

describe("network failures", () => {
  it("turns a failed fetch into a typed network error", async () => {
    mockFetch(() => {
      throw new TypeError("Failed to fetch");
    });
    await expect(apiFetch("/x")).rejects.toMatchObject({
      name: "ApiError", status: 0, code: "network_error",
      message: "Cannot reach the server. Check your connection and try again.",
    });
  });

  it("lets deliberate aborts through untouched", async () => {
    mockFetch(() => {
      throw new DOMException("aborted", "AbortError");
    });
    await expect(apiFetch("/x")).rejects.toMatchObject({ name: "AbortError" });
  });

  it("keeps the session when only the refresh request cannot reach the server", async () => {
    tokenStore.set("old", "r1");
    mockFetch((url) => {
      if (url.pathname === "/auth/refresh") throw new TypeError("Failed to fetch");
      return errorResponse(401, "invalid_token", "expired");
    });
    await expect(apiFetch("/x", { auth: true })).rejects.toMatchObject({ status: 401 });
    expect(tokenStore.getRefresh()).toBe("r1");
  });
});
