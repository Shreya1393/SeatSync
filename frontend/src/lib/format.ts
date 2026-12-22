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
