import uuid

from app.models import OutboxEvent, WebhookDelivery, WebhookEndpoint

PUBLIC_URL = "https://93.184.216.34/hook"


async def make_event(sf, event_type: str = "booking.confirmed", payload: dict | None = None) -> uuid.UUID:
    async with sf() as s:
        ev = OutboxEvent(event_type=event_type, aggregate_type="booking", aggregate_id=uuid.uuid4(),
                         payload=payload or {"user_id": str(uuid.uuid4())})
        s.add(ev)
        await s.commit()
        return ev.id


async def make_endpoint(sf, events=("booking.confirmed",), url: str = PUBLIC_URL,
                        active: bool = True, secret: str = "whsec_test") -> WebhookEndpoint:
    async with sf() as s:
        ep = WebhookEndpoint(url=url, secret=secret, event_types=list(events), is_active=active)
        s.add(ep)
        await s.commit()
        return ep


async def make_delivery(sf, endpoint_id, event_id) -> uuid.UUID:
    async with sf() as s:
        d = WebhookDelivery(endpoint_id=endpoint_id, event_id=event_id)
        s.add(d)
        await s.commit()
        return d.id
