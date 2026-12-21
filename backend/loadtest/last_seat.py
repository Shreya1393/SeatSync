"""Real-network concurrency proof: many HTTP clients race for the last seat(s).

--mode holds         each user does POST /holds then POST /bookings (full path)
--mode confirm-only  holds are pre-inserted in the DB, bypassing Redis, so every
                     request reaches the atomic capacity claim (DB-level guarantee)
Exit code 0 only if exactly --capacity bookings succeeded and booked_count matches.
"""
import argparse
import asyncio
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import text

from app.db.session import SessionLocal, engine
from app.models import Hold, Room, Slot, User, Venue
from app.services.auth import create_access_token


async def setup(n_users: int, capacity: int, mode: str):
    now = datetime.now(timezone.utc)
    start = (now + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    async with SessionLocal() as s:
        venue = Venue(name=f"LastSeat-{uuid.uuid4().hex[:6]}", city="Loadtown")
        s.add(venue)
        await s.flush()
        room = Room(venue_id=venue.id, name="Room A")
        s.add(room)
        await s.flush()
        slot = Slot(venue_id=venue.id, room_id=room.id, start_time=start,
                    end_time=start + timedelta(hours=1), capacity=capacity, price_cents=10000)
        users = [User(email=f"ls{i}-{uuid.uuid4().hex[:8]}@example.com", password_hash="x",
                      full_name="Last Seat", role="user") for i in range(n_users)]
        s.add_all([slot, *users])
        await s.flush()
        holds: dict = {}
        if mode == "confirm-only":
            for u in users:
                hold = Hold(user_id=u.id, slot_id=slot.id, quantity=1, status="active",
                            expires_at=now + timedelta(minutes=10))
                s.add(hold)
                holds[u.id] = hold
            await s.flush()
        await s.commit()
        return slot.id, [(u, create_access_token(u)[0], holds[u.id].id if holds else None) for u in users]


async def attempt(client, gate, slot_id, token, hold_id) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    await gate.wait()
    if hold_id is None:
        r = await client.post("/holds", json={"slot_id": str(slot_id)}, headers=headers)
        if r.status_code != 201:
            return f"hold:{r.status_code}"
        hold_id = r.json()["id"]
    r = await client.post("/bookings", json={"hold_id": str(hold_id)},
                          headers={**headers, "Idempotency-Key": uuid.uuid4().hex})
    return f"book:{r.status_code}"


async def main(a) -> int:
    slot_id, users = await setup(a.users, a.capacity, a.mode)
    limits = httpx.Limits(max_connections=a.users, max_keepalive_connections=a.users)
    async with httpx.AsyncClient(base_url=a.base_url, timeout=60, limits=limits) as client:
        gate = asyncio.Event()
        tasks = [asyncio.create_task(attempt(client, gate, slot_id, tok, hid)) for _, tok, hid in users]
        await asyncio.sleep(1)  # let every task reach the starting line
        t0 = time.perf_counter()
        gate.set()
        results = Counter(await asyncio.gather(*tasks))
        elapsed = time.perf_counter() - t0

    async with SessionLocal() as s:
        booked = (await s.execute(text("SELECT booked_count FROM slots WHERE id = :i"), {"i": slot_id})).scalar_one()
        confirmed = (await s.execute(text(
            "SELECT count(*) FROM bookings WHERE slot_id = :i AND status = 'confirmed'"), {"i": slot_id})).scalar_one()
    await engine.dispose()

    print(f"mode={a.mode} users={a.users} capacity={a.capacity} elapsed={elapsed:.2f}s")
    print("responses:", dict(sorted(results.items())))
    print(f"DB: booked_count={booked} confirmed_bookings={confirmed}")
    ok = results.get("book:201", 0) == a.capacity == booked == confirmed
    print("RESULT:", "PASS (no overbooking)" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://localhost:8000")
    p.add_argument("--users", type=int, default=200)
    p.add_argument("--capacity", type=int, default=1)
    p.add_argument("--mode", choices=["holds", "confirm-only"], default="holds")
    sys.exit(asyncio.run(main(p.parse_args())))
