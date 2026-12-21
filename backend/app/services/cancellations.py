import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BookingNotFound, CancellationClosed, RefundFailed
from app.core.retry import retry_async
from app.models import Booking, Payment, Slot, User
from app.services.audit import record_audit
from app.services.payments import GatewayError, PaymentGateway
from app.services.refunds import compute_refund, is_cancellable_by_user

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CancelResult:
    booking_id: uuid.UUID
    already_cancelled: bool


async def cancel_booking(
    session: AsyncSession,
    *,
    actor: User,
    booking_id: uuid.UUID,
    gateway: PaymentGateway,
    reason: str | None = None,
    ip: str | None = None,
) -> CancelResult:
    is_admin = actor.role == "admin"

    # Serialise concurrent cancels of the same booking.
    booking = (
        await session.execute(select(Booking).where(Booking.id == booking_id).with_for_update())
    ).scalar_one_or_none()
    if booking is None or (booking.user_id != actor.id and not is_admin):
        raise BookingNotFound()
    if booking.status == "cancelled":
        return CancelResult(booking.id, already_cancelled=True)

    slot_start = (
        await session.execute(select(Slot.start_time).where(Slot.id == booking.slot_id))
    ).scalar_one()
    now = datetime.now(timezone.utc)
    if not is_admin and not is_cancellable_by_user(slot_start, now):
        raise CancellationClosed()

    payment = (
        await session.execute(
            select(Payment).where(Payment.booking_id == booking.id).with_for_update()
        )
    ).scalar_one()
    decision = compute_refund(
        amount_cents=payment.amount_cents, slot_start=slot_start, now=now, by_admin=is_admin
    )

    if decision.refund_cents > 0:
        s = get_settings()
        try:
            await retry_async(
                lambda: gateway.refund(
                    charge_ref=payment.provider_ref or "unknown",
                    amount_cents=decision.refund_cents,
                    idempotency_key=f"refund:{booking.id}",
                ),
                attempts=s.payment_max_attempts,
                base_delay=s.payment_retry_base_delay_s,
                retry_on=(GatewayError,),
                on_retry=lambda n, d, e: log.warning("refund attempt %d failed (%s); retry in %.2fs", n, e, d),
            )
        except GatewayError as exc:
            await session.rollback()
            raise RefundFailed() from exc

    try:
        released = await session.execute(
            update(Slot)
            .where(Slot.id == booking.slot_id, Slot.booked_count >= booking.quantity)
            .values(booked_count=Slot.booked_count - booking.quantity)
            .returning(Slot.id)
            .execution_options(synchronize_session=False)
        )
        if released.first() is None:
            raise RuntimeError(f"booked_count underflow for slot {booking.slot_id}")

        booking.status = "cancelled"
        booking.cancelled_at = now
        booking.cancelled_by = actor.id
        payment.refunded_cents = decision.refund_cents
        if decision.refund_cents > 0:
            payment.status = (
                "refunded" if decision.refund_cents == payment.amount_cents else "partially_refunded"
            )
        await record_audit(
            session, actor_id=actor.id, action="booking.cancelled", entity_type="booking",
            entity_id=booking.id,
            details={
                "by_admin": is_admin, "refund_cents": decision.refund_cents,
                "percent": decision.percent, "policy": decision.reason, "reason": reason,
            },
            ip=ip,
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return CancelResult(booking_id, already_cancelled=False)
