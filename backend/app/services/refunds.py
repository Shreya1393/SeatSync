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


def policy_tiers() -> list[dict[str, int]]:
    """The refund schedule as data, so the UI never has to duplicate the rules."""
    return [
        {"min_hours_before": int(FULL_REFUND_WINDOW.total_seconds() // 3600), "refund_percent": 100},
        {"min_hours_before": int(PARTIAL_REFUND_WINDOW.total_seconds() // 3600),
         "refund_percent": PARTIAL_REFUND_PERCENT},
        {"min_hours_before": 0, "refund_percent": 0},
    ]


@dataclass(frozen=True)
class PreviewResult:
    cancellable: bool
    reason: str
    percent: int
    refund_cents: int


def preview_cancellation(
    *, status: str, amount_cents: int, slot_start: datetime, now: datetime, by_admin: bool = False
) -> PreviewResult:
    """What cancelling right now would do. Mirrors cancel_booking's rules."""
    if status == "cancelled":
        return PreviewResult(False, "already_cancelled", 0, 0)
    if not by_admin and not is_cancellable_by_user(slot_start, now):
        return PreviewResult(False, "slot_started", 0, 0)
    d = compute_refund(amount_cents=amount_cents, slot_start=slot_start, now=now, by_admin=by_admin)
    return PreviewResult(True, d.reason, d.percent, d.refund_cents)
