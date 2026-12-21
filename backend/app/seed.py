import argparse
import asyncio
import random
from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal, engine
from app.models import Room, Slot, Venue

CITIES = ["Gorakhpur", "Lucknow", "Varanasi", "Delhi", "Pune"]


async def seed(venues: int, rooms: int, days: int, slots_per_day: int) -> int:
    base = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=2, minute=0, second=0, microsecond=0)
    total = 0
    async with SessionLocal() as s:
        for v in range(venues):
            venue = Venue(name=f"Demo Library {v + 1}", address="1 Demo Road", city=CITIES[v % len(CITIES)])
            s.add(venue)
            await s.flush()
            for r in range(rooms):
                room = Room(venue_id=venue.id, name=f"Room {r + 1}")
                s.add(room)
                await s.flush()
                for d in range(days):
                    for h in range(slots_per_day):
                        start = base + timedelta(days=d, hours=h)
                        s.add(Slot(
                            venue_id=venue.id, room_id=room.id, start_time=start,
                            end_time=start + timedelta(hours=1),
                            capacity=random.choice([4, 6, 8, 10]),
                            price_cents=random.choice([5000, 7500, 10000]),
                        ))
                        total += 1
            await s.commit()
    await engine.dispose()
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Seed demo venues, rooms and slots")
    p.add_argument("--venues", type=int, default=20)
    p.add_argument("--rooms", type=int, default=5)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--slots-per-day", type=int, default=8)
    a = p.parse_args()
    print("slots created:", asyncio.run(seed(a.venues, a.rooms, a.days, a.slots_per_day)))
