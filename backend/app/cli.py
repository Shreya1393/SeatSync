import argparse
import asyncio

from sqlalchemy import func, select

from app.db.session import SessionLocal, engine
from app.models import User
from app.services.auth import hash_password


async def create_admin(email: str, password: str, name: str) -> str:
    email = email.strip().lower()
    async with SessionLocal() as s:
        user = await s.scalar(
            select(User).where(func.lower(User.email) == email, User.deleted_at.is_(None))
        )
        if user:
            user.role = "admin"
            action = "promoted"
        else:
            s.add(User(email=email, password_hash=await hash_password(password),
                       full_name=name, role="admin"))
            action = "created"
        await s.commit()
    await engine.dispose()
    return action


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Create or promote an admin user")
    p.add_argument("--email", required=True)
    p.add_argument("--password", required=True)
    p.add_argument("--name", default="Admin")
    a = p.parse_args()
    print(f"admin {asyncio.run(create_admin(a.email, a.password, a.name))}: {a.email}")
