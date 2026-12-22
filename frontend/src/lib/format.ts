export function formatMoney(cents: number, currency: string): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(cents / 100);
}

/** "Sat 01 Jun, 10:00 - 11:00" in the venue's own timezone, regardless of the browser's. */
export function formatSlotTime(startIso: string, endIso: string, timeZone?: string): string {
  const day = new Intl.DateTimeFormat("en-GB", {
    weekday: "short", day: "2-digit", month: "short",
    hour: "2-digit", minute: "2-digit", hour12: false, timeZone,
  }).format(new Date(startIso));
  const end = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit", minute: "2-digit", hour12: false, timeZone,
  }).format(new Date(endIso));
  return `${day} - ${end}`;
}

export function formatDateTime(iso: string, timeZone?: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: false, timeZone,
  }).format(new Date(iso));
}

export function formatPercent(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

export function shortId(id: string): string {
  return id.slice(0, 8);
}

/** "1 hr", "45 min" or "1 hr 30 min" between two instants. */
export function formatDuration(startIso: string, endIso: string): string {
  const minutes = Math.max(0, Math.round((new Date(endIso).getTime() - new Date(startIso).getTime()) / 60000));
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} min`;
  return m === 0 ? `${h} hr` : `${h} hr ${m} min`;
}
