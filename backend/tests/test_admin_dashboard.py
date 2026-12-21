import pytest

from tests.api_helpers import (
    add_slot, committed_users, future, make_booking, seed_venue,
)

ADMIN_PATHS = [
    "/admin/dashboard/summary", "/admin/dashboard/occupancy", "/admin/dashboard/revenue",
    "/admin/dashboard/cancellations", "/admin/bookings",
]


async def _dataset(api, db_engine):
    """Venue with 3 slots; S1 has two bookings, S2 one booking that is then cancelled."""
    vid, rid = await seed_venue(db_engine)
    s1 = await add_slot(db_engine, vid, rid, future(3, 9), capacity=4, price_cents=10000)
    s2 = await add_slot(db_engine, vid, rid, future(3, 11), capacity=6, price_cents=5000)
    await add_slot(db_engine, vid, rid, future(4, 9), capacity=10, price_cents=2000)
    (u1, u2, u3), (h1, h2, h3) = await committed_users(db_engine, 3)
    await make_booking(api, db_engine, u1, h1, s1, "a")
    await make_booking(api, db_engine, u2, h2, s1, "b")
    b3 = await make_booking(api, db_engine, u3, h3, s2, "c")
    r = await api.post(f"/bookings/{b3['id']}/cancel", headers=h3)
    assert r.status_code == 200
    q = f"venue_id={vid}&date_from={future(3).date()}&date_to={future(4).date()}"
    return vid, (u1, u2, u3), q


async def test_dashboard_requires_admin(api, db_engine):
    (u,), (uh,) = await committed_users(db_engine, 1)
    for path in ADMIN_PATHS:
        assert (await api.get(path)).status_code == 401, path
        r = await api.get(path, headers=uh)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden", path


async def test_summary_numbers(api, gateway, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, users, q = await _dataset(api, db_engine)
    s = (await api.get(f"/admin/dashboard/summary?{q}", headers=ah)).json()
    assert s["occupancy"] == {"slots": 3, "capacity": 20, "seats_booked": 2, "occupancy_rate": 0.1}
    assert s["bookings"]["confirmed"] == 2 and s["bookings"]["cancelled"] == 1
    assert s["bookings"]["cancellation_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert s["revenue"] == {"gross_cents": 25000, "refunded_cents": 5000, "net_cents": 20000}


async def test_occupancy_grouped_by_venue_and_day(api, gateway, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, users, q = await _dataset(api, db_engine)
    by_venue = (await api.get(f"/admin/dashboard/occupancy?group_by=venue&{q}", headers=ah)).json()
    assert len(by_venue) == 1 and by_venue[0]["key"] == str(vid)
    assert (by_venue[0]["capacity"], by_venue[0]["seats_booked"]) == (20, 2)

    by_day = (await api.get(f"/admin/dashboard/occupancy?group_by=day&{q}", headers=ah)).json()
    assert [(r["key"], r["capacity"], r["seats_booked"]) for r in by_day] == [
        (str(future(3).date()), 10, 2), (str(future(4).date()), 10, 0)]


async def test_revenue_grouped_by_day(api, gateway, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, users, q = await _dataset(api, db_engine)
    rows = (await api.get(f"/admin/dashboard/revenue?group_by=day&{q}", headers=ah)).json()
    assert len(rows) == 1
    assert rows[0]["key"] == str(future(3).date())
    assert (rows[0]["bookings"], rows[0]["gross_cents"], rows[0]["refunded_cents"],
            rows[0]["net_cents"]) == (3, 25000, 5000, 20000)
    by_venue = (await api.get(f"/admin/dashboard/revenue?group_by=venue&{q}", headers=ah)).json()
    assert by_venue[0]["net_cents"] == 20000


async def test_cancellation_report(api, gateway, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, users, q = await _dataset(api, db_engine)
    rep = (await api.get(f"/admin/dashboard/cancellations?{q}", headers=ah)).json()
    assert rep["total"] == 1 and rep["refunded_cents"] == 5000
    assert (rep["cancelled_by_user"], rep["cancelled_by_admin"]) == (1, 0)
    item = rep["items"][0]
    assert item["amount_cents"] == 5000 and item["refunded_cents"] == 5000
    assert item["cancelled_by_role"] == "user" and item["user_id"] == str(users[2].id)


async def test_admin_booking_list_filters(api, gateway, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    vid, users, q = await _dataset(api, db_engine)
    allb = (await api.get(f"/admin/bookings?venue_id={vid}", headers=ah)).json()
    assert allb["total"] == 3
    cancelled = (await api.get(f"/admin/bookings?venue_id={vid}&status=cancelled", headers=ah)).json()
    assert cancelled["total"] == 1 and cancelled["items"][0]["user_id"] == str(users[2].id)
    mine = (await api.get(f"/admin/bookings?user_id={users[0].id}", headers=ah)).json()
    assert mine["total"] == 1


async def test_invalid_date_ranges_are_rejected(api, db_engine):
    (admin,), (ah,) = await committed_users(db_engine, 1, role="admin")
    r = await api.get("/admin/dashboard/summary?date_from=2030-02-01&date_to=2030-01-01", headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_range"
    r = await api.get("/admin/dashboard/summary?date_from=2028-01-01&date_to=2030-01-01", headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_range"
    r = await api.get("/admin/dashboard/occupancy?group_by=week", headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
