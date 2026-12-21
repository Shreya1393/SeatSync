import logging
import smtplib

import pytest

from app.core.config import get_settings
from app.services import email as email_module
from app.services.email import (
    EmailError, EmailMessageData, process_email_event, render_booking_email, send_email,
)
from tests.api_helpers import make_booking, scalar, seed_slot, sql

PAYLOAD = {
    "booking_id": "b-123", "quantity": 2, "total_cents": 25000, "currency": "INR",
    "start_time": "2030-06-01T04:30:00+00:00", "end_time": "2030-06-01T05:30:00+00:00",
    "refund_cents": 12500,
}


def _render(event_type):
    return render_booking_email(event_type, PAYLOAD, to="a@example.com", full_name="Ann",
                                venue_name="Central Library", room_name="Quiet Room", tz="Asia/Kolkata")


def test_confirmation_email_content_uses_the_venue_timezone():
    msg = _render("booking.confirmed")
    assert msg.to == "a@example.com"
    assert msg.subject == "Booking confirmed: Central Library, 01 Jun 2030"
    for fragment in ("Hi Ann", "Central Library / Quiet Room", "10:00-11:00 IST",
                     "Seats:   2", "INR 250.00", "b-123"):
        assert fragment in msg.body, fragment
    assert "Refund" not in msg.body


def test_cancellation_email_includes_the_refund():
    msg = _render("booking.cancelled")
    assert msg.subject.startswith("Booking cancelled:")
    assert "Refund:  INR 125.00" in msg.body


def test_console_backend_logs_the_email(caplog, monkeypatch):
    monkeypatch.setattr(get_settings(), "email_backend", "console")
    with caplog.at_level(logging.INFO, logger="seatsync.email"):
        send_email(EmailMessageData("a@example.com", "Hello", "Body text"))
    assert "a@example.com" in caplog.text and "Hello" in caplog.text


class FakeSMTP:
    instances: list = []
    fail = False

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.calls = host, port, []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user, password))

    def send_message(self, message):
        if FakeSMTP.fail:
            raise smtplib.SMTPException("mailbox busy")
        self.calls.append(("send", message["To"], message["Subject"]))


def test_smtp_backend_uses_starttls_login_and_sends(monkeypatch):
    FakeSMTP.instances, FakeSMTP.fail = [], False
    s = get_settings()
    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)
    for key, value in {"email_backend": "smtp", "smtp_username": "u", "smtp_password": "p",
                       "smtp_starttls": True}.items():
        monkeypatch.setattr(s, key, value)
    send_email(EmailMessageData("a@example.com", "Hello", "Body"))
    assert FakeSMTP.instances[0].calls == ["starttls", ("login", "u", "p"), ("send", "a@example.com", "Hello")]


def test_smtp_failures_become_retryable_email_errors(monkeypatch):
    FakeSMTP.instances, FakeSMTP.fail = [], True
    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(get_settings(), "email_backend", "smtp")
    with pytest.raises(EmailError):
        send_email(EmailMessageData("a@example.com", "Hello", "Body"))
    FakeSMTP.fail = False


async def _event_id(engine, booking_id, event_type="booking.confirmed"):
    return str(await scalar(
        engine, "SELECT id FROM outbox_events WHERE aggregate_id = :a AND event_type = :t",
        a=booking_id, t=event_type))


async def test_email_is_sent_once_even_if_the_task_runs_twice(api, gateway, db_engine, session_factory, redis_test):
    from tests.api_helpers import committed_users
    (user,), (h,) = await committed_users(db_engine, 1)
    b = await make_booking(api, db_engine, user, h, await seed_slot(db_engine, capacity=2))
    eid = await _event_id(db_engine, b["id"])

    sent: list[EmailMessageData] = []
    assert await process_email_event(session_factory, redis_test, eid, sent.append) == "sent"
    assert await process_email_event(session_factory, redis_test, eid, sent.append) == "duplicate"
    assert len(sent) == 1 and sent[0].to == user.email and "confirmed" in sent[0].subject


async def test_failed_send_is_not_marked_sent_so_the_retry_works(api, gateway, db_engine, session_factory, redis_test):
    from tests.api_helpers import committed_users
    (user,), (h,) = await committed_users(db_engine, 1)
    b = await make_booking(api, db_engine, user, h, await seed_slot(db_engine, capacity=2))
    eid = await _event_id(db_engine, b["id"])

    def smtp_down(msg):
        raise EmailError("smtp down")

    with pytest.raises(EmailError):
        await process_email_event(session_factory, redis_test, eid, smtp_down)
    assert await redis_test.exists(f"email:sent:{eid}") == 0

    sent: list[EmailMessageData] = []
    assert await process_email_event(session_factory, redis_test, eid, sent.append) == "sent"
    assert len(sent) == 1


async def test_inactive_users_and_unknown_events_are_skipped(api, gateway, db_engine, session_factory, redis_test):
    import uuid
    from tests.api_helpers import committed_users
    (user,), (h,) = await committed_users(db_engine, 1)
    b = await make_booking(api, db_engine, user, h, await seed_slot(db_engine, capacity=2))
    eid = await _event_id(db_engine, b["id"])
    await sql(db_engine, "UPDATE users SET is_active = false WHERE id = :i", i=str(user.id))

    sent: list[EmailMessageData] = []
    assert await process_email_event(session_factory, redis_test, eid, sent.append) == "skipped"
    assert await process_email_event(session_factory, redis_test, str(uuid.uuid4()), sent.append) == "skipped"
    assert sent == []
