import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey


class Hold(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "holds"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    slot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("slots.id"))
    quantity: Mapped[int] = mapped_column(Integer, server_default="1")
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_holds_quantity_positive"),
        CheckConstraint(
            "status IN ('active', 'converted', 'expired', 'released')",
            name="ck_holds_status",
        ),
        Index("ix_holds_slot_id", "slot_id"),
        Index("ix_holds_user_id", "user_id"),
        Index("ix_holds_status_expires_at", "status", "expires_at"),
        Index(
            "uq_holds_one_active_per_user_slot",
            "user_id",
            "slot_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )
