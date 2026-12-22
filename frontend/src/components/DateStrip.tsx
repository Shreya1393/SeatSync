import { useMemo } from "react";
import { nextDays } from "../lib/dates";
import { cn } from "../lib/utils";

interface Props {
  value: string; // "" means any date
  onChange: (date: string) => void;
  days?: number;
}

const chip = (selected: boolean) =>
  cn(
    "flex min-w-[4.5rem] shrink-0 flex-col items-center rounded-lg border px-3 py-2 text-sm transition-colors",
    selected ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-accent",
  );

export default function DateStrip({ value, onChange, days = 14 }: Props) {
  const options = useMemo(() => nextDays(days), [days]);
  return (
    <div role="group" aria-label="Choose a date" className="flex gap-2 overflow-x-auto pb-1">
      <button type="button" aria-label="Any date" aria-pressed={value === ""} className={chip(value === "")} onClick={() => onChange("")}>
        <span className="font-medium">Any date</span>
        <span className="text-xs opacity-80">All upcoming</span>
      </button>
      {options.map((d) => (
        <button
          key={d.iso}
          type="button"
          aria-pressed={value === d.iso}
          aria-label={`${d.top}, ${d.bottom}`}
          className={chip(value === d.iso)}
          onClick={() => onChange(d.iso)}
        >
          <span className="font-medium">{d.top}</span>
          <span className="text-xs opacity-80">{d.bottom}</span>
        </button>
      ))}
    </div>
  );
}
