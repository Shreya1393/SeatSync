from datetime import datetime, timedelta, timezone

from tests.api_helpers import add_slot, committed_users, future, make_booking, seed_venue, sql


def _in(hours: float) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=hours)


async def _booking(api, db_engine, user, headers, start, key):
    vid, rid = await seed_venue(db_engine)
    slot = await add_slot(db_engine, vid, rid, start, capacity=2, price_cents=10000)
    return slot, await make_booking(api, db_engine, user, headers, slot, key=key)


async def _preview(api, headers, booking_id):
    return await api.get(f"/bookings/{booking_id}/cancellation-preview", headers=headers)


async def test_cancellation_policy_is_public_and_matches_the_rules(api):
    r = await api.get("/policies/cancellation")
    assert r.status_code == 200
    assert r.json() == {
        "tiers": [
            {"min_hours_before": 24, "refund_percent": 100},
            {"min_hours_before": 2, "refund_percent": 50},
            {"min_hours_before": 0, "refund_percent": 0},
        ],
        "admin_refund_percent": 100,
    }


async def test_preview_reports_the_refund_for_each_window(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    expected = [(future(3, 10), 100, 10000), (_in(5), 50, 5000), (_in(1), 0, 0)]
    for n, (start, percent, cents) in enumerate(expected):
        _, b = await _booking(api, db_engine, user, h, start, key=f"k{n}")
        r = await _preview(api, h, b["id"])
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["cancellable"] is True
        assert (out["refund_percent"], out["refund_cents"]) == (percent, cents)
        assert out["amount_cents"] == 10000 and out["currency"] == "INR" and out["booking_id"] == b["id"]


async def test_preview_matches_what_cancelling_actually_refunds(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    _, b = await _booking(api, db_engine, user, h, _in(5), key="k")
    preview = (await _preview(api, h, b["id"])).json()
    cancelled = (await api.post(f"/bookings/{b['id']}/cancel", headers=h)).json()
    assert cancelled["payment"]["refunded_cents"] == preview["refund_cents"] == 5000


async def test_preview_says_no_when_the_slot_started_or_booking_is_cancelled(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    slot, b = await _booking(api, db_engine, user, h, _in(3), key="k")
    await sql(db_engine, "UPDATE slots SET start_time = now() - interval '1 hour', "
                         "end_time = now() - interval '30 minutes' WHERE id = :i", i=slot)
    out = (await _preview(api, h, b["id"])).json()
    assert (out["cancellable"], out["reason"], out["refund_cents"]) == (False, "slot_started", 0)

    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    assert (await api.post(f"/bookings/{b['id']}/cancel", headers=ah)).status_code == 200
    out = (await _preview(api, h, b["id"])).json()
    assert (out["cancellable"], out["reason"]) == (False, "already_cancelled")


async def test_admin_preview_shows_a_full_refund(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    _, b = await _booking(api, db_engine, user, h, _in(1), key="k")
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    out = (await _preview(api, ah, b["id"])).json()
    assert (out["reason"], out["refund_percent"], out["refund_cents"]) == ("admin_cancellation", 100, 10000)


async def test_preview_hides_other_users_bookings_and_requires_login(api, gateway, db_engine):
    (owner, other), (oh, xh) = await committed_users(db_engine, 2)
    _, b = await _booking(api, db_engine, owner, oh, future(3, 10), key="k")
    assert (await _preview(api, xh, b["id"])).status_code == 404
    assert (await api.get(f"/bookings/{b['id']}/cancellation-preview")).status_code == 401


async def test_history_can_be_filtered_into_upcoming_and_past(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    later, b_later = await _booking(api, db_engine, user, h, future(6, 10), key="k1")
    sooner, b_sooner = await _booking(api, db_engine, user, h, future(3, 10), key="k2")
    old, b_old = await _booking(api, db_engine, user, h, future(4, 10), key="k3")
    await sql(db_engine, "UPDATE slots SET start_time = now() - interval '3 hours', "
                         "end_time = now() - interval '2 hours' WHERE id = :i", i=old)

    upcoming = (await api.get("/bookings?when=upcoming", headers=h)).json()
    assert [i["id"] for i in upcoming["items"]] == [b_sooner["id"], b_later["id"]]  # soonest first
    assert upcoming["total"] == 2

    past = (await api.get("/bookings?when=past", headers=h)).json()
    assert [i["id"] for i in past["items"]] == [b_old["id"]] and past["total"] == 1

    paged = (await api.get("/bookings?when=upcoming&limit=1&offset=1", headers=h)).json()
    assert [i["id"] for i in paged["items"]] == [b_later["id"]] and paged["total"] == 2


async def test_cancelled_bookings_are_not_upcoming(api, gateway, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    _, b1 = await _booking(api, db_engine, user, h, future(3, 10), key="k1")
    _, b2 = await _booking(api, db_engine, user, h, future(5, 10), key="k2")
    assert (await api.post(f"/bookings/{b1['id']}/cancel", headers=h)).status_code == 200
    upcoming = (await api.get("/bookings?when=upcoming", headers=h)).json()
    assert [i["id"] for i in upcoming["items"]] == [b2["id"]]
    cancelled = (await api.get("/bookings?status=cancelled", headers=h)).json()
    assert [i["id"] for i in cancelled["items"]] == [b1["id"]]


async def test_unknown_when_value_is_rejected(api, db_engine):
    (user,), (h,) = await committed_users(db_engine, 1)
    r = await api.get("/bookings?when=someday", headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
