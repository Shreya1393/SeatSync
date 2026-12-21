import uuid

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKey


class Venue(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "venues"

    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(100))
    timezone: Mapped[str] = mapped_column(String(64), server_default="Asia/Kolkata")

    __table_args__ = (
        Index("ix_venues_city", "city", postgresql_where=text("deleted_at IS NULL")),
    )


class Room(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "rooms"

    venue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("venues.id")
    )
    name: Mapped[str] = mapped_column(String(120))

    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_rooms_id_venue"),
        Index("ix_rooms_venue_id", "venue_id"),
        Index(
            "uq_rooms_venue_name",
            "venue_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )
