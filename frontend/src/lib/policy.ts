import type { PolicyTier } from "../api/types";

export interface PolicyLine {
  when: string;
  refund: string;
}

/** Turns the server's refund schedule into readable lines, longest lead time first. */
export function policyLines(tiers: PolicyTier[]): PolicyLine[] {
  const sorted = [...tiers].sort((a, b) => b.min_hours_before - a.min_hours_before);
  return sorted.map((tier, i) => {
    const upper = i === 0 ? null : sorted[i - 1].min_hours_before;
    let when: string;
    if (upper === null) when = `${tier.min_hours_before} hours or more before the start`;
    else if (tier.min_hours_before === 0) when = `Less than ${upper} hours before the start`;
    else when = `${tier.min_hours_before} to ${upper} hours before the start`;
    const refund =
      tier.refund_percent === 100 ? "Full refund" : tier.refund_percent === 0 ? "No refund" : `${tier.refund_percent}% refund`;
    return { when, refund };
  });
}
