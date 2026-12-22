import re
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


def _check_tz(v: str | None) -> str | None:
    if v is None:
        return v
    try:
        ZoneInfo(v)
    except Exception:
        raise ValueError("unknown IANA timezone")
    return v


# ---------- venues ----------
class VenueCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    city: str = Field(min_length=1, max_length=100)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)

    _tz = field_validator("timezone")(_check_tz)


class VenueUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)

    _tz = field_validator("timezone")(_check_tz)


class VenueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    address: str | None
    city: str
    timezone: str
    created_at: datetime
    updated_at: datetime


class VenuePage(BaseModel):
    items: list[VenueOut]
    total: int
    limit: int
    offset: int


# ---------- rooms ----------
class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class RoomUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    venue_id: uuid.UUID
    name: str
    created_at: datetime


# ---------- slots ----------
class SlotCreate(BaseModel):
    room_id: uuid.UUID
    start_time: AwareDatetime
    end_time: AwareDatetime
    capacity: int = Field(ge=1, le=1000)
    price_cents: int = Field(ge=0, le=10_000_000)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")

    @model_validator(mode="after")
    def _order(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class SlotUpdate(BaseModel):
    start_time: AwareDatetime | None = None
    end_time: AwareDatetime | None = None
    capacity: int | None = Field(default=None, ge=1, le=1000)
    price_cents: int | None = Field(default=None, ge=0, le=10_000_000)


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    venue_id: uuid.UUID
    room_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    capacity: int
    booked_count: int
    price_cents: int
    currency: str
    created_at: datetime


class SlotDetailOut(SlotOut):
    held: int = 0       # live, from Redis
    available: int = 0  # capacity - booked - held


# ---------- search ----------
class VenueRef(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    timezone: str


class RoomRef(BaseModel):
    id: uuid.UUID
    name: str


class SlotSearchItem(BaseModel):
    slot_id: uuid.UUID
    venue: VenueRef
    room: RoomRef
    start_time: datetime
    end_time: datetime
    capacity: int
    seats_left: int
    price_cents: int
    currency: str


class SlotSearchPage(BaseModel):
    items: list[SlotSearchItem]
    total: int
    limit: int
    offset: int
