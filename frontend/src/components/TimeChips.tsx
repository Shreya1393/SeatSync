import { Clock, Sun, Sunrise, Sunset, type LucideIcon } from "lucide-react";
import type { TimeOfDay } from "../api/types";
import { cn } from "../lib/utils";

const OPTIONS: { value: TimeOfDay | ""; label: string; hint: string; icon: LucideIcon }[] = [
  { value: "", label: "Any time", hint: "", icon: Clock },
  { value: "morning", label: "Morning", hint: "before 12:00", icon: Sunrise },
  { value: "afternoon", label: "Afternoon", hint: "12:00 to 17:00", icon: Sun },
  { value: "evening", label: "Evening", hint: "17:00 onwards", icon: Sunset },
];

export function parseTimeOfDay(raw: string | null): TimeOfDay | "" {
  return raw === "morning" || raw === "afternoon" || raw === "evening" ? raw : "";
}

interface Props {
  value: TimeOfDay | "";
  onChange: (value: TimeOfDay | "") => void;
}

export default function TimeChips({ value, onChange }: Props) {
  return (
    <div role="group" aria-label="Time of day" className="flex flex-wrap gap-2">
      {OPTIONS.map(({ value: v, label, hint, icon: Icon }) => (
        <button
          key={label}
          type="button"
          aria-pressed={value === v}
          title={hint || undefined}
          onClick={() => onChange(v)}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
            value === v ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-accent",
          )}
        >
          <Icon className="size-4" aria-hidden="true" />
          {label}
        </button>
      ))}
    </div>
  );
}
