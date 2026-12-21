from app.api import health


async def test_health_ok(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {
        "status": "ok",
        "checks": {"postgres": "ok", "redis": "ok"},
    }


async def test_health_degraded_when_redis_down(client, monkeypatch):
    async def boom():
        raise ConnectionError("redis unavailable")

    monkeypatch.setattr(health, "check_redis", boom)
    r = await client.get("/health")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "degraded"
    assert body["checks"] == {"postgres": "ok", "redis": "down"}
