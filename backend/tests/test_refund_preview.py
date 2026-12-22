from datetime import datetime, timedelta, timezone

import pytest

from app.services.refunds import compute_refund, policy_tiers, preview_cancellation

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


def preview(lead: timedelta, *, status="confirmed", amount=10000, admin=False):
    return preview_cancellation(
        status=status, amount_cents=amount, slot_start=NOW + lead, now=NOW, by_admin=admin)


def test_policy_tiers_describe_the_refund_schedule():
    assert policy_tiers() == [
        {"min_hours_before": 24, "refund_percent": 100},
        {"min_hours_before": 2, "refund_percent": 50},
        {"min_hours_before": 0, "refund_percent": 0},
    ]


@pytest.mark.parametrize("lead", [
    timedelta(days=3), timedelta(hours=24), timedelta(hours=23), timedelta(hours=2),
    timedelta(hours=1), timedelta(minutes=1),
])
def test_preview_agrees_with_the_real_refund_calculation(lead):
    p = preview(lead)
    d = compute_refund(amount_cents=10000, slot_start=NOW + lead, now=NOW)
    assert p.cancellable
    assert (p.percent, p.refund_cents, p.reason) == (d.percent, d.refund_cents, d.reason)


def test_a_cancelled_booking_cannot_be_cancelled_again():
    p = preview(timedelta(days=3), status="cancelled")
    assert (p.cancellable, p.reason, p.refund_cents) == (False, "already_cancelled", 0)


def test_users_cannot_cancel_after_the_slot_starts_but_admins_can():
    user = preview(timedelta(hours=-1))
    assert (user.cancellable, user.reason) == (False, "slot_started")
    admin = preview(timedelta(hours=-1), admin=True)
    assert (admin.cancellable, admin.reason, admin.percent, admin.refund_cents) == (True, "admin_cancellation", 100, 10000)
