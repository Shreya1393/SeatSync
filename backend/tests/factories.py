import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Room, Slot, User, Venue


def base_time() -> datetime:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return now + timedelta(days=1)


async def make_user(session: AsyncSession, email: str | None = None, role: str = "user") -> User:
    user = User(
        email=email or f"u{uuid.uuid4().hex[:10]}@example.com",
        password_hash="not-a-real-hash",
        full_name="Test User",
        role=role,
    )
    session.add(user)
    await session.flush()
    return user


async def make_venue_room(session: AsyncSession) -> tuple[Venue, Room]:
    venue = Venue(name=f"Venue {uuid.uuid4().hex[:6]}", address="1 Main St", city="Gorakhpur")
    session.add(venue)
    await session.flush()
    room = Room(venue_id=venue.id, name="Room A")
    session.add(room)
    await session.flush()
    return venue, room


async def make_slot(
    session: AsyncSession,
    venue: Venue,
    room: Room,
    *,
    start: datetime | None = None,
    hours: int = 1,
    capacity: int = 1,
    price_cents: int = 10000,
) -> Slot:
    start = start or base_time()
    slot = Slot(
        venue_id=venue.id,
        room_id=room.id,
        start_time=start,
        end_time=start + timedelta(hours=hours),
        capacity=capacity,
        price_cents=price_cents,
    )
    session.add(slot)
    await session.flush()
    return slot


async def seed_committed(engine, *, capacity: int, n_users: int):
    """Committed (non-rolled-back) data for tests that use many connections."""
    async with AsyncSession(engine, expire_on_commit=False) as s:
        users = [await make_user(s) for _ in range(n_users)]
        venue, room = await make_venue_room(s)
        slot = await make_slot(s, venue, room, capacity=capacity)
        await s.commit()
        return slot.id, [u.id for u in users]
