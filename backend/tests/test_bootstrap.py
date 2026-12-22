from datetime import timedelta

from sqlalchemy import func, select, text

from app.bootstrap import _truthy, decide_seeding, grid_start, top_up_slots
from app.models import Slot
from tests.api_helpers import seed_venue


def test_decide_seeding():
    assert decide_seeding(venues=0, upcoming_slots=0) == "seed"
    assert decide_seeding(venues=0, upcoming_slots=999) == "seed"
    assert decide_seeding(venues=3, upcoming_slots=5) == "top_up"
    assert decide_seeding(venues=3, upcoming_slots=40) == "none"


def test_truthy_flag_parsing():
    assert all(_truthy(v) for v in ("true", "TRUE", " 1 ", "yes", "on"))
    assert not any(_truthy(v) for v in (None, "", "false", "0", "no"))


async def _count(session_factory, room_id) -> int:
    async with session_factory() as s:
        return await s.scalar(select(func.count(Slot.id)).where(Slot.room_id == room_id))


async def test_top_up_creates_the_missing_slots_exactly_once(db_engine, session_factory):
    _, room_id = await seed_venue(db_engine)
    assert await top_up_slots(session_factory, days=2, slots_per_day=3, room_ids=[room_id]) == 6
    assert await top_up_slots(session_factory, days=2, slots_per_day=3, room_ids=[room_id]) == 0
    assert await _count(session_factory, room_id) == 6


async def test_top_up_extends_the_window_without_duplicating(db_engine, session_factory):
    _, room_id = await seed_venue(db_engine)
    assert await top_up_slots(session_factory, days=1, slots_per_day=3, room_ids=[room_id]) == 3
    assert await top_up_slots(session_factory, days=2, slots_per_day=3, room_ids=[room_id]) == 3
    assert await _count(session_factory, room_id) == 6


async def test_top_up_refills_a_gap(db_engine, session_factory):
    _, room_id = await seed_venue(db_engine)
    await top_up_slots(session_factory, days=1, slots_per_day=3, room_ids=[room_id])
    async with db_engine.begin() as conn:
        await conn.execute(text("DELETE FROM slots WHERE room_id = :r AND start_time = :t"),
                           {"r": room_id, "t": grid_start() + timedelta(hours=1)})
    assert await top_up_slots(session_factory, days=1, slots_per_day=3, room_ids=[room_id]) == 1


async def test_top_up_skips_slots_that_overlap_a_manual_one(db_engine, session_factory):
    venue_id, room_id = await seed_venue(db_engine)
    start = grid_start() + timedelta(minutes=30)  # overlaps grid hours 0 and 1
    async with session_factory() as s:
        s.add(Slot(venue_id=venue_id, room_id=room_id, start_time=start,
                   end_time=start + timedelta(hours=1), capacity=4, price_cents=5000))
        await s.commit()
    created = await top_up_slots(session_factory, days=1, slots_per_day=4, room_ids=[room_id])
    assert created == 2  # hours 2 and 3 only; the two overlapping hours are skipped, not fatal
