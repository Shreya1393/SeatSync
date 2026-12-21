from datetime import timedelta

from tests.api_helpers import (
    book, committed_users, insert_hold, scalar, seed_slot, sql,
)


async def _hold(api, headers, slot):
    r = await api.post("/holds", json={"slot_id": str(slot)}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


async def test_confirm_booking_happy_path(api, gateway, db_engine, redis_test):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=2, price_cents=25000)
    hold = await _hold(api, h, slot)

    r = await book(api, h, hold["id"], "k-1")
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["status"] == "confirmed" and b["total_cents"] == 25000
    assert b["payment"]["status"] == "succeeded" and b["payment"]["provider_ref"].startswith("fake_")
    assert b["slot"]["id"] == str(slot) and b["user_id"] == str(user.id)

    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1
    assert (await api.get(f"/holds/{hold['id']}", headers=h)).json()["status"] == "converted"
    assert await redis_test.get(f"hold:{hold['id']}") is None
    assert await scalar(db_engine,
        "SELECT count(*) FROM audit_logs WHERE action='booking.created' AND entity_id = :e", e=b["id"]) == 1


async def test_missing_or_oversized_idempotency_key_is_400(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine)
    hold = await _hold(api, h, slot)
    r = await api.post("/bookings", json={"hold_id": hold["id"]}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "idempotency_key_invalid"
    r = await book(api, h, hold["id"], "x" * 129)
    assert r.status_code == 400


async def test_same_key_replays_without_new_booking_or_charge(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=3)
    hold = await _hold(api, h, slot)
    first = await book(api, h, hold["id"], "same-key")
    second = await book(api, h, hold["id"], "same-key")
    assert first.status_code == 201 and second.status_code == 200
    assert second.headers["idempotent-replayed"] == "true"
    assert first.json()["id"] == second.json()["id"]
    assert len(gateway.charges) == 1
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1
    assert await scalar(db_engine, "SELECT count(*) FROM bookings WHERE user_id = :u", u=user.id) == 1


async def test_same_key_with_different_hold_is_rejected(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    hold_a = await _hold(api, h, await seed_slot(db_engine, capacity=2))
    hold_b = await _hold(api, h, await seed_slot(db_engine, capacity=2))
    assert (await book(api, h, hold_a["id"], "K")).status_code == 201
    r = await book(api, h, hold_b["id"], "K")
    assert r.status_code == 422 and r.json()["error"]["code"] == "idempotency_key_reuse"


async def test_cannot_confirm_another_users_hold(api, gateway, db_engine):
    users, hs = await committed_users(db_engine, 2)
    hold = await _hold(api, hs[0], await seed_slot(db_engine, capacity=2))
    r = await book(api, hs[1], hold["id"], "k")
    assert r.status_code == 404 and r.json()["error"]["code"] == "hold_not_found"
    assert (await book(api, hs[0], hold["id"], "k")).status_code == 201


async def test_expired_hold_is_rejected(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine)
    hold_id = await insert_hold(db_engine, user.id, slot, ttl=timedelta(seconds=-5))
    r = await book(api, h, hold_id, "k")
    assert r.status_code == 409 and r.json()["error"]["code"] == "hold_expired"
    assert gateway.charge_calls == 0


async def test_released_hold_cannot_be_confirmed(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    hold = await _hold(api, h, await seed_slot(db_engine))
    assert (await api.delete(f"/holds/{hold['id']}", headers=h)).status_code == 204
    r = await book(api, h, hold["id"], "k")
    assert r.status_code == 409 and r.json()["error"]["code"] == "hold_not_active"


async def test_hold_cannot_be_confirmed_twice_with_different_keys(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    hold = await _hold(api, h, await seed_slot(db_engine, capacity=2))
    assert (await book(api, h, hold["id"], "k1")).status_code == 201
    r = await book(api, h, hold["id"], "k2")
    assert r.status_code == 409 and r.json()["error"]["code"] == "hold_not_active"
    assert len(gateway.charges) == 1


async def test_second_booking_of_same_slot_is_rejected(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=3)
    assert (await book(api, h, (await _hold(api, h, slot))["id"], "k1")).status_code == 201
    hold2 = await _hold(api, h, slot)  # a new hold is possible; the booking is not
    r = await book(api, h, hold2["id"], "k2")
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_booked"
    assert len(gateway.charges) == 1 and len(gateway.refunds) == 0


async def test_transient_gateway_failures_are_retried(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    gateway.fail_first = 2
    hold = await _hold(api, h, await seed_slot(db_engine))
    r = await book(api, h, hold["id"], "k")
    assert r.status_code == 201 and gateway.charge_calls == 3


async def test_payment_failure_returns_402_and_hold_survives(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine)
    hold = await _hold(api, h, slot)
    gateway.always_fail = True
    r = await book(api, h, hold["id"], "k")
    assert r.status_code == 402 and r.json()["error"]["code"] == "payment_failed"
    assert gateway.charge_calls == 3
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 0
    assert (await api.get(f"/holds/{hold['id']}", headers=h)).json()["status"] == "active"

    gateway.always_fail = False  # same key can be retried safely
    assert (await book(api, h, hold["id"], "k")).status_code == 201


async def test_losing_the_capacity_race_after_charging_refunds_the_charge(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=1)
    hold_id = await insert_hold(db_engine, user.id, slot)

    async def steal_last_seat():  # someone else books while our charge is in flight
        await sql(db_engine, "UPDATE slots SET booked_count = 1 WHERE id = :i", i=slot)

    gateway.on_charge = steal_last_seat
    r = await book(api, h, hold_id, "k")
    assert r.status_code == 409 and r.json()["error"]["code"] == "sold_out"
    assert len(gateway.charges) == 1 and gateway.refunds == gateway.charges
    assert await scalar(db_engine, "SELECT count(*) FROM bookings WHERE slot_id = :i", i=slot) == 0
