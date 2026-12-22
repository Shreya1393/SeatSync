import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import DateTime, and_, cast, extract, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Room, Slot, Venue
from app.schemas.catalog import RoomRef, SlotSearchItem, SlotSearchPage, VenueRef


async def search_slots(
    session: AsyncSession, *, day: date | None, venue_id: uuid.UUID | None,
    min_capacity: int, limit: int, offset: int, time_of_day: str | None = None,
) -> SlotSearchPage:
    conds = [
        Slot.deleted_at.is_(None), Venue.deleted_at.is_(None), Room.deleted_at.is_(None),
        Slot.start_time > datetime.now(timezone.utc),
        Slot.capacity - Slot.booked_count >= min_capacity,
    ]
    if venue_id:
        conds.append(Slot.venue_id == venue_id)
    if day:
        # Calendar day in each venue's own timezone.
        lo = cast(literal(datetime.combine(day, time.min)), DateTime())
        hi = cast(literal(datetime.combine(day + timedelta(days=1), time.min)), DateTime())
        conds += [
            Slot.start_time >= func.timezone(Venue.timezone, lo),
            Slot.start_time < func.timezone(Venue.timezone, hi),
        ]

    if time_of_day:
        # Hour of day in each venue's own timezone: morning < 12:00, afternoon 12:00-16:59, evening 17:00+.
        hour = extract("hour", func.timezone(Venue.timezone, Slot.start_time))
        conds.append({
            "morning": hour < 12,
            "afternoon": and_(hour >= 12, hour < 17),
            "evening": hour >= 17,
        }[time_of_day])

    joins = lambda q: q.join(Venue, Venue.id == Slot.venue_id).join(Room, Room.id == Slot.room_id)
    total = await session.scalar(joins(select(func.count()).select_from(Slot)).where(*conds))
    rows = (
        await session.execute(
            joins(select(Slot, Venue, Room)).where(*conds)
            .order_by(Slot.start_time, Slot.id).limit(limit).offset(offset)
        )
    ).all()
    items = [
        SlotSearchItem(
            slot_id=s.id, venue=VenueRef(id=v.id, name=v.name, city=v.city, timezone=v.timezone),
            room=RoomRef(id=r.id, name=r.name), start_time=s.start_time, end_time=s.end_time,
            capacity=s.capacity, seats_left=s.capacity - s.booked_count,
            price_cents=s.price_cents, currency=s.currency,
        )
        for s, v, r in rows
    ]
    return SlotSearchPage(items=items, total=total or 0, limit=limit, offset=offset)
