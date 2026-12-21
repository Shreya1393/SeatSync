import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import OutboxEvent, WebhookDelivery, WebhookEndpoint

EVENT_BOOKING_CONFIRMED = "booking.confirmed"
EVENT_BOOKING_CANCELLED = "booking.cancelled"
SUPPORTED_EVENTS = (EVENT_BOOKING_CONFIRMED, EVENT_BOOKING_CANCELLED)
EMAIL_EVENTS = frozenset(SUPPORTED_EVENTS)


async def publish_event(
    session: AsyncSession, *, event_type: str, aggregate_type: str,
    aggregate_id: uuid.UUID, payload: dict,
) -> OutboxEvent:
    """Adds the event to the caller's transaction: it commits or rolls back with the business change."""
    event = OutboxEvent(event_type=event_type, aggregate_type=aggregate_type,
                        aggregate_id=aggregate_id, payload=payload)
    session.add(event)
    await session.flush()
    return event


@dataclass(frozen=True)
class DispatchStats:
    events: int
    deliveries: int


async def dispatch_outbox(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    enqueue_email: Callable[[str], object],
    enqueue_delivery: Callable[[str], object],
    batch_size: int = 100,
) -> DispatchStats:
    """Claim unprocessed events (SKIP LOCKED), fan them out, mark them processed.

    At-least-once: the email consumer is idempotent and delivery rows are unique per
    (endpoint, event). If anything raises, the transaction rolls back and the batch is retried.
    """
    total_events = total_deliveries = 0
    while True:
        new_deliveries: list[str] = []
        async with session_factory() as session:
            events = (
                await session.scalars(
                    select(OutboxEvent)
                    .where(OutboxEvent.processed_at.is_(None))
                    .order_by(OutboxEvent.created_at, OutboxEvent.id)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            ).all()
            if not events:
                return DispatchStats(total_events, total_deliveries)

            now = datetime.now(timezone.utc)
            for event in events:
                if event.event_type in EMAIL_EVENTS:
                    enqueue_email(str(event.id))
                endpoints = (
                    await session.scalars(
                        select(WebhookEndpoint).where(
                            WebhookEndpoint.deleted_at.is_(None),
                            WebhookEndpoint.is_active.is_(True),
                            WebhookEndpoint.event_types.any(event.event_type),
                        )
                    )
                ).all()
                for endpoint in endpoints:
                    row = (
                        await session.execute(
                            pg_insert(WebhookDelivery)
                            .values(endpoint_id=endpoint.id, event_id=event.id)
                            .on_conflict_do_nothing(index_elements=["endpoint_id", "event_id"])
                            .returning(WebhookDelivery.id)
                        )
                    ).first()
                    if row:
                        new_deliveries.append(str(row[0]))
                event.processed_at = now
            await session.commit()

        for delivery_id in new_deliveries:  # after commit; the redrive job covers a crash here
            enqueue_delivery(delivery_id)
        total_events += len(events)
        total_deliveries += len(new_deliveries)
