import uuid
from datetime import date as date_type
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_hold_store, get_search_cache, require_admin
from app.cache.hold_store import HoldStore
from app.core.config import get_settings
from app.db.session import get_session
from app.models import User
from app.schemas.catalog import SlotCreate, SlotDetailOut, SlotOut, SlotSearchPage, SlotUpdate
from app.services import catalog
from app.services.search import search_slots
from app.services.search_cache import SearchCache

router = APIRouter(prefix="/slots", tags=["slots"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("", response_model=SlotSearchPage)
async def search(
    date: date_type | None = None,
    venue_id: uuid.UUID | None = None,
    time_of_day: Literal["morning", "afternoon", "evening"] | None = Query(
        None, description="Start hour in the venue's timezone"),
    min_capacity: int = Query(1, ge=1, le=1000, description="Minimum seats left"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    cache: SearchCache = Depends(get_search_cache),
):
    params = {
        "date": date.isoformat() if date else None,
        "venue_id": str(venue_id) if venue_id else None,
        "time_of_day": time_of_day,
        "min_capacity": min_capacity, "limit": limit, "offset": offset,
    }
    key = None
    if get_settings().search_cache_enabled:
        lookup = await cache.lookup(params)
        if lookup.payload is not None:
            return Response(lookup.payload, media_type="application/json",
                            headers={"X-Cache": "HIT"})
        key = lookup.key

    page = await search_slots(session, day=date, venue_id=venue_id,
                              min_capacity=min_capacity, limit=limit, offset=offset,
                              time_of_day=time_of_day)
    payload = page.model_dump_json()
    if key:
        await cache.store(key, payload)
    return Response(payload, media_type="application/json",
                    headers={"X-Cache": "MISS" if key else "BYPASS"})


@router.get("/{slot_id}", response_model=SlotDetailOut)
async def read_slot(slot_id: uuid.UUID, session: AsyncSession = Depends(get_session),
                    store: HoldStore = Depends(get_hold_store)):
    return await catalog.get_slot_detail(session, store, slot_id)


@router.post("", response_model=SlotOut, status_code=201)
async def create_slot(body: SlotCreate, request: Request, admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    slot = await catalog.create_slot(session, admin, body, _ip(request))
    await cache.bump()
    return slot


@router.patch("/{slot_id}", response_model=SlotOut)
async def update_slot(slot_id: uuid.UUID, body: SlotUpdate, request: Request,
                      admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    slot = await catalog.update_slot(session, admin, slot_id, body, _ip(request))
    await cache.bump()
    return slot


@router.delete("/{slot_id}", status_code=204, response_class=Response)
async def delete_slot(slot_id: uuid.UUID, request: Request, admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    await catalog.delete_slot(session, admin, slot_id, _ip(request))
    await cache.bump()
    return Response(status_code=204)
