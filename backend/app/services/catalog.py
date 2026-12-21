import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.hold_store import HoldStore
from app.core.errors import (
    DuplicateName, HasActiveBookings, InvalidSlot, RoomNotFound, SlotOverlap, VenueNotFound,
)
from app.models import Room, Slot, User, Venue
from app.schemas.catalog import (
    RoomCreate, RoomUpdate, SlotCreate, SlotDetailOut, SlotUpdate, VenueCreate, VenueUpdate,
)
from app.services.audit import record_audit
from app.services.holds import SlotNotFound


def _msg(exc: IntegrityError) -> str:
    return str(getattr(exc, "orig", exc))


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _future_booked(session: AsyncSession, *conds) -> bool:
    found = await session.scalar(
        select(Slot.id).where(
            Slot.deleted_at.is_(None), Slot.start_time > _now(), Slot.booked_count > 0, *conds
        ).limit(1)
    )
    return found is not None


# ---------------- venues ----------------
async def get_venue(session: AsyncSession, venue_id: uuid.UUID) -> Venue:
    venue = await session.scalar(
        select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None))
    )
    if venue is None:
        raise VenueNotFound()
    return venue


async def list_venues(session: AsyncSession, *, city: str | None, limit: int, offset: int) -> dict:
    conds = [Venue.deleted_at.is_(None)]
    if city:
        conds.append(Venue.city == city)
    total = await session.scalar(select(func.count()).select_from(Venue).where(*conds))
    items = (
        await session.scalars(
            select(Venue).where(*conds).order_by(Venue.name, Venue.id).limit(limit).offset(offset)
        )
    ).all()
    return {"items": items, "total": total or 0, "limit": limit, "offset": offset}


async def create_venue(session: AsyncSession, actor: User, data: VenueCreate, ip: str | None) -> Venue:
    venue = Venue(**data.model_dump())
    session.add(venue)
    await session.flush()
    await record_audit(session, actor_id=actor.id, action="venue.created", entity_type="venue",
                       entity_id=venue.id, details=data.model_dump(), ip=ip)
    await session.commit()
    return venue


async def update_venue(session: AsyncSession, actor: User, venue_id: uuid.UUID,
                       data: VenueUpdate, ip: str | None) -> Venue:
    venue = await get_venue(session, venue_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items()
               if v is not None or k == "address"}
    for key, value in changes.items():
        setattr(venue, key, value)
    await session.flush()
    await record_audit(session, actor_id=actor.id, action="venue.updated", entity_type="venue",
                       entity_id=venue.id, details=changes, ip=ip)
    await session.commit()
    await session.refresh(venue)
    return venue


async def delete_venue(session: AsyncSession, actor: User, venue_id: uuid.UUID, ip: str | None) -> None:
    venue = await get_venue(session, venue_id)
    if await _future_booked(session, Slot.venue_id == venue_id):
        raise HasActiveBookings("Venue has upcoming bookings")
    now = _now()
    for model, cond in ((Slot, Slot.venue_id == venue_id), (Room, Room.venue_id == venue_id)):
        await session.execute(
            update(model).where(cond, model.deleted_at.is_(None)).values(deleted_at=now)
            .execution_options(synchronize_session=False)
        )
    venue.deleted_at = now
    await record_audit(session, actor_id=actor.id, action="venue.deleted", entity_type="venue",
                       entity_id=venue_id, ip=ip)
    await session.commit()


# ---------------- rooms ----------------
async def get_room(session: AsyncSession, room_id: uuid.UUID) -> Room:
    room = await session.scalar(
        select(Room).join(Venue, Venue.id == Room.venue_id)
        .where(Room.id == room_id, Room.deleted_at.is_(None), Venue.deleted_at.is_(None))
    )
    if room is None:
        raise RoomNotFound()
    return room


async def list_rooms(session: AsyncSession, venue_id: uuid.UUID) -> list[Room]:
    await get_venue(session, venue_id)
    return list((await session.scalars(
        select(Room).where(Room.venue_id == venue_id, Room.deleted_at.is_(None))
        .order_by(Room.name)
    )).all())


async def create_room(session: AsyncSession, actor: User, venue_id: uuid.UUID,
                      data: RoomCreate, ip: str | None) -> Room:
    await get_venue(session, venue_id)
    room = Room(venue_id=venue_id, name=data.name.strip())
    session.add(room)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if "uq_rooms_venue_name" in _msg(exc):
            raise DuplicateName("A room with this name already exists in the venue")
        raise
    await record_audit(session, actor_id=actor.id, action="room.created", entity_type="room",
                       entity_id=room.id, details={"venue_id": str(venue_id), "name": room.name}, ip=ip)
    await session.commit()
    return room


