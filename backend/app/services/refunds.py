from dataclasses import dataclass
from datetime import datetime, timedelta

FULL_REFUND_WINDOW = timedelta(hours=24)
PARTIAL_REFUND_WINDOW = timedelta(hours=2)
PARTIAL_REFUND_PERCENT = 50


@dataclass(frozen=True)
class RefundDecision:
    refund_cents: int
    percent: int
    reason: str


def is_cancellable_by_user(slot_start: datetime, now: datetime) -> bool:
    return slot_start > now


def compute_refund(
    *, amount_cents: int, slot_start: datetime, now: datetime, by_admin: bool = False
) -> RefundDecision:
    """Simulated refund policy. Integer math, rounded down in the platform's favour."""
    if by_admin:
        percent, reason = 100, "admin_cancellation"
    else:
        lead = slot_start - now
        if lead >= FULL_REFUND_WINDOW:
            percent, reason = 100, "full_refund"
        elif lead >= PARTIAL_REFUND_WINDOW:
            percent, reason = PARTIAL_REFUND_PERCENT, "partial_refund"
        else:
            percent, reason = 0, "late_cancellation"
    return RefundDecision(amount_cents * percent // 100, percent, reason)
