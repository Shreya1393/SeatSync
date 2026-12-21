import uuid
from datetime import date, datetime

from pydantic import BaseModel


class Window(BaseModel):
    date_from: date
    date_to: date


class OccupancySummary(BaseModel):
    slots: int
    capacity: int
    seats_booked: int
    occupancy_rate: float


class BookingCounts(BaseModel):
    confirmed: int
    cancelled: int
    cancellation_rate: float


class RevenueSummary(BaseModel):
    gross_cents: int
    refunded_cents: int
    net_cents: int


class DashboardSummary(BaseModel):
    window: Window
    occupancy: OccupancySummary
    bookings: BookingCounts
    revenue: RevenueSummary


class OccupancyRow(BaseModel):
    key: str
    label: str
    slots: int
    capacity: int
    seats_booked: int
    occupancy_rate: float


class RevenueRow(BaseModel):
    key: str
    label: str
    bookings: int
    gross_cents: int
    refunded_cents: int
    net_cents: int


class CancellationItem(BaseModel):
    booking_id: uuid.UUID
    user_id: uuid.UUID
    slot_id: uuid.UUID
    venue_id: uuid.UUID
    slot_start: datetime
    quantity: int
    amount_cents: int
    refunded_cents: int
    cancelled_at: datetime
    cancelled_by: uuid.UUID | None
    cancelled_by_role: str | None


class CancellationReport(BaseModel):
    total: int
    refunded_cents: int
    cancelled_by_user: int
    cancelled_by_admin: int
    items: list[CancellationItem]
    limit: int
    offset: int
