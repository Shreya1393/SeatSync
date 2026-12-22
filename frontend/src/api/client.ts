import { tokenStore } from "../auth/tokenStore";
import type { ApiErrorBody, TokenPair } from "./types";

export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
    public requestId: string | null = null,
    public retryAfter: number | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Maps FastAPI validation details ({field: "body.email", message}) to {email: message}. */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (Array.isArray(this.details)) {
      for (const d of this.details as Array<{ field?: string; message?: string }>) {
        if (d.field && d.message) out[d.field.replace(/^body\./, "")] = d.message;
      }
    }
    return out;
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

export interface RequestOptions {
  method?: string;
  body?: unknown;
  query?: Query;
  auth?: boolean;
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

let onAuthLost: (() => void) | null = null;
export function setAuthLostHandler(fn: (() => void) | null): void {
  onAuthLost = fn;
}

/** `base` may be absolute ("https://api.example.com") or same-origin relative ("/api"). */
export function buildUrl(path: string, query?: Query, base: string = API_URL): string {
  const url = new URL(base.replace(/\/$/, "") + path, window.location.origin);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function parseError(res: Response): Promise<ApiError> {
  let body: Partial<ApiErrorBody> | null = null;
  try {
    body = (await res.json()) as Partial<ApiErrorBody>;
  } catch {
    /* response was not JSON */
  }
  const e = body?.error;
  const retry = res.headers.get("Retry-After");
  return new ApiError(
    res.status,
    e?.code ?? "http_error",
    e?.message ?? (res.statusText || "Request failed"),
    e?.details ?? null,
    e?.request_id ?? res.headers.get("X-Request-ID"),
    retry ? Number(retry) : null,
  );
}

async function send(path: string, opts: RequestOptions, token: string | null): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json", ...opts.headers };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  try {
    return await fetch(buildUrl(path, opts.query), {
      method: opts.method ?? "GET",
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
    });
  } catch (error) {
    if ((error as { name?: string } | null)?.name === "AbortError") throw error; // cancelled on purpose
    throw new ApiError(0, "network_error", "Cannot reach the server. Check your connection and try again.");
  }
}

let refreshInFlight: Promise<boolean> | null = null;

/** Single-flight: refresh tokens rotate, so two parallel refreshes would look like token theft. */
export function refreshSession(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const refresh = tokenStore.getRefresh();
      if (!refresh) return false;
      try {
        const res = await send("/auth/refresh", { method: "POST", body: { refresh_token: refresh } }, null);
        if (!res.ok) {
          if (res.status === 401) tokenStore.clear(); // revoked or expired: the session is over
          return false;
        }
        const pair = (await res.json()) as TokenPair;
        tokenStore.set(pair.access_token, pair.refresh_token);
        return true;
      } catch {
        return false; // network error: keep the tokens and let the caller retry later
      }
    })().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

export async function apiFetch<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const useAuth = opts.auth ?? false;
  let res = await send(path, opts, useAuth ? tokenStore.getAccess() : null);

  if (res.status === 401 && useAuth && tokenStore.getRefresh()) {
    if (await refreshSession()) {
      res = await send(path, opts, tokenStore.getAccess());
    } else if (!tokenStore.getRefresh()) {
      onAuthLost?.();
    }
  }

  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
