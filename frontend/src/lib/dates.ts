/** Local calendar date as YYYY-MM-DD (not UTC, so "today" matches the user's wall clock). */
export function toISODate(d: Date): string {
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mm}-${dd}`;
}

export interface DayOption {
  iso: string;
  top: string;
  bottom: string;
}

export function nextDays(count: number, from: Date = new Date()): DayOption[] {
  const weekday = new Intl.DateTimeFormat("en-GB", { weekday: "short" });
  const dayMonth = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(from.getFullYear(), from.getMonth(), from.getDate() + i);
    return {
      iso: toISODate(d),
      top: i === 0 ? "Today" : i === 1 ? "Tomorrow" : weekday.format(d),
      bottom: dayMonth.format(d),
    };
  });
}

/** "2030-06-01" becomes "01 Jun"; anything that is not a plain date is returned unchanged. */
export function shortDayLabel(label: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(label)) return label;
  return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", timeZone: "UTC" }).format(new Date(`${label}T00:00:00Z`));
}
