import asyncio

import pytest

from app.services.outbox import dispatch_outbox
from tests.api_helpers import scalar
from tests.outbox_helpers import make_endpoint, make_event


async def test_dispatch_fans_out_only_to_matching_active_endpoints(session_factory, clean_outbox, db_engine):
    sf = session_factory
    sub = await make_endpoint(sf, ["booking.confirmed"])
    await make_endpoint(sf, ["booking.cancelled"])
    await make_endpoint(sf, ["booking.confirmed"], active=False)
    ev = await make_event(sf)

    emails, deliveries = [], []
    stats = await dispatch_outbox(sf, enqueue_email=emails.append, enqueue_delivery=deliveries.append)
    assert (stats.events, stats.deliveries) == (1, 1)
    assert emails == [str(ev)]
    owner = await scalar(db_engine, "SELECT endpoint_id FROM webhook_deliveries WHERE id = :i", i=deliveries[0])
    assert str(owner) == str(sub.id)
    assert await scalar(db_engine, "SELECT processed_at IS NOT NULL FROM outbox_events WHERE id = :i", i=ev) is True

    again = await dispatch_outbox(sf, enqueue_email=emails.append, enqueue_delivery=deliveries.append)
    assert again.events == 0 and len(emails) == 1 and len(deliveries) == 1


async def test_parallel_dispatchers_process_each_event_exactly_once(session_factory, clean_outbox):
    sf = session_factory
    ids = [str(await make_event(sf)) for _ in range(20)]
    emails: list[str] = []
    await asyncio.gather(*[
        dispatch_outbox(sf, enqueue_email=emails.append, enqueue_delivery=lambda _: None, batch_size=3)
        for _ in range(3)
    ])
    assert sorted(emails) == sorted(ids)


async def test_failed_enqueue_rolls_back_so_the_event_is_retried(session_factory, clean_outbox):
    sf = session_factory
    ev = await make_event(sf)

    def broker_down(_):
        raise RuntimeError("broker down")

    with pytest.raises(RuntimeError):
        await dispatch_outbox(sf, enqueue_email=broker_down, enqueue_delivery=lambda _: None)

    emails: list[str] = []
    stats = await dispatch_outbox(sf, enqueue_email=emails.append, enqueue_delivery=lambda _: None)
    assert stats.events == 1 and emails == [str(ev)]


async def test_events_without_an_email_template_are_marked_processed_silently(session_factory, clean_outbox):
    sf = session_factory
    await make_event(sf, event_type="booking.expired")
    emails: list[str] = []
    stats = await dispatch_outbox(sf, enqueue_email=emails.append, enqueue_delivery=lambda _: None)
    assert stats.events == 1 and emails == []
