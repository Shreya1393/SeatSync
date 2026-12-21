import logging
import smtplib
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from uuid import UUID
from zoneinfo import ZoneInfo

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.models import OutboxEvent, Room, Slot, User, Venue
from app.services.outbox import EVENT_BOOKING_CANCELLED, EVENT_BOOKING_CONFIRMED

log = logging.getLogger("seatsync.email")
SENT_KEY = "email:sent:{}"
SENT_TTL_SECONDS = 7 * 24 * 3600


class EmailError(Exception):
    """Transient delivery failure; the Celery task retries with backoff."""


@dataclass(frozen=True)
class EmailMessageData:
    to: str
    subject: str
    body: str


def _money(cents: int, currency: str) -> str:
    return f"{currency} {cents / 100:.2f}"


def render_booking_email(
    event_type: str, payload: dict, *, to: str, full_name: str,
    venue_name: str, room_name: str, tz: str,
) -> EmailMessageData:
    zone = ZoneInfo(tz)
    start = datetime.fromisoformat(payload["start_time"]).astimezone(zone)
    end = datetime.fromisoformat(payload["end_time"]).astimezone(zone)
    when = f"{start:%a %d %b %Y, %H:%M}-{end:%H:%M} {start.tzname()}"
    currency = payload.get("currency", "INR")
    lines = [f"Hi {full_name},", ""]

    if event_type == EVENT_BOOKING_CONFIRMED:
        subject = f"Booking confirmed: {venue_name}, {start:%d %b %Y}"
        lines += ["Your booking is confirmed."]
    else:
        subject = f"Booking cancelled: {venue_name}, {start:%d %b %Y}"
        lines += ["Your booking has been cancelled."]

    lines += ["", f"Venue:   {venue_name} / {room_name}", f"When:    {when}",
              f"Seats:   {payload['quantity']}",
              f"Total:   {_money(payload['total_cents'], currency)} (simulated payment)"]
    if event_type == EVENT_BOOKING_CANCELLED:
        lines.append(f"Refund:  {_money(payload.get('refund_cents', 0), currency)}")
    lines += [f"Booking: {payload['booking_id']}", "", "SeatSync"]
    return EmailMessageData(to=to, subject=subject, body="\n".join(lines))


def send_email(msg: EmailMessageData) -> None:
    s = get_settings()
    if s.email_backend == "console":
        log.info("EMAIL to=%s subject=%s\n%s", msg.to, msg.subject, msg.body)
        return
    mime = EmailMessage()
    mime["From"], mime["To"], mime["Subject"] = s.email_from, msg.to, msg.subject
    mime.set_content(msg.body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_username:
                smtp.login(s.smtp_username, s.smtp_password or "")
            smtp.send_message(mime)
    except (smtplib.SMTPException, OSError) as exc:
        raise EmailError(f"smtp failure: {exc}") from exc


async def process_email_event(
    session_factory: async_sessionmaker[AsyncSession], redis: Redis, event_id: str, sender=send_email,
) -> str:
    """Returns 'sent', 'duplicate' or 'skipped'. Raises EmailError to trigger a retry."""
    key = SENT_KEY.format(event_id)
    if await redis.exists(key):
        return "duplicate"

    async with session_factory() as session:
        event = await session.get(OutboxEvent, UUID(event_id))
        if event is None:
            return "skipped"
        payload = event.payload
        user = await session.get(User, UUID(payload["user_id"]))
        if user is None or user.deleted_at is not None or not user.is_active:
            return "skipped"
        names = (
            await session.execute(
                select(Venue.name, Venue.timezone, Room.name)
                .select_from(Slot)
                .join(Venue, Venue.id == Slot.venue_id)
                .join(Room, Room.id == Slot.room_id)
                .where(Slot.id == UUID(payload["slot_id"]))
            )
        ).first()
    venue_name, tz, room_name = names if names else ("your venue", "UTC", "your room")

    msg = render_booking_email(
        event.event_type, payload, to=user.email, full_name=user.full_name,
        venue_name=venue_name, room_name=room_name, tz=tz,
    )
    sender(msg)
    await redis.set(key, "1", ex=SENT_TTL_SECONDS)
    return "sent"
