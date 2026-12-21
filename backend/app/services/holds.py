import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.hold_store import HoldStore
from app.core.config import get_settings
from app.models import Hold, Slot

log = logging.getLogger(__name__)


class HoldError(Exception):
    code = "hold_error"


class SlotNotFound(HoldError):
    code = "slot_not_found"


class SlotUnavailable(HoldError):
    code = "slot_unavailable"


class InvalidQuantity(HoldError):
    code = "invalid_quantity"


class InsufficientCapacity(HoldError):
    code = "insufficient_capacity"


class AlreadyHeld(HoldError):
    code = "already_held"

    def __init__(self, hold_id: str | None):
        super().__init__(f"user already holds this slot (hold {hold_id})")
        self.hold_id = hold_id


class HoldNotFound(HoldError):
    code = "hold_not_found"


@dataclass(frozen=True)
class Availability:
    capacity: int
    booked: int
    held: int

    @property
    def available(self) -> int:
        return max(0, self.capacity - self.booked - self.held)


async def _load_slot(session: AsyncSession, slot_id: uuid.UUID):
    row = (
        await session.execute(
            select(Slot.capacity, Slot.booked_count, Slot.start_time).where(
                Slot.id == slot_id, Slot.deleted_at.is_(None)
            )
        )
    ).first()
    if row is None:
        raise SlotNotFound(str(slot_id))
    if row.start_time <= datetime.now(timezone.utc):
        raise SlotUnavailable("slot has already started")
    return row


async def _fresh_remaining(session: AsyncSession, slot_id: uuid.UUID) -> int:
    return (
        await session.execute(
            select(Slot.capacity - Slot.booked_count).where(Slot.id == slot_id)
        )
    ).scalar_one()


async def _expire_user_slot_holds(
    session: AsyncSession, user_id: uuid.UUID, slot_id: uuid.UUID
) -> None:
    # clock_timestamp(), not now(): now() is frozen at transaction start.
    await session.execute(
        update(Hold)
        .where(
            Hold.user_id == user_id,
            Hold.slot_id == slot_id,
            Hold.status == "active",
            Hold.expires_at <= func.clock_timestamp(),
        )
        .values(status="expired")
        .execution_options(synchronize_session=False)
    )


async def create_hold(
    session: AsyncSession,
    store: HoldStore,
    *,
    user_id: uuid.UUID,
    slot_id: uuid.UUID,
    quantity: int = 1,
    ttl_ms: int | None = None,
) -> Hold:
    """Reserve capacity in Redis (atomic), verify against Postgres, persist the hold.

    Does not commit: the caller owns the transaction.
    """
    settings = get_settings()
    ttl_ms = ttl_ms or settings.hold_ttl_seconds * 1000
    if not 1 <= quantity <= settings.max_hold_quantity:
        raise InvalidQuantity(f"quantity must be 1..{settings.max_hold_quantity}")

    slot = await _load_slot(session, slot_id)
    remaining = slot.capacity - slot.booked_count
    if remaining < quantity:
        raise InsufficientCapacity("slot is full")

    hold_id = uuid.uuid4()
    res = await store.reserve(
        slot_id=slot_id, hold_id=hold_id, user_id=user_id,
        quantity=quantity, available=remaining, ttl_ms=ttl_ms,
    )
    if res.status == "already_held":
        raise AlreadyHeld(res.hold_id)
    if res.status == "insufficient":
        raise InsufficientCapacity("not enough capacity")

    try:
        # Phase 2 of the check: re-read Postgres AFTER our hold is visible in Redis.
        if res.held_total > await _fresh_remaining(session, slot_id):
            raise InsufficientCapacity("capacity taken by a concurrent booking")

        await _expire_user_slot_holds(session, user_id, slot_id)
        hold = Hold(
            id=hold_id, user_id=user_id, slot_id=slot_id, quantity=quantity,
            status="active",
            expires_at=datetime.fromtimestamp(res.expires_at_ms / 1000, tz=timezone.utc),
        )
        session.add(hold)
        await session.flush()
        return hold
    except Exception:
        try:
            await store.release(slot_id=slot_id, hold_id=hold_id)
        except Exception:
            log.exception("failed to compensate redis hold %s", hold_id)
        raise


async def release_hold(
    session: AsyncSession, store: HoldStore, *, hold_id: uuid.UUID, user_id: uuid.UUID
) -> Hold:
    hold = await session.get(Hold, hold_id)
    if hold is None or hold.user_id != user_id:
        raise HoldNotFound(str(hold_id))
    if hold.status != "active":
        return hold
    await store.release(slot_id=hold.slot_id, hold_id=hold.id, user_id=user_id)
    hold.status = "released"
    await session.flush()
    return hold


async def expire_stale_holds(session: AsyncSession) -> int:
    """Mark DB rows whose time has passed. Redis frees capacity on its own;
    this only syncs history. A Celery beat task will call it in a later phase."""
    result = await session.execute(
        update(Hold)
        .where(Hold.status == "active", Hold.expires_at <= func.clock_timestamp())
        .values(status="expired")
        .execution_options(synchronize_session=False)
    )
    return result.rowcount


async def get_availability(
    session: AsyncSession, store: HoldStore, slot_id: uuid.UUID
) -> Availability:
    row = (
        await session.execute(
            select(Slot.capacity, Slot.booked_count).where(Slot.id == slot_id)
        )
    ).first()
    if row is None:
        raise SlotNotFound(str(slot_id))
    return Availability(row.capacity, row.booked_count, await store.held_quantity(slot_id))


async def sweep_expired_holds(session_factory) -> int:
    """Beat job: sync DB rows with Redis expiry. Capacity already freed itself in Redis."""
    async with session_factory() as session:
        count = await expire_stale_holds(session)
        await session.commit()
        return count
