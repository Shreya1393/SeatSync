import asyncio
from collections import Counter

from tests.api_helpers import book, committed_users, insert_hold, scalar, seed_slot


async def test_50_parallel_confirms_for_one_remaining_seat_exactly_one_succeeds(api, gateway, db_engine):
    """DB-level guarantee. Every user holds a valid hold row (Redis bypassed on purpose),
    so all 50 requests reach the atomic capacity claim."""
    users, hs = await committed_users(db_engine, 50)
    slot = await seed_slot(db_engine, capacity=1)
    hold_ids = [await insert_hold(db_engine, u.id, slot) for u in users]

    responses = await asyncio.gather(*[
        book(api, hs[i], hold_ids[i], f"key-{i}") for i in range(50)
    ])
    codes = Counter(r.status_code for r in responses)
    assert codes[201] == 1, codes
    assert codes[409] == 49, codes
    assert {r.json()["error"]["code"] for r in responses if r.status_code == 409} == {"sold_out"}

    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1
    assert await scalar(db_engine,
        "SELECT count(*) FROM bookings WHERE slot_id = :i AND status = 'confirmed'", i=slot) == 1
    assert await scalar(db_engine,
        "SELECT count(*) FROM payments p JOIN bookings b ON b.id = p.booking_id WHERE b.slot_id = :i",
        i=slot) == 1
    # invariant: counter == sum of confirmed quantities
    assert await scalar(db_engine,
        "SELECT coalesce(sum(quantity), 0) FROM bookings WHERE slot_id = :i AND status = 'confirmed'",
        i=slot) == 1
    # every loser that got charged was refunded: net exactly one charge
    assert len(gateway.charges) - len(gateway.refunds) == 1


async def test_end_to_end_50_users_hold_then_book_one_seat(api, gateway, db_engine):
    """Full path: Redis hold admission, then confirm."""
    users, hs = await committed_users(db_engine, 50)
    slot = await seed_slot(db_engine, capacity=1)

    async def flow(i):
        r = await api.post("/holds", json={"slot_id": str(slot)}, headers=hs[i])
        if r.status_code != 201:
            return ("hold", r.status_code)
        b = await book(api, hs[i], r.json()["id"], f"key-{i}")
        return ("book", b.status_code)

    results = Counter(await asyncio.gather(*[flow(i) for i in range(50)]))
    assert results[("book", 201)] == 1, results
    assert results[("hold", 409)] == 49, results
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1
    assert len(gateway.charges) == 1 and not gateway.refunds


async def test_parallel_requests_with_the_same_key_create_one_booking(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=5)
    hold_id = await insert_hold(db_engine, user.id, slot)

    responses = await asyncio.gather(*[book(api, h, hold_id, "retry-storm") for _ in range(10)])
    codes = Counter(r.status_code for r in responses)
    assert codes[201] == 1 and codes[200] == 9, codes
    assert len({r.json()["id"] for r in responses}) == 1
    assert len(gateway.charges) == 1
    assert await scalar(db_engine, "SELECT count(*) FROM bookings WHERE user_id = :u", u=user.id) == 1
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1
