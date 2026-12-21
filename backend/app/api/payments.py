import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import PaymentNotFound
from app.db.session import get_session
from app.models import Booking, Payment, User
from app.schemas.bookings import PaymentOut

router = APIRouter(prefix="/payments", tags=["payments"])


@router.get("/{payment_id}", response_model=PaymentOut)
async def read_payment(
    payment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    row = (
        await session.execute(
            select(Payment, Booking.user_id)
            .join(Booking, Booking.id == Payment.booking_id)
            .where(Payment.id == payment_id)
        )
    ).first()
    if row is None or (row.user_id != user.id and user.role != "admin"):
        raise PaymentNotFound()
    return row.Payment
