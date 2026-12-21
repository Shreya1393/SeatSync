"""Seed venues/slots plus N users with pre-minted tokens (skips argon2 cost in the main scenario)."""
import argparse
import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

from app.core.config import get_settings
from app.db.session import SessionLocal, engine
from app.models import User
from app.seed import seed
from app.services.auth import hash_password

PASSWORD = "load-test-pass-1"


def mint(user: User, ttl_minutes: int) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user.id), "role": user.role, "type": "access", "jti": uuid.uuid4().hex,
         "iat": now, "exp": now + timedelta(minutes=ttl_minutes)},
        s.jwt_secret, algorithm=s.jwt_algorithm)


async def main(a) -> None:
    total = await seed(a.venues, a.rooms, a.days, a.slots_per_day)
    password_hash = await hash_password(PASSWORD)  # hashed once, shared by all load users
    run = uuid.uuid4().hex[:6]
    users = [User(email=f"load{i}-{run}@example.com", password_hash=password_hash,
                  full_name=f"Load User {i}", role="user") for i in range(a.users)]
    async with SessionLocal() as s:
        s.add_all(users)
        await s.commit()
    data = {"password": PASSWORD,
            "users": [{"id": str(u.id), "email": u.email, "token": mint(u, a.token_ttl_minutes)}
                      for u in users]}
    Path(a.out).write_text(json.dumps(data))
    await engine.dispose()
    print(f"slots: {total}, users: {len(users)}, tokens valid {a.token_ttl_minutes} min -> {a.out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--users", type=int, default=500)
    p.add_argument("--venues", type=int, default=20)
    p.add_argument("--rooms", type=int, default=5)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--slots-per-day", type=int, default=8)
    p.add_argument("--token-ttl-minutes", type=int, default=180)
    p.add_argument("--out", default="loadtest/tokens.json")
    asyncio.run(main(p.parse_args()))
