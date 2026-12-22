import { useEffect, useState } from "react";

export function secondsLeft(expiresAtIso: string, now: number = Date.now()): number {
  return Math.max(0, Math.ceil((new Date(expiresAtIso).getTime() - now) / 1000));
}

export function formatCountdown(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

/** Seconds until `expiresAt`, re-rendering once a second. The server stays the authority on expiry. */
export function useCountdown(expiresAt: string | undefined): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!expiresAt) return;
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [expiresAt]);
  return expiresAt ? secondsLeft(expiresAt, now) : 0;
}
