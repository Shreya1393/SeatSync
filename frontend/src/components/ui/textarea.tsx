import type { ComponentPropsWithoutRef } from "react";
import { cn } from "../../lib/utils";

export function Textarea({ className, ...props }: ComponentPropsWithoutRef<"textarea">) {
  return (
    <textarea
      className={cn(
        "flex min-h-20 w-full rounded-md border border-input bg-background px-3 py-2 text-sm placeholder:text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}
