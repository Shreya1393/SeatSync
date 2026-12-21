async def test_unknown_route_uses_envelope_and_request_id(api):
    r = await api.get("/nope")
    err = r.json()["error"]
    assert r.status_code == 404 and err["code"] == "not_found"
    assert err["request_id"] and r.headers["x-request-id"] == err["request_id"]


async def test_incoming_request_id_is_echoed(api):
    r = await api.get("/nope", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
    assert r.json()["error"]["request_id"] == "abc-123"


async def test_method_not_allowed_uses_envelope(api):
    r = await api.put("/auth/login")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
