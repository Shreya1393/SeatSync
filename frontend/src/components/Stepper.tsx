import { Check } from "lucide-react";
import { cn } from "../lib/utils";

const STEPS = ["Choose seats", "Hold", "Pay", "Confirmed"];

/** `current` is the index of the active step; pass STEPS.length (4) when every step is done. */
export default function Stepper({ current }: { current: number }) {
  return (
    <ol aria-label="Booking progress" className="mb-6 flex items-center gap-2 text-sm">
      {STEPS.map((label, i) => {
        const state = i < current ? "done" : i === current ? "current" : "todo";
        return (
          <li
            key={label}
            aria-current={state === "current" ? "step" : undefined}
            className={cn("flex items-center gap-2", state === "todo" ? "text-muted-foreground" : "text-foreground")}
          >
            <span
              className={cn(
                "flex size-6 items-center justify-center rounded-full border text-xs font-medium",
                state === "done" && "border-primary bg-primary text-primary-foreground",
                state === "current" && "border-primary text-primary",
              )}
            >
              {state === "done" ? <Check className="size-3.5" aria-hidden="true" /> : i + 1}
            </span>
            <span className={cn("hidden sm:inline", state === "current" && "font-semibold")}>{label}</span>
            {i < STEPS.length - 1 ? <span className="hidden h-px w-6 bg-border sm:block" aria-hidden="true" /> : null}
          </li>
        );
      })}
    </ol>
  );
}
