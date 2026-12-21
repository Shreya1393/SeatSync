import uuid

from app.services.outbox import dispatch_outbox
from tests.api_helpers import committed_users, make_booking, seed_slot
from tests.outbox_helpers import PUBLIC_URL


async def _admin(db_engine):
    (admin,), (h,) = await committed_users(db_engine, 1, role="admin")
    return h


async def test_webhook_admin_requires_admin(api, db_engine):
    (u,), (uh,) = await committed_users(db_engine, 1)
    wid = uuid.uuid4()
    calls = [("POST", "/admin/webhooks"), ("GET", "/admin/webhooks"),
             ("PATCH", f"/admin/webhooks/{wid}"), ("DELETE", f"/admin/webhooks/{wid}"),
             ("GET", f"/admin/webhooks/{wid}/deliveries")]
    for method, path in calls:
        assert (await api.request(method, path, json={})).status_code == 401, path
        r = await api.request(method, path, json={}, headers=uh)
        assert r.status_code == 403, path


async def test_secret_is_returned_once_and_never_listed(api, db_engine):
    ah = await _admin(db_engine)
    r = await api.post("/admin/webhooks", json={"url": PUBLIC_URL, "event_types": ["booking.confirmed"]}, headers=ah)
    assert r.status_code == 201
    created = r.json()
    assert created["secret"].startswith("whsec_") and created["is_active"] is True
    listing = (await api.get("/admin/webhooks", headers=ah)).json()
    mine = [w for w in listing if w["id"] == created["id"]]
    assert len(mine) == 1 and "secret" not in mine[0]


async def test_event_types_default_to_all_and_are_validated(api, db_engine):
    ah = await _admin(db_engine)
    r = await api.post("/admin/webhooks", json={"url": PUBLIC_URL}, headers=ah)
    assert sorted(r.json()["event_types"]) == ["booking.cancelled", "booking.confirmed"]
    r = await api.post("/admin/webhooks", json={"url": PUBLIC_URL, "event_types": ["nope"]}, headers=ah)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = await api.post("/admin/webhooks", json={"url": PUBLIC_URL, "event_types": []}, headers=ah)
    assert r.status_code == 422


async def test_unsafe_urls_are_rejected_at_registration(api, db_engine):
    ah = await _admin(db_engine)
    for url in ["http://127.0.0.1/hook", "http://169.254.169.254/latest", "https://10.0.0.5/x",
                "ftp://93.184.216.34/x", "https://user:pw@93.184.216.34/x", "not a url at all"]:
        r = await api.post("/admin/webhooks", json={"url": url}, headers=ah)
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_webhook_url", url


async def test_update_and_delete(api, db_engine):
    ah = await _admin(db_engine)
    wh = (await api.post("/admin/webhooks", json={"url": PUBLIC_URL}, headers=ah)).json()
    r = await api.patch(f"/admin/webhooks/{wh['id']}",
                        json={"is_active": False, "event_types": ["booking.cancelled"]}, headers=ah)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert r.json()["event_types"] == ["booking.cancelled"]

    assert (await api.delete(f"/admin/webhooks/{wh['id']}", headers=ah)).status_code == 204
    assert wh["id"] not in [w["id"] for w in (await api.get("/admin/webhooks", headers=ah)).json()]
    r = await api.get(f"/admin/webhooks/{wh['id']}/deliveries", headers=ah)
    assert r.status_code == 404 and r.json()["error"]["code"] == "webhook_not_found"
    assert (await api.delete(f"/admin/webhooks/{wh['id']}", headers=ah)).status_code == 404


async def test_deliveries_listing_after_a_booking_is_dispatched(api, gateway, db_engine, session_factory, clean_outbox):
    ah = await _admin(db_engine)
    wh = (await api.post("/admin/webhooks", json={"url": PUBLIC_URL}, headers=ah)).json()
    (user,), (uh,) = await committed_users(db_engine, 1)
    await make_booking(api, db_engine, user, uh, await seed_slot(db_engine, capacity=2))

    stats = await dispatch_outbox(session_factory, enqueue_email=lambda _: None, enqueue_delivery=lambda _: None)
    assert stats.events == 1 and stats.deliveries == 1
    page = (await api.get(f"/admin/webhooks/{wh['id']}/deliveries", headers=ah)).json()
    assert page["total"] == 1
    item = page["items"][0]
    assert item["event_type"] == "booking.confirmed" and item["status"] == "pending" and item["attempts"] == 0
