const PREFIX = "seatsync.idem.";

function newKey(): string {
  const c = globalThis.crypto;
  if (c && typeof c.randomUUID === "function") return c.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${Math.random().toString(36).slice(2)}`;
}

/**
 * One idempotency key per hold, kept in sessionStorage. A double-click, a retry after a
 * timeout, or a page refresh re-sends the same key, so the server can never charge twice.
 */
export function getIdempotencyKey(holdId: string): string {
  const storageKey = PREFIX + holdId;
  let key = sessionStorage.getItem(storageKey);
  if (!key) {
    key = newKey();
    sessionStorage.setItem(storageKey, key);
  }
  return key;
}

export function clearIdempotencyKey(holdId: string): void {
  sessionStorage.removeItem(PREFIX + holdId);
}
