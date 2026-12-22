import { toISODate } from "./dates";

const DAY = 86_400_000;

function parse(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return Date.UTC(y, m - 1, d);
}

function format(ms: number): string {
  const d = new Date(ms);
  const mm = String(d.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(d.getUTCDate()).padStart(2, "0");
  return `${d.getUTCFullYear()}-${mm}-${dd}`;
}

/** The window of equal length that ends the day before `from`. Both bounds are inclusive. */
export function previousPeriod(from: string, to: string): { from: string; to: string } {
  const span = parse(to) - parse(from) + DAY;
  return { from: format(parse(from) - span), to: format(parse(from) - DAY) };
}

/** Relative change, or null when there is nothing to compare against. */
export function percentChange(current: number, previous: number): number | null {
  if (previous === 0) return current === 0 ? 0 : null;
  return (current - previous) / previous;
}

export interface Delta {
  text: string;
  tone: "up" | "down" | "flat";
}

const SUFFIX = "vs previous period";

export function describeDelta(kind: "points" | "percent", current: number, previous: number): Delta {
  const arrow = (n: number) => (n > 0 ? "▲" : "▼");
  const tone = (n: number): Delta["tone"] => (n > 0 ? "up" : "down");
  if (kind === "points") {
    const diff = current - previous;
    if (Math.abs(diff) < 0.05) return { text: `No change ${SUFFIX}`, tone: "flat" };
    return { text: `${arrow(diff)} ${Math.abs(diff).toFixed(1)} pts ${SUFFIX}`, tone: tone(diff) };
  }
  const change = percentChange(current, previous);
  if (change === null) return { text: `▲ new ${SUFFIX}`, tone: "up" };
  if (Math.abs(change) < 0.0005) return { text: `No change ${SUFFIX}`, tone: "flat" };
  const pct = Math.abs(change) * 100;
  return { text: `${arrow(change)} ${pct >= 10 ? pct.toFixed(0) : pct.toFixed(1)}% ${SUFFIX}`, tone: tone(change) };
}

export type PresetId = "next7" | "next30" | "last7" | "last30" | "month";

export const PRESETS: { id: PresetId; label: string }[] = [
  { id: "next7", label: "Next 7 days" },
  { id: "next30", label: "Next 30 days" },
  { id: "last7", label: "Last 7 days" },
  { id: "last30", label: "Last 30 days" },
  { id: "month", label: "This month" },
];

export function presetRange(id: PresetId, now: Date = new Date()): { from: string; to: string } {
  const y = now.getFullYear();
  const m = now.getMonth();
  const d = now.getDate();
  const day = (offset: number) => toISODate(new Date(y, m, d + offset));
  switch (id) {
    case "next7": return { from: day(0), to: day(6) };
    case "next30": return { from: day(0), to: day(29) };
    case "last7": return { from: day(-6), to: day(0) };
    case "last30": return { from: day(-29), to: day(0) };
    case "month": return { from: toISODate(new Date(y, m, 1)), to: toISODate(new Date(y, m + 1, 0)) };
  }
}
