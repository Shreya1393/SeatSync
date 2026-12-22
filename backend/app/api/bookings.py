import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from pydantic import BaseModel, Field

from app.api.deps import get_current_user, get_gateway, get_hold_store, get_search_cache, rate_limit
from app.cache.hold_store import HoldStore
from app.core.errors import BookingNotFound, IdempotencyKeyInvalid
from app.db.session import get_session
from app.models import User
from app.schemas.bookings import BookingCreate, BookingOut, BookingPage
from app.schemas.policy import CancellationPreview
from app.services import bookings as svc
from app.services import cancellations
from app.services.payments import PaymentGateway
from app.services.refunds import preview_cancellation
from app.services.search_cache import SearchCache

router = APIRouter(prefix="/bookings", tags=["bookings"])


class CancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


@router.post("", response_model=BookingOut, status_code=201,
             dependencies=[Depends(rate_limit("booking"))])
async def confirm_booking(
    body: BookingCreate,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    store: HoldStore = Depends(get_hold_store),
    gateway: PaymentGateway = Depends(get_gateway),
):
    key = (idempotency_key or "").strip()
    if not 1 <= len(key) <= 128:
        raise IdempotencyKeyInvalid()
    result = await svc.confirm_booking(
        session, user=user, hold_id=body.hold_id, idempotency_key=key,
        gateway=gateway, store=store,
        ip=request.client.host if request.client else None,
    )
    view = await svc.get_booking_view(session, result.booking_id)
    if result.replayed:
        response.status_code = 200
        response.headers["Idempotent-Replayed"] = "true"
    return view


@router.get("", response_model=BookingPage)
async def booking_history(
    status: Literal["confirmed", "cancelled"] | None = None,
    when: Literal["upcoming", "past"] | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await svc.list_user_bookings(
        session, user.id, status=status, when=when, limit=limit, offset=offset)


@router.get("/{booking_id}", response_model=BookingOut)
async def read_booking(
    booking_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    view = await svc.get_booking_view(session, booking_id)
    if view is None or (view.user_id != user.id and user.role != "admin"):
        raise BookingNotFound()  # 404 for both cases: do not reveal existence
    return view


@router.get("/{booking_id}/cancellation-preview", response_model=CancellationPreview)
async def cancellation_preview(
    booking_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """What cancelling right now would refund, using the same rules as the cancel endpoint."""
    view = await svc.get_booking_view(session, booking_id)
    if view is None or (view.user_id != user.id and user.role != "admin"):
        raise BookingNotFound()
    amount = view.payment.amount_cents if view.payment else view.total_cents
    result = preview_cancellation(
        status=view.status, amount_cents=amount, slot_start=view.slot.start_time,
        now=datetime.now(timezone.utc), by_admin=user.role == "admin",
    )
    return CancellationPreview(
        booking_id=view.id, cancellable=result.cancellable, reason=result.reason,
        refund_percent=result.percent, refund_cents=result.refund_cents,
        amount_cents=amount, currency=view.slot.currency,
    )


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(
    booking_id: uuid.UUID,
    request: Request,
    body: CancelRequest | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    gateway: PaymentGateway = Depends(get_gateway),
    cache: SearchCache = Depends(get_search_cache),
):
    result = await cancellations.cancel_booking(
        session, actor=user, booking_id=booking_id, gateway=gateway,
        reason=body.reason if body else None,
        ip=request.client.host if request.client else None,
    )
    if not result.already_cancelled:
        await cache.bump()  # freed seats become visible in search immediately
    return await svc.get_booking_view(session, booking_id)
