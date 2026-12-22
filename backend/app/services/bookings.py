import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.hold_store import HoldStore
from app.core.config import get_settings
from app.core.errors import (
    AlreadyBooked, HoldExpired, HoldNotActive, IdempotencyKeyReuse, PaymentFailed, SoldOut,
)
from app.core.retry import retry_async
from app.models import Booking, Hold, Payment, Slot, User
from app.schemas.bookings import BookingOut, BookingPage, PaymentSummary, SlotSummary
from app.services.audit import record_audit
from app.services.holds import HoldNotFound, SlotUnavailable
from app.services.outbox import EVENT_BOOKING_CONFIRMED, publish_event
from app.services.payments import GatewayError, PaymentGateway

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class BookingResult:
    booking_id: uuid.UUID
    replayed: bool


def request_hash(hold_id: uuid.UUID) -> str:
    body = json.dumps({"hold_id": str(hold_id)}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


async def _find_by_key(session: AsyncSession, user_id: uuid.UUID, key: str) -> Booking | None:
    return await session.scalar(
        select(Booking).where(Booking.user_id == user_id, Booking.idempotency_key == key)
    )


def _replay(existing: Booking, req_hash: str) -> BookingResult:
    if existing.request_hash != req_hash:
        raise IdempotencyKeyReuse()
    return BookingResult(existing.id, replayed=True)


async def _charge(gateway: PaymentGateway, *, amount: int, currency: str, key: str):
    s = get_settings()
    try:
        return await retry_async(
            lambda: gateway.charge(amount_cents=amount, currency=currency, idempotency_key=key),
            attempts=s.payment_max_attempts,
            base_delay=s.payment_retry_base_delay_s,
            retry_on=(GatewayError,),
            on_retry=lambda n, d, e: log.warning("payment attempt %d failed (%s); retrying in %.2fs", n, e, d),
        )
    except GatewayError as exc:
        raise PaymentFailed() from exc


async def _safe_refund(gateway: PaymentGateway, ref: str, amount: int) -> None:
    try:
        await gateway.refund(charge_ref=ref, amount_cents=amount)
    except Exception:
        log.exception("COMPENSATION FAILED: manual refund needed for charge %s", ref)


async def _release_redis_hold(store: HoldStore, slot_id, hold_id) -> None:
    # After commit. Failure only over-counts capacity until the TTL, which is safe.
    try:
        await store.release(slot_id=slot_id, hold_id=hold_id)
    except Exception:
        log.exception("failed to release redis hold %s", hold_id)


async def confirm_booking(
    session: AsyncSession,
    *,
    user: User,
    hold_id: uuid.UUID,
    idempotency_key: str,
    gateway: PaymentGateway,
    store: HoldStore,
    ip: str | None = None,
) -> BookingResult:
    req_hash = request_hash(hold_id)

    if existing := await _find_by_key(session, user.id, idempotency_key):
        return _replay(existing, req_hash)

    # Serialise everything that touches this hold (confirm, double-submit, retries).
    hold = (
        await session.execute(select(Hold).where(Hold.id == hold_id).with_for_update())
    ).scalar_one_or_none()
    if hold is None or hold.user_id != user.id:
        raise HoldNotFound(str(hold_id))

    # Re-check under the lock: a concurrent same-key request may have just committed.
    if existing := await _find_by_key(session, user.id, idempotency_key):
        return _replay(existing, req_hash)

    if hold.status != "active":
        raise HoldNotActive(f"Hold is {hold.status}")
    now = datetime.now(timezone.utc)
    if hold.expires_at <= now:
        raise HoldExpired()

    slot = (
        await session.execute(
            select(Slot.capacity, Slot.booked_count, Slot.price_cents, Slot.currency,
                   Slot.start_time, Slot.end_time, Slot.venue_id)
            .where(Slot.id == hold.slot_id, Slot.deleted_at.is_(None))
        )
    ).first()
    if slot is None or slot.start_time <= now:
        raise SlotUnavailable("slot is no longer available")

    slot_id, quantity = hold.slot_id, hold.quantity
    if slot.booked_count + quantity > slot.capacity:  # cheap pre-check, avoids needless charges
        raise SoldOut()
    if await session.scalar(
        select(Booking.id).where(
            Booking.user_id == user.id, Booking.slot_id == slot_id, Booking.status == "confirmed"
        )
    ):
        raise AlreadyBooked()

    amount = slot.price_cents * quantity
    charge = await _charge(
        gateway, amount=amount, currency=slot.currency,
        key=f"{user.id}:{idempotency_key}:{hold_id}",
    )

    try:
        # Linearisation point: atomic compare-and-increment on the slot row.
        claimed = await session.execute(
            update(Slot)
            .where(
                Slot.id == slot_id,
                Slot.deleted_at.is_(None),
                Slot.booked_count + quantity <= Slot.capacity,
            )
            .values(booked_count=Slot.booked_count + quantity)
            .returning(Slot.id)
            .execution_options(synchronize_session=False)
        )
        if claimed.first() is None:
            raise SoldOut()

        booking = Booking(
            user_id=user.id, slot_id=slot_id, hold_id=hold_id, quantity=quantity,
            status="confirmed", total_cents=amount,
            idempotency_key=idempotency_key, request_hash=req_hash,
        )
        session.add(booking)
        await session.flush()
        session.add(Payment(
            booking_id=booking.id, amount_cents=amount, currency=slot.currency,
            status="succeeded", provider_ref=charge.ref,
        ))
        hold.status = "converted"
        await record_audit(
            session, actor_id=user.id, action="booking.created", entity_type="booking",
            entity_id=booking.id,
            details={"slot_id": str(slot_id), "quantity": quantity, "amount_cents": amount},
            ip=ip,
        )
        await publish_event(
            session, event_type=EVENT_BOOKING_CONFIRMED, aggregate_type="booking",
            aggregate_id=booking.id,
            payload={
                "booking_id": str(booking.id), "user_id": str(user.id), "slot_id": str(slot_id),
                "venue_id": str(slot.venue_id), "quantity": quantity, "total_cents": amount,
                "currency": slot.currency, "status": "confirmed",
                "start_time": slot.start_time.isoformat(), "end_time": slot.end_time.isoformat(),
            },
        )
        await session.commit()
    except IntegrityError:
        await session.rollback()
        existing = await _find_by_key(session, user.id, idempotency_key)
        if existing and existing.request_hash == req_hash:
            return _replay(existing, req_hash)  # same charge ref: do not refund
        await _safe_refund(gateway, charge.ref, amount)
        if existing:
            raise IdempotencyKeyReuse()
        raise AlreadyBooked()
    except Exception:
        await session.rollback()
        await _safe_refund(gateway, charge.ref, amount)
        raise

    await _release_redis_hold(store, slot_id, hold_id)
    return BookingResult(booking.id, replayed=False)


# ---------- read side ----------
def _views():
    return (
        select(Booking, Slot, Payment)
        .join(Slot, Slot.id == Booking.slot_id)
        .outerjoin(Payment, Payment.booking_id == Booking.id)
    )


def _to_out(b: Booking, s: Slot, p: Payment | None) -> BookingOut:
    return BookingOut(
        id=b.id, user_id=b.user_id, slot_id=b.slot_id, hold_id=b.hold_id,
        quantity=b.quantity, status=b.status, total_cents=b.total_cents,
        created_at=b.created_at, cancelled_at=b.cancelled_at,
        slot=SlotSummary.model_validate(s),
        payment=PaymentSummary.model_validate(p) if p else None,
    )


async def get_booking_view(session: AsyncSession, booking_id: uuid.UUID) -> BookingOut | None:
    row = (await session.execute(_views().where(Booking.id == booking_id))).first()
    return _to_out(*row) if row else None


async def list_user_bookings(
    session: AsyncSession, user_id: uuid.UUID, *, status: str | None, limit: int, offset: int,
    when: str | None = None,
) -> BookingPage:
    conditions = [Booking.user_id == user_id]
    order = (Booking.created_at.desc(), Booking.id.desc())
    if status:
        conditions.append(Booking.status == status)
    if when:
        now = datetime.now(timezone.utc)
        conditions.append(Booking.status == "confirmed")
        if when == "upcoming":
            conditions.append(Slot.start_time > now)
            order = (Slot.start_time.asc(), Booking.id.asc())  # soonest first
        else:
            conditions.append(Slot.start_time <= now)
            order = (Slot.start_time.desc(), Booking.id.desc())  # most recent first
    total = await session.scalar(
        select(func.count()).select_from(Booking)
        .join(Slot, Slot.id == Booking.slot_id).where(*conditions)
    )
    rows = (
        await session.execute(
            _views().where(*conditions).order_by(*order).limit(limit).offset(offset)
        )
    ).all()
    return BookingPage(items=[_to_out(*r) for r in rows], total=total or 0, limit=limit, offset=offset)


async def list_bookings(
    session: AsyncSession, *, user_id: uuid.UUID | None = None,
    venue_id: uuid.UUID | None = None, status: str | None = None,
    limit: int, offset: int,
) -> BookingPage:
    conditions = []
    if user_id:
        conditions.append(Booking.user_id == user_id)
    if venue_id:
        conditions.append(Slot.venue_id == venue_id)
    if status:
        conditions.append(Booking.status == status)
    total = await session.scalar(
        select(func.count()).select_from(Booking)
        .join(Slot, Slot.id == Booking.slot_id).where(*conditions)
    )
    rows = (
        await session.execute(
            _views().where(*conditions)
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(limit).offset(offset)
        )
    ).all()
    return BookingPage(items=[_to_out(*r) for r in rows], total=total or 0, limit=limit, offset=offset)
