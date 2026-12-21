import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_search_cache, require_admin
from app.db.session import get_session
from app.models import User
from app.schemas.catalog import (
    RoomCreate, RoomOut, RoomUpdate, VenueCreate, VenueOut, VenuePage, VenueUpdate,
)
from app.services import catalog
from app.services.search_cache import SearchCache

router = APIRouter(prefix="/venues", tags=["venues"])
rooms_router = APIRouter(prefix="/rooms", tags=["rooms"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("", response_model=VenueOut, status_code=201)
async def create_venue(body: VenueCreate, request: Request, admin: User = Depends(require_admin),
                       session: AsyncSession = Depends(get_session),
                       cache: SearchCache = Depends(get_search_cache)):
    venue = await catalog.create_venue(session, admin, body, _ip(request))
    await cache.bump()
    return venue


@router.get("", response_model=VenuePage)
async def list_venues(city: str | None = None, limit: int = Query(20, ge=1, le=100),
                      offset: int = Query(0, ge=0), session: AsyncSession = Depends(get_session)):
    return await catalog.list_venues(session, city=city, limit=limit, offset=offset)


@router.get("/{venue_id}", response_model=VenueOut)
async def read_venue(venue_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    return await catalog.get_venue(session, venue_id)


@router.patch("/{venue_id}", response_model=VenueOut)
async def update_venue(venue_id: uuid.UUID, body: VenueUpdate, request: Request,
                       admin: User = Depends(require_admin),
                       session: AsyncSession = Depends(get_session),
                       cache: SearchCache = Depends(get_search_cache)):
    venue = await catalog.update_venue(session, admin, venue_id, body, _ip(request))
    await cache.bump()
    return venue


@router.delete("/{venue_id}", status_code=204, response_class=Response)
async def delete_venue(venue_id: uuid.UUID, request: Request, admin: User = Depends(require_admin),
                       session: AsyncSession = Depends(get_session),
                       cache: SearchCache = Depends(get_search_cache)):
    await catalog.delete_venue(session, admin, venue_id, _ip(request))
    await cache.bump()
    return Response(status_code=204)


@router.post("/{venue_id}/rooms", response_model=RoomOut, status_code=201)
async def create_room(venue_id: uuid.UUID, body: RoomCreate, request: Request,
                      admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    room = await catalog.create_room(session, admin, venue_id, body, _ip(request))
    await cache.bump()
    return room


@router.get("/{venue_id}/rooms", response_model=list[RoomOut])
async def list_rooms(venue_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    return await catalog.list_rooms(session, venue_id)


@rooms_router.patch("/{room_id}", response_model=RoomOut)
async def update_room(room_id: uuid.UUID, body: RoomUpdate, request: Request,
                      admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    room = await catalog.update_room(session, admin, room_id, body, _ip(request))
    await cache.bump()
    return room


@rooms_router.delete("/{room_id}", status_code=204, response_class=Response)
async def delete_room(room_id: uuid.UUID, request: Request, admin: User = Depends(require_admin),
                      session: AsyncSession = Depends(get_session),
                      cache: SearchCache = Depends(get_search_cache)):
    await catalog.delete_room(session, admin, room_id, _ip(request))
    await cache.bump()
    return Response(status_code=204)
