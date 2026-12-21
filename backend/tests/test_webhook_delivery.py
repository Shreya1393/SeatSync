import asyncio
import json
import uuid

import httpx

from app.core.config import get_settings
from app.models import WebhookDelivery
from app.services.webhooks import attempt_delivery, redrive_deliveries, verify_signature
from tests.api_helpers import sql
from tests.outbox_helpers import make_delivery, make_endpoint, make_event


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)


async def _delivery(sf, url="https://93.184.216.34/hook", secret="whsec_test"):
    ep = await make_endpoint(sf, url=url, secret=secret)
    ev = await make_event(sf, payload={"user_id": str(uuid.uuid4()), "k": "v"})
    return ep, ev, await make_delivery(sf, ep.id, ev)


async def _row(sf, delivery_id):
    async with sf() as s:
        return await s.get(WebhookDelivery, delivery_id)


async def test_successful_delivery_is_signed_and_marked_delivered(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    seen = {}

    def handler(request):
        seen["body"], seen["headers"] = request.content, request.headers
        return httpx.Response(200)

    async with _client(handler) as c:
        res = await attempt_delivery(sf, d, c)
    assert (res.status, res.attempts) == ("delivered", 1)

    assert verify_signature("whsec_test", seen["body"], seen["headers"]["x-seatsync-signature"])
    body = json.loads(seen["body"])
    assert body["id"] == str(ev) and body["type"] == "booking.confirmed" and body["data"]["k"] == "v"
    assert seen["headers"]["x-seatsync-event"] == "booking.confirmed"
    assert seen["headers"]["x-seatsync-delivery"] == str(d)
    row = await _row(sf, d)
    assert row.status == "delivered" and row.delivered_at is not None and row.last_status_code == 200


async def test_server_errors_retry_with_exponential_backoff(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    async with _client(lambda r: httpx.Response(503)) as c:
        first = await attempt_delivery(sf, d, c, rng=lambda: 0.5)
        second = await attempt_delivery(sf, d, c, rng=lambda: 0.5)
    assert (first.status, first.attempts, first.retry_in) == ("pending", 1, 30.0)
    assert (second.attempts, second.retry_in) == (2, 60.0)
    row = await _row(sf, d)
    assert row.status == "pending" and row.next_attempt_at is not None and row.last_error == "HTTP 503"


async def test_jitter_stays_within_twenty_percent(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    async with _client(lambda r: httpx.Response(500)) as c:
        res = await attempt_delivery(sf, d, c)
    assert 24.0 <= res.retry_in <= 36.0


async def test_gives_up_after_the_maximum_number_of_attempts(session_factory, db_engine):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    await sql(db_engine, "UPDATE webhook_deliveries SET attempts = :n WHERE id = :i",
              n=get_settings().webhook_max_attempts - 1, i=d)
    async with _client(lambda r: httpx.Response(500)) as c:
        res = await attempt_delivery(sf, d, c)
    assert res.status == "failed"
    assert (await _row(sf, d)).next_attempt_at is None


async def test_client_errors_and_redirects_fail_permanently(session_factory):
    sf = session_factory
    for code in (400, 404, 410, 301):
        ep, ev, d = await _delivery(sf)
        async with _client(lambda r, c=code: httpx.Response(c)) as client:
            res = await attempt_delivery(sf, d, client)
        assert (res.status, res.attempts) == ("failed", 1), code
    for code in (408, 429):
        ep, ev, d = await _delivery(sf)
        async with _client(lambda r, c=code: httpx.Response(c)) as client:
            assert (await attempt_delivery(sf, d, client)).status == "pending", code


async def test_network_errors_are_retried(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)

    def handler(request):
        raise httpx.ConnectError("refused")

    async with _client(handler) as c:
        res = await attempt_delivery(sf, d, c)
    assert res.status == "pending"
    assert (await _row(sf, d)).last_error == "ConnectError"


async def test_finished_deliveries_are_skipped_without_http_calls(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200)

    async with _client(handler) as c:
        assert (await attempt_delivery(sf, d, c)).status == "delivered"
        assert (await attempt_delivery(sf, d, c)).status == "skipped"
    assert len(calls) == 1


async def test_private_targets_are_blocked_at_delivery_time(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf, url="http://10.1.2.3/hook")
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200)

    async with _client(handler) as c:
        res = await attempt_delivery(sf, d, c)
    assert res.status == "failed" and calls == []
    assert "blocked" in (await _row(sf, d)).last_error


async def test_inactive_or_deleted_endpoints_fail_the_delivery(session_factory, db_engine):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    await sql(db_engine, "UPDATE webhook_endpoints SET is_active = false WHERE id = :i", i=ep.id)
    async with _client(lambda r: httpx.Response(200)) as c:
        res = await attempt_delivery(sf, d, c)
    assert res.status == "failed"
    assert "inactive" in (await _row(sf, d)).last_error


async def test_concurrent_attempts_send_only_once(session_factory):
    sf = session_factory
    ep, ev, d = await _delivery(sf)
    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        await asyncio.sleep(0.3)
        return httpx.Response(200)

    async with _client(handler) as c:
        r1, r2 = await asyncio.gather(attempt_delivery(sf, d, c), attempt_delivery(sf, d, c))
    assert sorted([r1.status, r2.status]) == ["delivered", "skipped"]
    assert calls["n"] == 1


async def test_redrive_enqueues_only_due_deliveries(session_factory, db_engine):
    sf = session_factory
    ep = await make_endpoint(sf)
    ids = {}
    for name in ("due", "later", "fresh", "stale", "done"):
        ids[name] = await make_delivery(sf, ep.id, await make_event(sf))
    await sql(db_engine, "UPDATE webhook_deliveries SET next_attempt_at = now() - interval '1 minute' WHERE id = :i", i=ids["due"])
    await sql(db_engine, "UPDATE webhook_deliveries SET next_attempt_at = now() + interval '1 hour' WHERE id = :i", i=ids["later"])
    await sql(db_engine, "UPDATE webhook_deliveries SET created_at = now() - interval '5 minutes' WHERE id = :i", i=ids["stale"])
    await sql(db_engine, "UPDATE webhook_deliveries SET status = 'delivered' WHERE id = :i", i=ids["done"])

    got: list[str] = []
    await redrive_deliveries(sf, got.append)
    assert {str(ids["due"]), str(ids["stale"])} <= set(got)
    for name in ("later", "fresh", "done"):
        assert str(ids[name]) not in got, name
