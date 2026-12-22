import type { ComponentPropsWithoutRef } from "react";
import { cn } from "../../lib/utils";

/** Decorative placeholder: hidden from assistive tech; the container carries aria-busy. */
export function Skeleton({ className, ...props }: ComponentPropsWithoutRef<"div">) {
  return <div aria-hidden="true" className={cn("animate-pulse rounded-md bg-muted", className)} {...props} />;
}
