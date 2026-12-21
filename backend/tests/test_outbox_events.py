from tests.api_helpers import (
    add_slot, book, committed_users, future, insert_hold, make_booking, scalar, seed_slot, seed_venue,
)


async def _count(engine, aggregate_id, event_type):
    return await scalar(
        engine,
        "SELECT count(*) FROM outbox_events WHERE aggregate_id = :a AND event_type = :t",
        a=aggregate_id, t=event_type,
    )


async def test_confirm_writes_exactly_one_event_with_the_booking(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=2, price_cents=2500)
    b = await make_booking(api, db_engine, user, h, slot)

    assert await _count(db_engine, b["id"], "booking.confirmed") == 1
    q = "SELECT payload->>'{}' FROM outbox_events WHERE aggregate_id = :a"
    assert await scalar(db_engine, q.format("user_id"), a=b["id"]) == str(user.id)
    assert await scalar(db_engine, q.format("total_cents"), a=b["id"]) == "2500"
    assert await scalar(db_engine, q.format("status"), a=b["id"]) == "confirmed"


async def test_idempotent_replay_does_not_write_another_event(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=2)
    hold_id = await insert_hold(db_engine, user.id, slot)
    first = await book(api, h, hold_id, "same")
    second = await book(api, h, hold_id, "same")
    assert (first.status_code, second.status_code) == (201, 200)
    assert await _count(db_engine, first.json()["id"], "booking.confirmed") == 1


async def test_failed_confirmation_leaves_no_event(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    slot = await add_slot(db_engine, vid, rid, future(3, 10), capacity=1, booked=1)  # already full
    hold_id = await insert_hold(db_engine, user.id, slot)
    r = await book(api, h, hold_id, "k")
    assert r.status_code == 409
    n = await scalar(db_engine, "SELECT count(*) FROM outbox_events WHERE payload->>'user_id' = :u", u=str(user.id))
    assert n == 0


async def test_cancel_writes_one_event_with_refund_details(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    slot = await add_slot(db_engine, vid, rid, future(3, 10), capacity=2, price_cents=10000)
    b = await make_booking(api, db_engine, user, h, slot)

    assert (await api.post(f"/bookings/{b['id']}/cancel", headers=h)).status_code == 200
    assert (await api.post(f"/bookings/{b['id']}/cancel", headers=h)).status_code == 200  # replay
    assert await _count(db_engine, b["id"], "booking.cancelled") == 1
    q = "SELECT payload->>'{}' FROM outbox_events WHERE aggregate_id = :a AND event_type = 'booking.cancelled'"
    assert await scalar(db_engine, q.format("refund_cents"), a=b["id"]) == "10000"
    assert await scalar(db_engine, q.format("by_admin"), a=b["id"]) == "false"
