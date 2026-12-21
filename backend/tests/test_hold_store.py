import asyncio
import uuid


async def _reserve(store, slot, user=None, qty=1, available=1, ttl_ms=10_000):
    return await store.reserve(
        slot_id=slot, hold_id=uuid.uuid4(), user_id=user or uuid.uuid4(),
        quantity=qty, available=available, ttl_ms=ttl_ms,
    )


async def test_reserve_until_capacity_then_reject(hold_store):
    slot = uuid.uuid4()
    assert (await _reserve(hold_store, slot, available=2)).status == "ok"
    second = await _reserve(hold_store, slot, available=2)
    assert second.status == "ok" and second.held_total == 2
    assert (await _reserve(hold_store, slot, available=2)).status == "insufficient"
    assert await hold_store.held_quantity(slot) == 2


async def test_quantity_counts_toward_capacity(hold_store):
    slot = uuid.uuid4()
    assert (await _reserve(hold_store, slot, qty=3, available=4)).status == "ok"
    assert (await _reserve(hold_store, slot, qty=2, available=4)).status == "insufficient"
    assert (await _reserve(hold_store, slot, qty=1, available=4)).status == "ok"


async def test_same_user_cannot_hold_same_slot_twice(hold_store):
    slot, user = uuid.uuid4(), uuid.uuid4()
    first = await _reserve(hold_store, slot, user, available=5)
    again = await _reserve(hold_store, slot, user, available=5)
    assert again.status == "already_held" and again.hold_id == first.hold_id


async def test_expiry_frees_capacity_without_any_job(hold_store):
    slot = uuid.uuid4()
    first = await _reserve(hold_store, slot, available=1, ttl_ms=300)
    assert (await _reserve(hold_store, slot, available=1)).status == "insufficient"
    await asyncio.sleep(0.5)
    assert await hold_store.get(first.hold_id) is None
    assert await hold_store.held_quantity(slot) == 0
    assert (await _reserve(hold_store, slot, available=1)).status == "ok"


async def test_release_frees_capacity_and_checks_owner(hold_store):
    slot, owner = uuid.uuid4(), uuid.uuid4()
    res = await _reserve(hold_store, slot, owner, available=1)
    assert await hold_store.release(slot_id=slot, hold_id=res.hold_id, user_id=uuid.uuid4()) == -1
    assert await hold_store.held_quantity(slot) == 1
    assert await hold_store.release(slot_id=slot, hold_id=res.hold_id, user_id=owner) == 1
    assert await hold_store.release(slot_id=slot, hold_id=res.hold_id, user_id=owner) == 0
    assert await hold_store.held_quantity(slot) == 0
    assert (await _reserve(hold_store, slot, owner, available=1)).status == "ok"


async def test_get_returns_payload_and_ttl(hold_store):
    slot, user = uuid.uuid4(), uuid.uuid4()
    res = await _reserve(hold_store, slot, user, qty=2, available=5, ttl_ms=5_000)
    data = await hold_store.get(res.hold_id)
    assert data["user_id"] == str(user) and data["quantity"] == 2
    assert 0 < data["ttl_ms"] <= 5_000
