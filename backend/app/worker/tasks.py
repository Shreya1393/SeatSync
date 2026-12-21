import asyncio

import httpx

from app.core.config import get_settings
from app.services.email import EmailError, process_email_event, send_email
from app.services.holds import sweep_expired_holds
from app.services.outbox import dispatch_outbox
from app.services.webhooks import attempt_delivery, redrive_deliveries
from app.worker.celery_app import celery_app
from app.worker.runtime import worker_resources


@celery_app.task(
    name="notifications.send_booking_email", bind=True, autoretry_for=(EmailError,),
    retry_backoff=5, retry_backoff_max=300, retry_jitter=True, max_retries=6,
)
def send_booking_email(self, event_id: str) -> str:
    async def run():
        async with worker_resources() as (session_factory, redis):
            return await process_email_event(session_factory, redis, event_id, send_email)

    return asyncio.run(run())


@celery_app.task(name="webhooks.deliver")
def deliver_webhook(delivery_id: str) -> str:
    async def run():
        timeout = get_settings().webhook_timeout_seconds
        async with worker_resources() as (session_factory, _):
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
                return (await attempt_delivery(session_factory, delivery_id, client)).status

    return asyncio.run(run())


@celery_app.task(name="outbox.dispatch")
def dispatch_outbox_task() -> dict:
    async def run():
        async with worker_resources() as (session_factory, _):
            stats = await dispatch_outbox(
                session_factory,
                enqueue_email=lambda event_id: send_booking_email.delay(event_id),
                enqueue_delivery=lambda delivery_id: deliver_webhook.delay(delivery_id),
                batch_size=get_settings().outbox_batch_size,
            )
            return {"events": stats.events, "deliveries": stats.deliveries}

    return asyncio.run(run())


@celery_app.task(name="webhooks.redrive")
def redrive_webhooks_task() -> int:
    async def run():
        async with worker_resources() as (session_factory, _):
            return await redrive_deliveries(
                session_factory, lambda delivery_id: deliver_webhook.delay(delivery_id))

    return asyncio.run(run())


@celery_app.task(name="holds.expire_stale")
def expire_holds_task() -> int:
    async def run():
        async with worker_resources() as (session_factory, _):
            return await sweep_expired_holds(session_factory)

    return asyncio.run(run())
