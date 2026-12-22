from tests.api_helpers import add_slot, future, seed_venue


async def _setup(db_engine):
    """Slots at 10:00, 14:00 and 19:00 Asia/Kolkata (UTC+5:30), three days out."""
    vid, rid = await seed_venue(db_engine, tz="Asia/Kolkata")
    morning = await add_slot(db_engine, vid, rid, future(3, 4).replace(minute=30))
    afternoon = await add_slot(db_engine, vid, rid, future(3, 8).replace(minute=30))
    evening = await add_slot(db_engine, vid, rid, future(3, 13).replace(minute=30))
    return vid, {"morning": str(morning), "afternoon": str(afternoon), "evening": str(evening)}


async def _ids(api, vid, **params):
    query = "&".join([f"venue_id={vid}"] + [f"{k}={v}" for k, v in params.items()])
    r = await api.get(f"/slots?{query}")
    assert r.status_code == 200, r.text
    return [i["slot_id"] for i in r.json()["items"]]


async def test_time_of_day_uses_the_venues_local_hour(api, db_engine):
    vid, slots = await _setup(db_engine)
    assert await _ids(api, vid, time_of_day="morning") == [slots["morning"]]
    assert await _ids(api, vid, time_of_day="afternoon") == [slots["afternoon"]]
    assert await _ids(api, vid, time_of_day="evening") == [slots["evening"]]


async def test_without_the_filter_every_slot_is_returned_in_order(api, db_engine):
    vid, slots = await _setup(db_engine)
    assert await _ids(api, vid) == [slots["morning"], slots["afternoon"], slots["evening"]]


async def test_cached_results_are_kept_apart_per_time_of_day(api, db_engine):
    vid, slots = await _setup(db_engine)
    for _ in range(2):  # second pass is served from the cache
        assert await _ids(api, vid, time_of_day="morning") == [slots["morning"]]
        assert await _ids(api, vid, time_of_day="evening") == [slots["evening"]]


async def test_unknown_time_of_day_is_rejected(api):
    r = await api.get("/slots?time_of_day=midnight")
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
