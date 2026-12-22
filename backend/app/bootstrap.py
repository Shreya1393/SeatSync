"""Idempotent startup tasks for hosts without a shell (e.g. Render's free tier).

Environment:
  BOOTSTRAP_DEMO_DATA=true   seed demo venues once, then keep ~a week of future slots available
  ADMIN_EMAIL, ADMIN_PASSWORD  create or promote this admin user (password must be 8+ chars)
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.cli import create_admin
from app.db.session import SessionLocal, engine
from app.models import Room, Slot, Venue
from app.seed import seed

log = logging.getLogger("bootstrap")

MIN_UPCOMING_SLOTS = 40
DEFAULT_DAYS = 7
DEFAULT_SLOTS_PER_DAY = 6


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def grid_start(now: datetime | None = None) -> datetime:
    """Same grid the seeder uses: tomorrow 02:00 UTC, one slot per hour."""
    now = now or datetime.now(timezone.utc)
    return (now + timedelta(days=1)).replace(hour=2, minute=0, second=0, microsecond=0)


def decide_seeding(*, venues: int, upcoming_slots: int, min_upcoming: int = MIN_UPCOMING_SLOTS) -> str:
    if venues == 0:
        return "seed"
    return "top_up" if upcoming_slots < min_upcoming else "none"


async def top_up_slots(session_factory=SessionLocal, *, days: int = DEFAULT_DAYS,
                       slots_per_day: int = DEFAULT_SLOTS_PER_DAY, room_ids=None) -> int:
    """Add the missing slots for the coming days to existing rooms. Safe to run repeatedly."""
    base = grid_start()
    created = 0
    async with session_factory() as s:
        query = (
            select(Room.id, Room.venue_id)
            .join(Venue, Venue.id == Room.venue_id)
            .where(Room.deleted_at.is_(None), Venue.deleted_at.is_(None))
        )
        if room_ids is not None:
            query = query.where(Room.id.in_(list(room_ids)))
        rooms = [(r[0], r[1]) for r in (await s.execute(query)).all()]
        if not rooms:
            return 0
        existing = {
            (r[0], r[1])
            for r in (await s.execute(
                select(Slot.room_id, Slot.start_time).where(
                    Slot.room_id.in_([rid for rid, _ in rooms]),
                    Slot.start_time >= base, Slot.deleted_at.is_(None))
            )).all()
        }
        for room_id, venue_id in rooms:
            for d in range(days):
                for h in range(slots_per_day):
                    start = base + timedelta(days=d, hours=h)
                    if (room_id, start) in existing:
                        continue
                    try:
                        async with s.begin_nested():  # a manual slot may overlap the grid; skip it
                            s.add(Slot(venue_id=venue_id, room_id=room_id, start_time=start,
                                       end_time=start + timedelta(hours=1), capacity=6, price_cents=7500))
                            await s.flush()
                        created += 1
                    except IntegrityError:
                        log.warning("skipped conflicting slot for room %s at %s", room_id, start)
        await s.commit()
    return created


async def ensure_demo_data() -> str:
    now = datetime.now(timezone.utc)
    async with SessionLocal() as s:
        venues = await s.scalar(select(func.count(Venue.id)).where(Venue.deleted_at.is_(None))) or 0
        upcoming = await s.scalar(
            select(func.count(Slot.id)).where(Slot.start_time > now, Slot.deleted_at.is_(None))) or 0
    action = decide_seeding(venues=venues, upcoming_slots=upcoming)
    if action == "seed":
        total = await seed(3, 2, DEFAULT_DAYS, DEFAULT_SLOTS_PER_DAY)
        return f"seeded {total} slots"
    if action == "top_up":
        return f"topped up {await top_up_slots()} slots"
    return f"demo data fine ({venues} venues, {upcoming} upcoming slots)"


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        if _truthy(os.getenv("BOOTSTRAP_DEMO_DATA")):
            print("[bootstrap]", await ensure_demo_data())
        email, password = os.getenv("ADMIN_EMAIL"), os.getenv("ADMIN_PASSWORD")
        if email and password:
            if len(password) < 8:
                print("[bootstrap] ADMIN_PASSWORD is shorter than 8 characters; skipping admin")
            else:
                print(f"[bootstrap] admin {await create_admin(email, password, os.getenv('ADMIN_NAME', 'Admin'))}: {email}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
