import uuid

from tests.api_helpers import (
    add_slot, book, committed_users, future, insert_hold, scalar, seed_venue,
)


async def _admin(db_engine):
    (admin,), (h,) = await committed_users(db_engine, 1, role="admin")
    return h


async def test_admin_endpoints_reject_anonymous_and_non_admins(api, db_engine):
    (u,), (uh,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    sid = await add_slot(db_engine, vid, rid, future(4))
    calls = [
        ("POST", "/venues"), ("PATCH", f"/venues/{vid}"), ("DELETE", f"/venues/{vid}"),
        ("POST", f"/venues/{vid}/rooms"), ("PATCH", f"/rooms/{rid}"), ("DELETE", f"/rooms/{rid}"),
        ("POST", "/slots"), ("PATCH", f"/slots/{sid}"), ("DELETE", f"/slots/{sid}"),
    ]
    for method, path in calls:
        assert (await api.request(method, path, json={})).status_code == 401, path
        r = await api.request(method, path, json={}, headers=uh)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden", path


async def test_venue_lifecycle_and_public_reads(api, db_engine):
    ah = await _admin(db_engine)
    r = await api.post("/venues", json={"name": "Central Library", "city": "Gorakhpur",
                                        "address": "1 Main St"}, headers=ah)
    assert r.status_code == 201
    v = r.json()
    assert v["timezone"] == "Asia/Kolkata"

    assert (await api.get(f"/venues/{v['id']}")).json()["name"] == "Central Library"  # no auth
    r = await api.patch(f"/venues/{v['id']}", json={"name": "Renamed", "city": "Lucknow"}, headers=ah)
    assert r.status_code == 200 and r.json()["name"] == "Renamed" and r.json()["city"] == "Lucknow"

    assert (await api.delete(f"/venues/{v['id']}", headers=ah)).status_code == 204
    r = await api.get(f"/venues/{v['id']}")
    assert r.status_code == 404 and r.json()["error"]["code"] == "venue_not_found"
    assert (await api.get("/venues?city=Lucknow")).status_code == 200


async def test_venue_validation_and_pagination(api, db_engine):
    ah = await _admin(db_engine)
    r = await api.post("/venues", json={"name": "X", "city": "Y", "timezone": "Mars/Base"}, headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert (await api.post("/venues", json={"name": "", "city": "Y"}, headers=ah)).status_code == 422

    city = f"Paged-{uuid.uuid4().hex[:6]}"
    for i in range(3):
        await api.post("/venues", json={"name": f"V{i}", "city": city}, headers=ah)
    page = (await api.get(f"/venues?city={city}&limit=2")).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert len((await api.get(f"/venues?city={city}&limit=2&offset=2")).json()["items"]) == 1
    assert (await api.get("/venues?limit=101")).status_code == 422


async def test_rooms_crud_and_duplicate_names(api, db_engine):
    ah = await _admin(db_engine)
    venue = (await api.post("/venues", json={"name": "V", "city": "C"}, headers=ah)).json()
    r = await api.post(f"/venues/{venue['id']}/rooms", json={"name": "Quiet Room"}, headers=ah)
    assert r.status_code == 201
    room = r.json()
    dup = await api.post(f"/venues/{venue['id']}/rooms", json={"name": "quiet room"}, headers=ah)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate_name"
    missing = await api.post(f"/venues/{uuid.uuid4()}/rooms", json={"name": "A"}, headers=ah)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "venue_not_found"

    assert (await api.patch(f"/rooms/{room['id']}", json={"name": "Loud Room"}, headers=ah)).json()["name"] == "Loud Room"
    assert [x["name"] for x in (await api.get(f"/venues/{venue['id']}/rooms")).json()] == ["Loud Room"]
    assert (await api.delete(f"/rooms/{room['id']}", headers=ah)).status_code == 204
    assert (await api.get(f"/venues/{venue['id']}/rooms")).json() == []
    # name is reusable after soft delete
    assert (await api.post(f"/venues/{venue['id']}/rooms", json={"name": "Loud Room"}, headers=ah)).status_code == 201


async def test_create_slot_derives_venue_and_rejects_bad_input(api, db_engine):
    ah = await _admin(db_engine)
    vid, rid = await seed_venue(db_engine)
    start = future(5, 10)
    body = {"room_id": str(rid), "start_time": start.isoformat(),
            "end_time": future(5, 11).isoformat(), "capacity": 6, "price_cents": 7500}
    r = await api.post("/slots", json=body, headers=ah)
    assert r.status_code == 201
    assert r.json()["venue_id"] == str(vid) and r.json()["booked_count"] == 0

    bad_cases = {
        "end before start": {**body, "end_time": future(5, 9).isoformat()},
        "naive datetime": {**body, "start_time": "2031-01-01T10:00:00", "end_time": "2031-01-01T11:00:00"},
        "zero capacity": {**body, "capacity": 0},
        "negative price": {**body, "price_cents": -1},
    }
    for name, payload in bad_cases.items():
        assert (await api.post("/slots", json=payload, headers=ah)).status_code == 422, name

    past = {**body, "start_time": future(-2, 10).isoformat(), "end_time": future(-2, 11).isoformat()}
    r = await api.post("/slots", json=past, headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_slot"
    r = await api.post("/slots", json={**body, "room_id": str(uuid.uuid4())}, headers=ah)
    assert r.status_code == 404 and r.json()["error"]["code"] == "room_not_found"


async def test_overlapping_slots_rejected_but_adjacent_allowed(api, db_engine):
    ah = await _admin(db_engine)
    vid, rid = await seed_venue(db_engine)

    def body(h1, h2):
        return {"room_id": str(rid), "start_time": future(6, h1).isoformat(),
                "end_time": future(6, h2).isoformat(), "capacity": 2, "price_cents": 100}

    assert (await api.post("/slots", json=body(10, 12), headers=ah)).status_code == 201
    r = await api.post("/slots", json=body(11, 13), headers=ah)
    assert r.status_code == 409 and r.json()["error"]["code"] == "slot_overlap"
    assert (await api.post("/slots", json=body(12, 13), headers=ah)).status_code == 201


async def test_slot_update_rules(api, db_engine):
    ah = await _admin(db_engine)
    vid, rid = await seed_venue(db_engine)
    free = await add_slot(db_engine, vid, rid, future(7, 8), capacity=3)
    booked = await add_slot(db_engine, vid, rid, future(7, 12), capacity=3, booked=2)

    r = await api.patch(f"/slots/{free}", json={"price_cents": 9999, "capacity": 5}, headers=ah)
    assert r.status_code == 200 and r.json()["price_cents"] == 9999 and r.json()["capacity"] == 5
    r = await api.patch(f"/slots/{booked}", json={"price_cents": 1}, headers=ah)
    assert r.status_code == 200  # price changes are fine
    r = await api.patch(f"/slots/{booked}", json={"capacity": 1}, headers=ah)
    assert r.status_code == 409 and r.json()["error"]["code"] == "has_active_bookings"
    r = await api.patch(f"/slots/{booked}", json={"start_time": future(7, 13).isoformat(),
                                                   "end_time": future(7, 14).isoformat()}, headers=ah)
    assert r.status_code == 409 and r.json()["error"]["code"] == "has_active_bookings"
    r = await api.patch(f"/slots/{free}", json={"end_time": future(7, 7).isoformat()}, headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_slot"
    assert (await api.patch(f"/slots/{uuid.uuid4()}", json={"price_cents": 1}, headers=ah)).status_code == 404


async def test_delete_slot_rules_and_effect_on_holds(api, db_engine):
    ah = await _admin(db_engine)
    (user,), (uh,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    free = await add_slot(db_engine, vid, rid, future(8, 8))
    booked = await add_slot(db_engine, vid, rid, future(8, 12), booked=1)

    r = await api.delete(f"/slots/{booked}", headers=ah)
    assert r.status_code == 409 and r.json()["error"]["code"] == "has_active_bookings"
    assert (await api.delete(f"/slots/{free}", headers=ah)).status_code == 204
    assert (await api.get(f"/slots/{free}")).status_code == 404
    r = await api.post("/holds", json={"slot_id": str(free)}, headers=uh)
    assert r.status_code == 404 and r.json()["error"]["code"] == "slot_not_found"


async def test_venue_delete_cascades_or_is_blocked_by_bookings(api, gateway, db_engine):
    ah = await _admin(db_engine)
    vid, rid = await seed_venue(db_engine)
    sid = await add_slot(db_engine, vid, rid, future(9, 8))
    assert (await api.delete(f"/venues/{vid}", headers=ah)).status_code == 204
    assert await scalar(db_engine, "SELECT deleted_at IS NOT NULL FROM slots WHERE id = :i", i=sid) is True
    assert await scalar(db_engine, "SELECT deleted_at IS NOT NULL FROM rooms WHERE id = :i", i=rid) is True

    (user,), (uh,) = await committed_users(db_engine, 1)
    vid2, rid2 = await seed_venue(db_engine)
    sid2 = await add_slot(db_engine, vid2, rid2, future(9, 8), capacity=2)
    hold = await insert_hold(db_engine, user.id, sid2)
    assert (await book(api, uh, hold, "k")).status_code == 201
    r = await api.delete(f"/venues/{vid2}", headers=ah)
    assert r.status_code == 409 and r.json()["error"]["code"] == "has_active_bookings"
    assert (await api.get(f"/venues/{vid2}")).status_code == 200


async def test_slot_detail_reports_live_holds(api, db_engine):
    (user,), (uh,) = await committed_users(db_engine, 1)
    vid, rid = await seed_venue(db_engine)
    sid = await add_slot(db_engine, vid, rid, future(4, 8), capacity=3, booked=1)
    assert (await api.post("/holds", json={"slot_id": str(sid)}, headers=uh)).status_code == 201
    d = (await api.get(f"/slots/{sid}")).json()
    assert (d["capacity"], d["booked_count"], d["held"], d["available"]) == (3, 1, 1, 1)
