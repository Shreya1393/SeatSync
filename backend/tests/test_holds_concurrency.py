import asyncio
from collections import Counter

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.holds import HoldError, create_hold
from tests.factories import seed_committed


async def _attempt(engine, store, user_id, slot_id):
    async with AsyncSession(engine, expire_on_commit=False) as s:
        try:
            await create_hold(s, store, user_id=user_id, slot_id=slot_id)
            await s.commit()
            return "ok"
        except HoldError as exc:
            await s.rollback()
            return exc.code


async def test_50_users_compete_for_3_seats(db_engine, hold_store):
    slot_id, users = await seed_committed(db_engine, capacity=3, n_users=50)
    results = await asyncio.gather(*[_attempt(db_engine, hold_store, u, slot_id) for u in users])
    counts = Counter(results)
    assert counts["ok"] == 3
    assert counts["insufficient_capacity"] == 47
    assert await hold_store.held_quantity(slot_id) == 3
    async with AsyncSession(db_engine) as s:
        n = (await s.execute(
            text("SELECT count(*) FROM holds WHERE slot_id = :id AND status = 'active'"),
            {"id": slot_id},
        )).scalar_one()
    assert n == 3


async def test_same_user_50_parallel_requests_create_one_hold(db_engine, hold_store):
    slot_id, users = await seed_committed(db_engine, capacity=5, n_users=1)
    results = await asyncio.gather(*[_attempt(db_engine, hold_store, users[0], slot_id) for _ in range(50)])
    counts = Counter(results)
    assert counts["ok"] == 1
    assert counts["already_held"] == 49
    assert await hold_store.held_quantity(slot_id) == 1
