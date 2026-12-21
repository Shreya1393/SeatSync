import asyncio
import uuid
from collections import Counter

import pytest

from app.core.config import get_settings
from tests.api_helpers import book, committed_users, seed_slot


@pytest.fixture
def limited(monkeypatch):
    s = get_settings()
    for key, value in {
        "rate_limit_enabled": True,
        "rate_limit_hold_capacity": 3, "rate_limit_hold_per_minute": 1,
        "rate_limit_booking_capacity": 2, "rate_limit_booking_per_minute": 1,
    }.items():
        monkeypatch.setattr(s, key, value)


async def test_hold_endpoint_is_limited_per_user(api, db_engine, limited):
    (a, b), (ha, hb) = await committed_users(db_engine, 2)
    slot = await seed_slot(db_engine, capacity=5)
    body = {"slot_id": str(slot)}

    first = await api.post("/holds", json=body, headers=ha)
    assert first.status_code == 201
    assert first.headers["x-ratelimit-limit"] == "3" and first.headers["x-ratelimit-remaining"] == "2"
    assert (await api.post("/holds", json=body, headers=ha)).status_code == 409  # still counts
    assert (await api.post("/holds", json=body, headers=ha)).status_code == 409

    blocked = await api.post("/holds", json=body, headers=ha)
    assert blocked.status_code == 429
    err = blocked.json()["error"]
    assert err["code"] == "rate_limited" and err["details"]["limit"] == 3
    assert 1 <= int(blocked.headers["retry-after"]) <= 60
    assert blocked.headers["x-ratelimit-remaining"] == "0"

    assert (await api.post("/holds", json=body, headers=hb)).status_code == 201  # other user unaffected


async def test_booking_bucket_is_independent_and_limited(api, db_engine, limited):
    (u,), (h,) = await committed_users(db_engine, 1)
    missing = str(uuid.uuid4())
    codes = [(await book(api, h, missing, f"k{i}")).status_code for i in range(3)]
    assert codes == [404, 404, 429]
    # exhausting the booking bucket does not touch the hold bucket
    r = await api.post("/holds", json={"slot_id": missing}, headers=h)
    assert r.status_code == 404


async def test_requests_are_not_limited_when_disabled(api, db_engine, limited, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", False)
    (u,), (h,) = await committed_users(db_engine, 1)
    for _ in range(8):
        r = await api.post("/holds", json={"slot_id": str(uuid.uuid4())}, headers=h)
        assert r.status_code == 404


async def test_unauthenticated_requests_get_401_not_429(api, limited):
    for _ in range(6):
        assert (await api.post("/holds", json={"slot_id": str(uuid.uuid4())})).status_code == 401


async def test_fifty_parallel_requests_from_one_user_allow_exactly_the_burst(api, db_engine, monkeypatch):
    s = get_settings()
    for key, value in {"rate_limit_enabled": True, "rate_limit_hold_capacity": 10,
                       "rate_limit_hold_per_minute": 1}.items():
        monkeypatch.setattr(s, key, value)
    (u,), (h,) = await committed_users(db_engine, 1)
    results = await asyncio.gather(*[
        api.post("/holds", json={"slot_id": str(uuid.uuid4())}, headers=h) for _ in range(50)])
    codes = Counter(r.status_code for r in results)
    assert codes[429] == 40 and codes[404] == 10, codes
