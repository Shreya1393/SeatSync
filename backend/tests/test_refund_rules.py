from datetime import datetime, timedelta, timezone

import pytest

from app.services.refunds import compute_refund, is_cancellable_by_user

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


def decide(lead: timedelta, amount: int = 10000, admin: bool = False):
    return compute_refund(amount_cents=amount, slot_start=NOW + lead, now=NOW, by_admin=admin)


@pytest.mark.parametrize("lead, percent", [
    (timedelta(days=7), 100),
    (timedelta(hours=24), 100),
    (timedelta(hours=24) - timedelta(seconds=1), 50),
    (timedelta(hours=2), 50),
    (timedelta(hours=2) - timedelta(seconds=1), 0),
    (timedelta(minutes=1), 0),
])
def test_refund_percentage_depends_on_lead_time(lead, percent):
    d = decide(lead)
    assert d.percent == percent and d.refund_cents == 10000 * percent // 100


def test_rounding_goes_down_in_platform_favour():
    assert decide(timedelta(hours=5), amount=333).refund_cents == 166


def test_admin_cancellation_is_always_a_full_refund():
    assert decide(timedelta(minutes=1), admin=True).refund_cents == 10000
    assert decide(timedelta(hours=-3), admin=True).refund_cents == 10000


def test_free_bookings_refund_nothing():
    assert decide(timedelta(days=3), amount=0).refund_cents == 0


@pytest.mark.parametrize("amount", [0, 1, 99, 10000, 123457])
@pytest.mark.parametrize("lead_h", [-1, 0, 1, 2, 23, 24, 100])
def test_refund_is_never_negative_or_above_the_amount(amount, lead_h):
    d = decide(timedelta(hours=lead_h), amount=amount)
    assert 0 <= d.refund_cents <= amount


def test_users_can_only_cancel_before_the_slot_starts():
    assert is_cancellable_by_user(NOW + timedelta(seconds=1), NOW)
    assert not is_cancellable_by_user(NOW, NOW)
    assert not is_cancellable_by_user(NOW - timedelta(hours=1), NOW)
