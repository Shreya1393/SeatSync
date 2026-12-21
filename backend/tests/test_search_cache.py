import asyncio

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.services.search_cache import SearchCache
from tests.api_helpers import add_slot, committed_users, future, seed_venue


async def test_second_identical_search_is_a_cache_hit(api, db_engine):
    vid, rid = await seed_venue(db_engine)
    await add_slot(db_engine, vid, rid, future(3, 9))
    first = await api.get(f"/slots?venue_id={vid}")
    second = await api.get(f"/slots?venue_id={vid}")
    assert first.headers["x-cache"] == "MISS" and second.headers["x-cache"] == "HIT"
    assert first.json() == second.json()
    other = await api.get(f"/slots?venue_id={vid}&min_capacity=2")  # different params, different key
    assert other.headers["x-cache"] == "MISS"


async def test_admin_write_invalidates_cached_results(api, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, rid = await seed_venue(db_engine)
    sid = await add_slot(db_engine, vid, rid, future(3, 9), price_cents=10000)
    await api.get(f"/slots?venue_id={vid}")
    assert (await api.get(f"/slots?venue_id={vid}")).headers["x-cache"] == "HIT"

    assert (await api.patch(f"/slots/{sid}", json={"price_cents": 4242}, headers=ah)).status_code == 200
    after = await api.get(f"/slots?venue_id={vid}")
    assert after.headers["x-cache"] == "MISS"
    assert after.json()["items"][0]["price_cents"] == 4242


async def test_cache_can_be_disabled(api, db_engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "search_cache_enabled", False)
    vid, rid = await seed_venue(db_engine)
    await add_slot(db_engine, vid, rid, future(3, 9))
    for _ in range(2):
        assert (await api.get(f"/slots?venue_id={vid}")).headers["x-cache"] == "BYPASS"


async def test_entries_expire_after_ttl(redis_test):
    cache = SearchCache(redis_test, ttl=1)
    miss = await cache.lookup({"a": 1})
    assert miss.payload is None and miss.key is not None
    await cache.store(miss.key, '{"x": 1}')
    assert (await cache.lookup({"a": 1})).payload == '{"x": 1}'
    await asyncio.sleep(1.2)
    assert (await cache.lookup({"a": 1})).payload is None


async def test_redis_outage_degrades_gracefully():
    dead = aioredis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2, decode_responses=True)
    cache = SearchCache(dead, ttl=30)
    lookup = await cache.lookup({"a": 1})
    assert lookup.payload is None and lookup.key is None
    await cache.store("k", "v")  # must not raise
    await cache.bump()
    await dead.aclose()
