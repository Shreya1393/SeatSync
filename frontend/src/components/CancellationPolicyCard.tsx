import { ShieldCheck } from "lucide-react";
import { useCancellationPolicy } from "../api/queries";
import { policyLines } from "../lib/policy";

/** Shows the refund schedule before paying. Quietly renders nothing if the policy cannot be loaded. */
export default function CancellationPolicyCard() {
  const { data } = useCancellationPolicy();
  if (!data || data.tiers.length === 0) return null;
  return (
    <section aria-labelledby="policy-heading" className="rounded-lg border bg-muted/30 p-4">
      <h3 id="policy-heading" className="mb-2 flex items-center gap-2 text-sm font-semibold">
        <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
        Cancellation policy
      </h3>
      <ul className="grid gap-1 text-sm">
        {policyLines(data.tiers).map((line) => (
          <li key={line.when} className="flex justify-between gap-4">
            <span className="text-muted-foreground">{line.when}</span>
            <span className="font-medium">{line.refund}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted-foreground">You can cancel any time until the slot starts.</p>
    </section>
  );
}
