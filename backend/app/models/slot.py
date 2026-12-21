import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKey


class Slot(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "slots"

    venue_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer)
    booked_count: Mapped[int] = mapped_column(Integer, server_default="0")
    price_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), server_default="INR")

    # The GiST exclusion constraint ex_slots_no_room_overlap lives only in the
    # migration; SQLAlchemy does not need to know about it.
    __table_args__ = (
        ForeignKeyConstraint(
            ["room_id", "venue_id"],
            ["rooms.id", "rooms.venue_id"],
            name="fk_slots_room_venue",
        ),
        CheckConstraint("end_time > start_time", name="ck_slots_time_order"),
        CheckConstraint("capacity > 0", name="ck_slots_capacity_positive"),
        CheckConstraint(
            "booked_count >= 0 AND booked_count <= capacity",
            name="ck_slots_no_overbooking",
        ),
        CheckConstraint("price_cents >= 0", name="ck_slots_price_nonneg"),
        Index("ix_slots_venue_start", "venue_id", "start_time"),
        Index("ix_slots_room_id", "room_id"),
    )
