import asyncio
from datetime import datetime, timedelta, timezone

from tests.api_helpers import (
    add_slot, book, committed_users, future, insert_hold, make_booking, scalar, seed_venue, sql,
)


def _in(hours: float) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=hours)


async def _setup(api, db_engine, start, capacity=2, price=10000):
    (user,), (h,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    slot = await add_slot(db_engine, vid, rid, start, capacity=capacity, price_cents=price)
    booking = await make_booking(api, db_engine, user, h, slot)
    return user, h, vid, slot, booking


async def _cancel(api, headers, booking_id, **json):
    return await api.post(f"/bookings/{booking_id}/cancel", headers=headers, json=json or None)


async def test_early_cancellation_gives_full_refund_and_releases_the_seat(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10))
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1

    r = await _cancel(api, h, b["id"], reason="plans changed")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "cancelled" and out["cancelled_at"]
    assert out["payment"]["status"] == "refunded" and out["payment"]["refunded_cents"] == 10000
    assert gateway.refund_amounts == [10000]
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 0
    assert await scalar(db_engine,
        "SELECT count(*) FROM audit_logs WHERE action='booking.cancelled' AND entity_id = :e",
        e=b["id"]) == 1


async def test_mid_window_cancellation_gives_half_refund(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, _in(5))
    out = (await _cancel(api, h, b["id"])).json()
    assert out["payment"]["status"] == "partially_refunded"
    assert out["payment"]["refunded_cents"] == 5000 and gateway.refund_amounts == [5000]


async def test_late_cancellation_refunds_nothing_but_still_frees_the_seat(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, _in(1))
    out = (await _cancel(api, h, b["id"])).json()
    assert out["status"] == "cancelled"
    assert out["payment"]["status"] == "succeeded" and out["payment"]["refunded_cents"] == 0
    assert gateway.refunds == []
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 0


async def test_user_cannot_cancel_after_start_but_admin_can(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, _in(3))
    await sql(db_engine,
              "UPDATE slots SET start_time = now() - interval '1 hour', "
              "end_time = now() - interval '30 minutes' WHERE id = :i", i=slot)
    r = await _cancel(api, h, b["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "cancellation_window_closed"

    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    r = await _cancel(api, ah, b["id"])
    assert r.status_code == 200 and r.json()["payment"]["refunded_cents"] == 10000


async def test_admin_cancels_any_booking_with_full_refund_and_is_recorded(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, _in(1))
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    r = await _cancel(api, ah, b["id"])
    assert r.status_code == 200 and r.json()["payment"]["status"] == "refunded"
    cancelled_by = await scalar(db_engine, "SELECT cancelled_by FROM bookings WHERE id = :i", i=b["id"])
    assert str(cancelled_by) == str(admin.id)


async def test_other_users_cannot_cancel_and_unknown_ids_are_404(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10))
    (other,), (oh,) = await committed_users(db_engine, 1)
    r = await _cancel(api, oh, b["id"])
    assert r.status_code == 404 and r.json()["error"]["code"] == "booking_not_found"
    assert (await api.get(f"/bookings/{b['id']}", headers=h)).json()["status"] == "confirmed"
    assert gateway.refunds == []
    assert (await _cancel(api, oh, "00000000-0000-0000-0000-000000000000")).status_code == 404
    assert (await api.post(f"/bookings/{b['id']}/cancel")).status_code == 401


async def test_cancelling_twice_is_idempotent(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10))
    first = await _cancel(api, h, b["id"])
    second = await _cancel(api, h, b["id"])
    assert first.status_code == second.status_code == 200
    assert first.json()["cancelled_at"] == second.json()["cancelled_at"]
    assert len(gateway.refunds) == 1
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 0


async def test_parallel_cancels_refund_once_and_release_one_seat(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10), capacity=3)
    results = await asyncio.gather(*[_cancel(api, h, b["id"]) for _ in range(10)])
    assert {r.status_code for r in results} == {200}
    assert len(gateway.refunds) == 1
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 0


async def test_refund_failure_keeps_the_booking_and_can_be_retried(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10))
    gateway.refund_always_fail = True
    r = await _cancel(api, h, b["id"])
    assert r.status_code == 502 and r.json()["error"]["code"] == "refund_failed"
    assert gateway.refund_calls == 3
    assert (await api.get(f"/bookings/{b['id']}", headers=h)).json()["status"] == "confirmed"
    assert await scalar(db_engine, "SELECT booked_count FROM slots WHERE id = :i", i=slot) == 1

    gateway.refund_always_fail = False
    assert (await _cancel(api, h, b["id"])).status_code == 200
    assert len(gateway.refunds) == 1


async def test_transient_refund_errors_are_retried(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10))
    gateway.refund_fail_first = 2
    assert (await _cancel(api, h, b["id"])).status_code == 200
    assert gateway.refund_calls == 3 and len(gateway.refunds) == 1


async def test_cancelled_seat_can_be_taken_by_someone_else_and_shows_in_search(api, gateway, db_engine):
    (a, b_user), (ha, hb) = await committed_users(db_engine, 2)
    vid, rid = await seed_venue(db_engine)
    slot = await add_slot(db_engine, vid, rid, future(3, 10), capacity=1)
    booking = await make_booking(api, db_engine, a, ha, slot)

    assert (await api.post("/holds", json={"slot_id": str(slot)}, headers=hb)).status_code == 409
    assert (await api.get(f"/slots?venue_id={vid}")).json()["total"] == 0  # full, hidden (and cached)

    assert (await _cancel(api, ha, booking["id"])).status_code == 200
    assert (await api.get(f"/slots?venue_id={vid}")).json()["total"] == 1  # cache was invalidated
    hold = await api.post("/holds", json={"slot_id": str(slot)}, headers=hb)
    assert hold.status_code == 201
    assert (await book(api, hb, hold.json()["id"], "kb")).status_code == 201


async def test_user_can_rebook_after_cancelling(api, gateway, db_engine):
    user, h, vid, slot, b = await _setup(api, db_engine, future(3, 10), capacity=2)
    assert (await _cancel(api, h, b["id"])).status_code == 200
    again = await make_booking(api, db_engine, user, h, slot, key="second")
    assert again["id"] != b["id"] and again["status"] == "confirmed"
    history = (await api.get("/bookings", headers=h)).json()
    assert history["total"] == 2
    assert (await api.get("/bookings?status=cancelled", headers=h)).json()["total"] == 1
