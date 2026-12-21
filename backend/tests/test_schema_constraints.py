from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import AuditLog, Booking, Hold, Payment
from tests.factories import base_time, make_slot, make_user, make_venue_room


async def _exec(session, sql, **params):
    await session.execute(text(sql), params)


async def test_expected_tables_and_indexes_exist(session):
    tables = {
        r[0] for r in await session.execute(
            text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
        )
    }
    assert {"users", "venues", "rooms", "slots", "holds", "bookings",
            "payments", "audit_logs", "alembic_version"} <= tables

    indexes = {r[0] for r in await session.execute(text("SELECT indexname FROM pg_indexes"))}
    assert {"ix_slots_venue_start", "ix_slots_room_id", "ix_holds_slot_id",
            "ix_holds_user_id", "ix_bookings_user_id", "ix_bookings_slot_id",
            "uq_bookings_one_active_per_user_slot"} <= indexes


async def test_orm_models_match_schema(session):
    user = await make_user(session)
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room, capacity=2)
    hold = Hold(user_id=user.id, slot_id=slot.id,
                expires_at=base_time() + timedelta(minutes=10))
    session.add(hold)
    await session.flush()
    booking = Booking(user_id=user.id, slot_id=slot.id, hold_id=hold.id,
                      total_cents=10000, idempotency_key="k1")
    session.add(booking)
    await session.flush()
    session.add_all([
        Payment(booking_id=booking.id, amount_cents=10000),
        AuditLog(actor_id=user.id, action="booking.created",
                 entity_type="booking", entity_id=str(booking.id), details={"a": 1}),
    ])
    await session.flush()
    assert slot.booked_count == 0 and booking.status == "confirmed"


async def test_booked_count_cannot_exceed_capacity(session):
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room, capacity=1)
    await _exec(session, "UPDATE slots SET booked_count = 1 WHERE id = :id", id=slot.id)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await _exec(session, "UPDATE slots SET booked_count = 2 WHERE id = :id", id=slot.id)


async def test_overlapping_slots_in_same_room_rejected(session):
    venue, room = await make_venue_room(session)
    start = base_time()
    await make_slot(session, venue, room, start=start, hours=2)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await make_slot(session, venue, room, start=start + timedelta(hours=1))


async def test_adjacent_slots_in_same_room_allowed(session):
    venue, room = await make_venue_room(session)
    start = base_time()
    await make_slot(session, venue, room, start=start, hours=1)
    await make_slot(session, venue, room, start=start + timedelta(hours=1), hours=1)


async def test_slot_room_must_belong_to_venue(session):
    venue_a, room_a = await make_venue_room(session)
    venue_b, _ = await make_venue_room(session)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await make_slot(session, venue_b, room_a)


async def test_one_confirmed_booking_per_user_per_slot(session):
    user = await make_user(session)
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room, capacity=5)
    first = Booking(user_id=user.id, slot_id=slot.id, total_cents=1, idempotency_key="a")
    session.add(first)
    await session.flush()

    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(Booking(user_id=user.id, slot_id=slot.id,
                                total_cents=1, idempotency_key="b"))
            await session.flush()

    await _exec(session,
                "UPDATE bookings SET status='cancelled', cancelled_at=now() WHERE id=:id",
                id=first.id)
    session.add(Booking(user_id=user.id, slot_id=slot.id, total_cents=1, idempotency_key="c"))
    await session.flush()


async def test_idempotency_key_unique_per_user(session):
    u1, u2 = await make_user(session), await make_user(session)
    venue, room = await make_venue_room(session)
    s1 = await make_slot(session, venue, room, start=base_time())
    s2 = await make_slot(session, venue, room, start=base_time() + timedelta(hours=2))
    session.add(Booking(user_id=u1.id, slot_id=s1.id, total_cents=1, idempotency_key="same"))
    session.add(Booking(user_id=u2.id, slot_id=s1.id, total_cents=1, idempotency_key="same"))
    await session.flush()
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(Booking(user_id=u1.id, slot_id=s2.id,
                                total_cents=1, idempotency_key="same"))
            await session.flush()


async def test_only_one_active_hold_per_user_per_slot(session):
    user = await make_user(session)
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room)
    exp = base_time()
    session.add(Hold(user_id=user.id, slot_id=slot.id, expires_at=exp))
    await session.flush()
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(Hold(user_id=user.id, slot_id=slot.id, expires_at=exp))
            await session.flush()


async def test_email_unique_case_insensitive(session):
    await make_user(session, email="Alice@Example.com")
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await make_user(session, email="alice@example.com")


async def test_refund_cannot_exceed_amount(session):
    user = await make_user(session)
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room)
    booking = Booking(user_id=user.id, slot_id=slot.id, total_cents=100, idempotency_key="p")
    session.add(booking)
    await session.flush()
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(Payment(booking_id=booking.id, amount_cents=100, refunded_cents=101))
            await session.flush()


async def test_updated_at_trigger_fires_on_raw_update(session):
    venue, room = await make_venue_room(session)
    slot = await make_slot(session, venue, room, capacity=3)
    await _exec(session, "UPDATE slots SET booked_count = 1 WHERE id = :id", id=slot.id)
    row = (await session.execute(
        text("SELECT updated_at > created_at FROM slots WHERE id = :id"), {"id": slot.id}
    )).scalar_one()
    assert row is True
