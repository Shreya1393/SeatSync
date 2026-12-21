import uuid

from sqlalchemy import text

PASSWORD = "correct-horse-1"


def unique_email() -> str:
    return f"user{uuid.uuid4().hex[:10]}@example.com"


async def signup(api, email=None, password=PASSWORD, full_name="Test User") -> dict:
    r = await api.post("/auth/signup", json={
        "email": email or unique_email(), "password": password, "full_name": full_name})
    assert r.status_code == 201, r.text
    return r.json()


async def login(api, email, password=PASSWORD) -> dict:
    r = await api.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


async def new_user(api):
    """Returns (user_json, tokens, auth_headers)."""
    user = await signup(api)
    tokens = await login(api, user["email"])
    return user, tokens, {"Authorization": f"Bearer {tokens['access_token']}"}


async def sql(engine, statement: str, **params) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(statement), params)


from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Hold
from app.services.auth import create_access_token
from tests.factories import make_slot, make_user, make_venue_room


def bearer(user) -> dict:
    token, _ = create_access_token(user)
    return {"Authorization": f"Bearer {token}"}


async def committed_users(engine, n: int, role: str = "user"):
    """Insert users directly (no password hashing) and mint access tokens for them."""
    async with AsyncSession(engine, expire_on_commit=False) as s:
        users = [await make_user(s, role=role) for _ in range(n)]
        await s.commit()
    return users, [bearer(u) for u in users]


async def seed_slot(engine, capacity: int = 1, price_cents: int = 10000) -> uuid.UUID:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        venue, room = await make_venue_room(s)
        slot = await make_slot(s, venue, room, capacity=capacity, price_cents=price_cents)
        await s.commit()
        return slot.id


async def insert_hold(engine, user_id, slot_id, *, quantity=1,
                      ttl=timedelta(minutes=10), status="active") -> uuid.UUID:
    """Create a DB hold directly, bypassing Redis (simulates a hold-layer failure)."""
    async with AsyncSession(engine, expire_on_commit=False) as s:
        hold = Hold(user_id=user_id, slot_id=slot_id, quantity=quantity, status=status,
                    expires_at=datetime.now(timezone.utc) + ttl)
        s.add(hold)
        await s.commit()
        return hold.id


async def scalar(engine, statement: str, **params):
    async with engine.connect() as conn:
        return (await conn.execute(text(statement), params)).scalar_one()


async def book(api, headers: dict, hold_id, key: str):
    return await api.post("/bookings", json={"hold_id": str(hold_id)},
                          headers={**headers, "Idempotency-Key": key})


from app.models import Room, Slot, Venue


def future(days: int, hour: int = 10) -> datetime:
    d = datetime.now(timezone.utc) + timedelta(days=days)
    return d.replace(hour=hour, minute=0, second=0, microsecond=0)


async def seed_venue(engine, *, city: str | None = None, tz: str | None = None):
    async with AsyncSession(engine, expire_on_commit=False) as s:
        extra = {"timezone": tz} if tz else {}
        venue = Venue(name=f"V-{uuid.uuid4().hex[:6]}", city=city or f"City-{uuid.uuid4().hex[:6]}", **extra)
        s.add(venue)
        await s.flush()
        room = Room(venue_id=venue.id, name="Room A")
        s.add(room)
        await s.commit()
        return venue.id, room.id


async def add_slot(engine, venue_id, room_id, start, *, hours=1, capacity=4,
                   price_cents=10000, booked=0, deleted=False) -> uuid.UUID:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        slot = Slot(venue_id=venue_id, room_id=room_id, start_time=start,
                    end_time=start + timedelta(hours=hours), capacity=capacity,
                    booked_count=booked, price_cents=price_cents,
                    deleted_at=datetime.now(timezone.utc) if deleted else None)
        s.add(slot)
        await s.commit()
        return slot.id


async def make_booking(api, engine, user, headers, slot_id, key: str = "k") -> dict:
    hold_id = await insert_hold(engine, user.id, slot_id)
    r = await book(api, headers, hold_id, key)
    assert r.status_code == 201, r.text
    return r.json()
