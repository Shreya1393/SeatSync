import uuid

from tests.api_helpers import new_user
from tests.factories import seed_committed


async def _slot(db_engine, capacity=1) -> str:
    slot_id, _ = await seed_committed(db_engine, capacity=capacity, n_users=0)
    return str(slot_id)


async def test_holds_require_authentication(api):
    r = await api.post("/holds", json={"slot_id": str(uuid.uuid4())})
    assert r.status_code == 401


async def test_place_hold_returns_201_and_reserves_in_redis(api, db_engine, redis_test):
    _, _, h = await new_user(api)
    slot = await _slot(db_engine, capacity=2)
    r = await api.post("/holds", json={"slot_id": slot}, headers=h)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "active" and body["quantity"] == 1 and body["slot_id"] == slot
    assert await redis_test.get(f"hold:{body['id']}") is not None


async def test_second_user_gets_409_when_slot_is_full(api, db_engine):
    _, _, a = await new_user(api)
    _, _, b = await new_user(api)
    slot = await _slot(db_engine, capacity=1)
    assert (await api.post("/holds", json={"slot_id": slot}, headers=a)).status_code == 201
    r = await api.post("/holds", json={"slot_id": slot}, headers=b)
    assert r.status_code == 409 and r.json()["error"]["code"] == "insufficient_capacity"


async def test_same_user_twice_gets_409_with_existing_hold_id(api, db_engine):
    _, _, h = await new_user(api)
    slot = await _slot(db_engine, capacity=3)
    first = (await api.post("/holds", json={"slot_id": slot}, headers=h)).json()
    r = await api.post("/holds", json={"slot_id": slot}, headers=h)
    assert r.status_code == 409
    assert r.json()["error"]["details"]["hold_id"] == first["id"]


async def test_missing_slot_and_bad_input(api):
    _, _, h = await new_user(api)
    r = await api.post("/holds", json={"slot_id": str(uuid.uuid4())}, headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "slot_not_found"
    r = await api.post("/holds", json={"slot_id": "not-a-uuid"}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


async def test_quantity_above_configured_maximum_is_422(api, db_engine):
    _, _, h = await new_user(api)
    slot = await _slot(db_engine, capacity=10)
    r = await api.post("/holds", json={"slot_id": slot, "quantity": 5}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_quantity"


async def test_user_cannot_read_or_release_another_users_hold(api, db_engine):
    _, _, a = await new_user(api)
    _, _, b = await new_user(api)
    slot = await _slot(db_engine, capacity=1)
    hold = (await api.post("/holds", json={"slot_id": slot}, headers=a)).json()

    assert (await api.get(f"/holds/{hold['id']}", headers=b)).status_code == 404
    assert (await api.delete(f"/holds/{hold['id']}", headers=b)).status_code == 404
    mine = await api.get(f"/holds/{hold['id']}", headers=a)
    assert mine.status_code == 200 and mine.json()["status"] == "active"


async def test_release_frees_the_seat_for_someone_else(api, db_engine):
    _, _, a = await new_user(api)
    _, _, b = await new_user(api)
    slot = await _slot(db_engine, capacity=1)
    hold = (await api.post("/holds", json={"slot_id": slot}, headers=a)).json()
    assert (await api.delete(f"/holds/{hold['id']}", headers=a)).status_code == 204
    assert (await api.get(f"/holds/{hold['id']}", headers=a)).json()["status"] == "released"
    assert (await api.post("/holds", json={"slot_id": slot}, headers=b)).status_code == 201
