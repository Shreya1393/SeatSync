from tests.api_helpers import book, committed_users, insert_hold, seed_slot


async def _make_booking(api, db_engine, user, headers, key):
    slot = await seed_slot(db_engine, capacity=2)
    hold_id = await insert_hold(db_engine, user.id, slot)
    r = await book(api, headers, hold_id, key)
    assert r.status_code == 201, r.text
    return r.json()


async def test_user_cannot_read_another_users_booking_or_payment(api, gateway, db_engine):
    users, hs = await committed_users(db_engine, 2)
    a_booking = await _make_booking(api, db_engine, users[0], hs[0], "a1")

    r = await api.get(f"/bookings/{a_booking['id']}", headers=hs[1])
    assert r.status_code == 404 and r.json()["error"]["code"] == "booking_not_found"
    r = await api.get(f"/payments/{a_booking['payment']['id']}", headers=hs[1])
    assert r.status_code == 404 and r.json()["error"]["code"] == "payment_not_found"

    assert (await api.get(f"/bookings/{a_booking['id']}", headers=hs[0])).status_code == 200
    r = await api.get(f"/payments/{a_booking['payment']['id']}", headers=hs[0])
    assert r.status_code == 200 and r.json()["booking_id"] == a_booking["id"]


async def test_admin_can_read_any_booking(api, gateway, db_engine):
    users, hs = await committed_users(db_engine, 1)
    admins, admin_hs = await committed_users(db_engine, 1, role="admin")
    booking = await _make_booking(api, db_engine, users[0], hs[0], "a1")
    assert (await api.get(f"/bookings/{booking['id']}", headers=admin_hs[0])).status_code == 200
    r = await api.get(f"/payments/{booking['payment']['id']}", headers=admin_hs[0])
    assert r.status_code == 200


async def test_endpoints_require_authentication(api):
    assert (await api.get("/bookings")).status_code == 401
    assert (await api.post("/bookings", json={"hold_id": "00000000-0000-0000-0000-000000000000"})).status_code == 401


async def test_history_lists_only_own_bookings_newest_first_with_pagination(api, gateway, db_engine):
    users, hs = await committed_users(db_engine, 2)
    ids = [(await _make_booking(api, db_engine, users[0], hs[0], f"k{i}"))["id"] for i in range(3)]
    await _make_booking(api, db_engine, users[1], hs[1], "other")

    page = (await api.get("/bookings?limit=2", headers=hs[0])).json()
    assert page["total"] == 3 and len(page["items"]) == 2 and page["limit"] == 2
    assert [i["id"] for i in page["items"]] == [ids[2], ids[1]]
    assert all(i["user_id"] == str(users[0].id) for i in page["items"])
    assert page["items"][0]["payment"]["status"] == "succeeded"

    rest = (await api.get("/bookings?limit=2&offset=2", headers=hs[0])).json()
    assert [i["id"] for i in rest["items"]] == [ids[0]]


async def test_history_status_filter_and_validation(api, gateway, db_engine):
    users, hs = await committed_users(db_engine, 1)
    await _make_booking(api, db_engine, users[0], hs[0], "k")
    assert (await api.get("/bookings?status=confirmed", headers=hs[0])).json()["total"] == 1
    assert (await api.get("/bookings?status=cancelled", headers=hs[0])).json()["total"] == 0
    assert (await api.get("/bookings?status=bogus", headers=hs[0])).status_code == 422
    assert (await api.get("/bookings?limit=1000", headers=hs[0])).status_code == 422
