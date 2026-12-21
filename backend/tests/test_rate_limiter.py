import asyncio
import uuid

import redis.asyncio as aioredis

from app.services.rate_limit import RateLimiter


async def test_burst_is_allowed_then_denied_with_retry_after(redis_test):
    rl, user = RateLimiter(redis_test), uuid.uuid4()
    results = [await rl.check("hold", user, capacity=3, per_minute=6) for _ in range(4)]
    assert [r.allowed for r in results] == [True, True, True, False]
    assert [r.remaining for r in results[:3]] == [2, 1, 0]
    assert 1 <= results[3].retry_after_seconds <= 10  # 6/min = one token per 10 s


async def test_tokens_refill_over_time(redis_test):
    rl, user = RateLimiter(redis_test), uuid.uuid4()
    for _ in range(2):
        assert (await rl.check("hold", user, capacity=2, per_minute=120)).allowed
    assert not (await rl.check("hold", user, capacity=2, per_minute=120)).allowed
    await asyncio.sleep(0.7)  # 120/min = 2 tokens per second
    assert (await rl.check("hold", user, capacity=2, per_minute=120)).allowed
    assert not (await rl.check("hold", user, capacity=2, per_minute=120)).allowed


async def test_users_and_scopes_have_independent_buckets(redis_test):
    rl, a, b = RateLimiter(redis_test), uuid.uuid4(), uuid.uuid4()
    assert (await rl.check("hold", a, 1, 1)).allowed
    assert not (await rl.check("hold", a, 1, 1)).allowed
    assert (await rl.check("hold", b, 1, 1)).allowed
    assert (await rl.check("booking", a, 1, 1)).allowed


async def test_cost_greater_than_one(redis_test):
    rl, user = RateLimiter(redis_test), uuid.uuid4()
    assert (await rl.check("hold", user, 3, 1, cost=2)).remaining == 1
    assert not (await rl.check("hold", user, 3, 1, cost=2)).allowed


async def test_fifty_concurrent_checks_allow_exactly_the_capacity(redis_test):
    rl, user = RateLimiter(redis_test), uuid.uuid4()
    results = await asyncio.gather(*[rl.check("hold", user, 10, 1) for _ in range(50)])
    assert sum(r.allowed for r in results) == 10


async def test_bucket_keys_expire(redis_test):
    user = uuid.uuid4()
    await RateLimiter(redis_test).check("hold", user, 3, 60)
    assert await redis_test.pttl(f"rl:hold:{user}") > 0


async def test_limiter_fails_open_when_redis_is_down():
    dead = aioredis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2, decode_responses=True)
    result = await RateLimiter(dead).check("hold", uuid.uuid4(), 3, 60)
    assert result.allowed and result.degraded
    await dead.aclose()
