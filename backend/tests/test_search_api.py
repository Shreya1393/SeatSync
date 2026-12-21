from datetime import datetime, timedelta, timezone

from tests.api_helpers import add_slot, future, seed_venue


async def test_search_excludes_full_past_and_deleted_and_filters_capacity(api, db_engine):
    vid, rid = await seed_venue(db_engine)
    ok = await add_slot(db_engine, vid, rid, future(3, 9), capacity=4)
    big = await add_slot(db_engine, vid, rid, future(3, 11), capacity=10, booked=1)
    await add_slot(db_engine, vid, rid, future(3, 13), capacity=2, booked=2)       # full
    await add_slot(db_engine, vid, rid, future(3, 15), deleted=True)                # deleted
    await add_slot(db_engine, vid, rid, datetime.now(timezone.utc) - timedelta(days=1))  # past

    page = (await api.get(f"/slots?venue_id={vid}")).json()  # no auth needed
    assert [i["slot_id"] for i in page["items"]] == [str(ok), str(big)]
    assert [i["seats_left"] for i in page["items"]] == [4, 9]
    assert page["total"] == 2 and page["items"][0]["venue"]["id"] == str(vid)

    page = (await api.get(f"/slots?venue_id={vid}&min_capacity=5")).json()
    assert [i["slot_id"] for i in page["items"]] == [str(big)]


async def test_search_by_date(api, db_engine):
    vid, rid = await seed_venue(db_engine)
    await add_slot(db_engine, vid, rid, future(3, 9))
    await add_slot(db_engine, vid, rid, future(3, 11))
    await add_slot(db_engine, vid, rid, future(4, 9))
    day = future(3, 9).date()
    assert (await api.get(f"/slots?venue_id={vid}&date={day}")).json()["total"] == 2
    assert (await api.get(f"/slots?venue_id={vid}&date={day + timedelta(days=1)}")).json()["total"] == 1
    assert (await api.get(f"/slots?venue_id={vid}&date={day + timedelta(days=5)}")).json()["total"] == 0


async def test_date_filter_uses_the_venues_timezone(api, db_engine):
    vid, rid = await seed_venue(db_engine, tz="Asia/Kolkata")
    start = future(5, 20)  # 20:00 UTC == 01:30 the next day in IST
    await add_slot(db_engine, vid, rid, start)
    utc_day = start.date()
    assert (await api.get(f"/slots?venue_id={vid}&date={utc_day}")).json()["total"] == 0
    assert (await api.get(f"/slots?venue_id={vid}&date={utc_day + timedelta(days=1)}")).json()["total"] == 1


async def test_pagination_is_ordered_and_stable(api, db_engine):
    vid, rid = await seed_venue(db_engine)
    ids = [str(await add_slot(db_engine, vid, rid, future(3, 6 + i))) for i in range(5)]
    p1 = (await api.get(f"/slots?venue_id={vid}&limit=2")).json()
    p2 = (await api.get(f"/slots?venue_id={vid}&limit=2&offset=2")).json()
    p3 = (await api.get(f"/slots?venue_id={vid}&limit=2&offset=4")).json()
    got = [i["slot_id"] for p in (p1, p2, p3) for i in p["items"]]
    assert got == ids and p1["total"] == 5 and len(p3["items"]) == 1


async def test_search_validation(api):
    for qs in ("date=not-a-date", "min_capacity=0", "limit=0", "limit=101", "offset=-1", "venue_id=nope"):
        r = await api.get(f"/slots?{qs}")
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error", qs
