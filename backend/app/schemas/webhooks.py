import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.outbox import SUPPORTED_EVENTS

EventType = Literal["booking.confirmed", "booking.cancelled"]


class WebhookCreate(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    event_types: list[EventType] = Field(default_factory=lambda: list(SUPPORTED_EVENTS), min_length=1)


class WebhookUpdate(BaseModel):
    is_active: bool | None = None
    event_types: list[EventType] | None = Field(default=None, min_length=1)


class WebhookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    url: str
    event_types: list[str]
    is_active: bool
    created_at: datetime


class WebhookCreated(WebhookOut):
    secret: str  # returned once, at creation


class DeliveryOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    event_type: str
    status: str
    attempts: int
    last_status_code: int | None
    last_error: str | None
    next_attempt_at: datetime | None
    delivered_at: datetime | None
    created_at: datetime


class DeliveryPage(BaseModel):
    items: list[DeliveryOut]
    total: int
    limit: int
    offset: int
