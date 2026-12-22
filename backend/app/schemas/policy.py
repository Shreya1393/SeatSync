import uuid

from pydantic import BaseModel


class PolicyTier(BaseModel):
    min_hours_before: int
    refund_percent: int


class CancellationPolicy(BaseModel):
    tiers: list[PolicyTier]
    admin_refund_percent: int = 100


class CancellationPreview(BaseModel):
    booking_id: uuid.UUID
    cancellable: bool
    reason: str
    refund_percent: int
    refund_cents: int
    amount_cents: int
    currency: str
