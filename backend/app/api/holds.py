import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_hold_store, rate_limit
from app.cache.hold_store import HoldStore
from app.db.session import get_session
from app.models import Hold, User
from app.schemas.holds import HoldCreate, HoldOut
from app.services.holds import HoldNotFound, create_hold, release_hold

router = APIRouter(prefix="/holds", tags=["holds"])


@router.post("", response_model=HoldOut, status_code=201,
             dependencies=[Depends(rate_limit("hold"))])
async def place_hold(
    body: HoldCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    store: HoldStore = Depends(get_hold_store),
):
    hold = await create_hold(
        session, store, user_id=user.id, slot_id=body.slot_id, quantity=body.quantity
    )
    await session.commit()
    return hold


@router.get("/{hold_id}", response_model=HoldOut)
async def read_hold(
    hold_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    hold = await session.get(Hold, hold_id)
    if hold is None or hold.user_id != user.id:
        raise HoldNotFound(str(hold_id))
    out = HoldOut.model_validate(hold)
    if out.status == "active" and out.expires_at <= datetime.now(timezone.utc):
        out.status = "expired"
    return out


@router.delete("/{hold_id}", status_code=204, response_class=Response)
async def delete_hold(
    hold_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    store: HoldStore = Depends(get_hold_store),
):
    await release_hold(session, store, hold_id=hold_id, user_id=user.id)
    await session.commit()
    return Response(status_code=204)