async def update_room(session: AsyncSession, actor: User, room_id: uuid.UUID,
                      data: RoomUpdate, ip: str | None) -> Room:
    room = await get_room(session, room_id)
    room.name = data.name.strip()
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if "uq_rooms_venue_name" in _msg(exc):
            raise DuplicateName("A room with this name already exists in the venue")
        raise
    await record_audit(session, actor_id=actor.id, action="room.updated", entity_type="room",
                       entity_id=room.id, details={"name": room.name}, ip=ip)
    await session.commit()
    await session.refresh(room)
    return room


async def delete_room(session: AsyncSession, actor: User, room_id: uuid.UUID, ip: str | None) -> None:
    room = await get_room(session, room_id)
    if await _future_booked(session, Slot.room_id == room_id):
        raise HasActiveBookings("Room has upcoming bookings")
    now = _now()
    await session.execute(
        update(Slot).where(Slot.room_id == room_id, Slot.deleted_at.is_(None))
        .values(deleted_at=now).execution_options(synchronize_session=False)
    )
    room.deleted_at = now
    await record_audit(session, actor_id=actor.id, action="room.deleted", entity_type="room",
                       entity_id=room_id, ip=ip)
    await session.commit()


# ---------------- slots ----------------
async def _locked_slot(session: AsyncSession, slot_id: uuid.UUID) -> Slot:
    slot = await session.scalar(
        select(Slot).where(Slot.id == slot_id, Slot.deleted_at.is_(None)).with_for_update()
    )
    if slot is None:
        raise SlotNotFound(str(slot_id))
    return slot


async def _flush_slot(session: AsyncSession) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        msg = _msg(exc)
        if "ex_slots_no_room_overlap" in msg:
            raise SlotOverlap()
        if "ck_slots_no_overbooking" in msg:
            raise HasActiveBookings("Capacity cannot be lower than seats already booked")
        raise


async def create_slot(session: AsyncSession, actor: User, data: SlotCreate, ip: str | None) -> Slot:
    if data.start_time <= _now():
        raise InvalidSlot("Slots must start in the future")
    room = await get_room(session, data.room_id)
    slot = Slot(
        venue_id=room.venue_id, room_id=room.id, start_time=data.start_time,
        end_time=data.end_time, capacity=data.capacity, price_cents=data.price_cents,
        currency=data.currency,
    )
    session.add(slot)
    await _flush_slot(session)
    await record_audit(session, actor_id=actor.id, action="slot.created", entity_type="slot",
                       entity_id=slot.id, details=data.model_dump(mode="json"), ip=ip)
    await session.commit()
    return slot


async def update_slot(session: AsyncSession, actor: User, slot_id: uuid.UUID,
                      data: SlotUpdate, ip: str | None) -> Slot:
    slot = await _locked_slot(session, slot_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}

    if ("start_time" in changes or "end_time" in changes) and slot.booked_count > 0:
        raise HasActiveBookings("Cannot reschedule a slot that already has bookings")
    start = changes.get("start_time", slot.start_time)
    end = changes.get("end_time", slot.end_time)
    if end <= start:
        raise InvalidSlot("end_time must be after start_time")
    if ("start_time" in changes) and start <= _now():
        raise InvalidSlot("Slots must start in the future")

    for key, value in changes.items():
        setattr(slot, key, value)
    await _flush_slot(session)
    await record_audit(session, actor_id=actor.id, action="slot.updated", entity_type="slot",
                       entity_id=slot.id, details={k: str(v) for k, v in changes.items()}, ip=ip)
    await session.commit()
    await session.refresh(slot)
    return slot


async def delete_slot(session: AsyncSession, actor: User, slot_id: uuid.UUID, ip: str | None) -> None:
    slot = await _locked_slot(session, slot_id)
    if slot.booked_count > 0 and slot.start_time > _now():
        raise HasActiveBookings("Slot has upcoming bookings")
    slot.deleted_at = _now()
    await record_audit(session, actor_id=actor.id, action="slot.deleted", entity_type="slot",
                       entity_id=slot_id, ip=ip)
    await session.commit()


async def get_slot_detail(session: AsyncSession, store: HoldStore, slot_id: uuid.UUID) -> SlotDetailOut:
    slot = await session.scalar(select(Slot).where(Slot.id == slot_id, Slot.deleted_at.is_(None)))
    if slot is None:
        raise SlotNotFound(str(slot_id))
    held = await store.held_quantity(slot_id)
    out = SlotDetailOut.model_validate(slot)
    out.held = held
    out.available = max(0, slot.capacity - slot.booked_count - held)
    return out
