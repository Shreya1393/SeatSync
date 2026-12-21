import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.services.holds import (
    AlreadyHeld, HoldNotFound, InsufficientCapacity, InvalidQuantity,
    SlotNotFound, SlotUnavailable, create_hold, expire_stale_holds,
    get_availability, release_hold,
)
from tests.factories import make_slot, make_user, make_venue_room


async def _setup(session, capacity=2, start=None):
    user = await make_user(session)
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room, capacity=capacity, start=start)
    return user, slot


async def test_create_hold_persists_row_and_redis_entry(session, hold_store):
    user, slot = await _setup(session)
    hold = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    assert hold.status == "active" and hold.quantity == 1
    cached = await hold_store.get(hold.id)
    assert cached["user_id"] == str(user.id)
    av = await get_availability(session, hold_store, slot.id)
    assert (av.capacity, av.booked, av.held, av.available) == (2, 0, 1, 1)


async def test_cannot_hold_past_or_missing_slot(session, hold_store):
    past = datetime.now(timezone.utc) - timedelta(hours=3)
    user, slot = await _setup(session, start=past)
    with pytest.raises(SlotUnavailable):
        await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    with pytest.raises(SlotNotFound):
        await create_hold(session, hold_store, user_id=user.id, slot_id=uuid.uuid4())


async def test_rejects_when_bookings_already_fill_slot(session, hold_store):
    user, slot = await _setup(session, capacity=1)
    await session.execute(text("UPDATE slots SET booked_count = 1 WHERE id = :id"), {"id": slot.id})
    with pytest.raises(InsufficientCapacity):
        await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)


async def test_quantity_validation_and_capacity(session, hold_store):
    user, slot = await _setup(session, capacity=2)
    with pytest.raises(InvalidQuantity):
        await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id, quantity=0)
    with pytest.raises(InsufficientCapacity):
        await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id, quantity=3)


async def test_second_hold_by_same_user_rejected(session, hold_store):
    user, slot = await _setup(session)
    first = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    with pytest.raises(AlreadyHeld) as exc:
        await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    assert exc.value.hold_id == str(first.id)


async def test_user_can_rehold_after_expiry_and_old_row_is_expired(session, hold_store):
    user, slot = await _setup(session, capacity=1)
    h1 = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id, ttl_ms=300)
    await asyncio.sleep(0.5)
    h2 = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id, ttl_ms=5000)
    await session.refresh(h1)
    assert h1.status == "expired" and h2.status == "active"


async def test_release_hold_frees_capacity(session, hold_store):
    user, slot = await _setup(session, capacity=1)
    hold = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    released = await release_hold(session, hold_store, hold_id=hold.id, user_id=user.id)
    assert released.status == "released"
    assert (await get_availability(session, hold_store, slot.id)).available == 1


async def test_release_by_other_user_is_not_found(session, hold_store):
    user, slot = await _setup(session)
    other = await make_user(session)
    hold = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id)
    with pytest.raises(HoldNotFound):
        await release_hold(session, hold_store, hold_id=hold.id, user_id=other.id)
    assert await hold_store.get(hold.id) is not None


async def test_expire_stale_holds_marks_rows(session, hold_store):
    user, slot = await _setup(session)
    hold = await create_hold(session, hold_store, user_id=user.id, slot_id=slot.id, ttl_ms=200)
    await asyncio.sleep(0.4)
    assert await expire_stale_holds(session) >= 1
    await session.refresh(hold)
    assert hold.status == "expired"
