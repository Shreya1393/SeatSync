from tests.api_helpers import add_slot, future, seed_venue

ORIGIN = "http://localhost:5173"


async def test_preflight_allows_the_frontend_origin(client):
    r = await client.options("/holds", headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type,idempotency-key"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert "idempotency-key" in r.headers["access-control-allow-headers"].lower()


async def test_preflight_rejects_unknown_origins(client):
    r = await client.options("/holds", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


async def test_real_responses_expose_the_custom_headers(api, db_engine):
    vid, rid = await seed_venue(db_engine)
    await add_slot(db_engine, vid, rid, future(3, 9))
    r = await api.get(f"/slots?venue_id={vid}", headers={"Origin": ORIGIN})
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert "x-cache" in r.headers["access-control-expose-headers"].lower()


async def test_search_items_include_the_venue_timezone(api, db_engine):
    vid, rid = await seed_venue(db_engine, tz="Asia/Kolkata")
    await add_slot(db_engine, vid, rid, future(3, 9))
    item = (await api.get(f"/slots?venue_id={vid}")).json()["items"][0]
    assert item["venue"]["timezone"] == "Asia/Kolkata"
