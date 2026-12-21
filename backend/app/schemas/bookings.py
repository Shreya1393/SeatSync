import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BookingCreate(BaseModel):
    hold_id: uuid.UUID


class SlotSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    venue_id: uuid.UUID
    room_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    price_cents: int
    currency: str


class PaymentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    amount_cents: int
    refunded_cents: int
    currency: str
    provider_ref: str | None


class PaymentOut(PaymentSummary):
    booking_id: uuid.UUID
    created_at: datetime


class BookingOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    slot_id: uuid.UUID
    hold_id: uuid.UUID | None
    quantity: int
    status: str
    total_cents: int
    created_at: datetime
    cancelled_at: datetime | None
    slot: SlotSummary
    payment: PaymentSummary | None


class BookingPage(BaseModel):
    items: list[BookingOut]
    total: int
    limit: int
    offset: int
