import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.errors import EmailTaken, InvalidCredentials, InvalidToken
from app.models import RefreshToken, User

_ph = PasswordHasher()
_DUMMY_HASH = _ph.hash("not-a-real-password")
DENYLIST_PREFIX = "denylist:jti:"


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int


def _norm(email: str) -> str:
    return email.strip().lower()


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------- passwords ----------
async def hash_password(password: str) -> str:
    return await run_in_threadpool(_ph.hash, password)


async def verify_password(hashed: str, password: str) -> bool:
    try:
        return await run_in_threadpool(_ph.verify, hashed, password)
    except (VerificationError, InvalidHashError):
        return False


# ---------- access tokens ----------
def create_access_token(user) -> tuple[str, int]:
    s = get_settings()
    now = datetime.now(timezone.utc)
    ttl = s.access_token_ttl_minutes * 60
    claims = {
        "sub": str(user.id),
        "role": user.role,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
    }
    return jwt.encode(claims, s.jwt_secret, algorithm=s.jwt_algorithm), ttl


def decode_access_token(token: str) -> dict:
    s = get_settings()
    try:
        claims = jwt.decode(
            token, s.jwt_secret, algorithms=[s.jwt_algorithm],
            leeway=10, options={"require": ["exp", "iat", "sub", "jti"]},
        )
    except jwt.ExpiredSignatureError:
        raise InvalidToken("Access token expired")
    except jwt.PyJWTError:
        raise InvalidToken("Invalid access token")
    if claims.get("type") != "access":
        raise InvalidToken("Invalid access token")
    return claims


async def denylist_access_token(redis: Redis, claims: dict) -> None:
    ttl = int(claims["exp"] - datetime.now(timezone.utc).timestamp())
    if ttl > 0:
        await redis.set(f"{DENYLIST_PREFIX}{claims['jti']}", "1", ex=ttl)


async def is_denylisted(redis: Redis, jti: str) -> bool:
    return bool(await redis.exists(f"{DENYLIST_PREFIX}{jti}"))


# ---------- signup / login ----------
async def signup(session: AsyncSession, *, email: str, password: str, full_name: str) -> User:
    email = _norm(email)
    taken = await session.scalar(
        select(User.id).where(func.lower(User.email) == email, User.deleted_at.is_(None))
    )
    if taken:
        raise EmailTaken()
    user = User(
        email=email,
        password_hash=await hash_password(password),
        full_name=full_name.strip(),
        role="user",
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:  # lost a race with a concurrent signup
        await session.rollback()
        raise EmailTaken()
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(
        select(User).where(func.lower(User.email) == _norm(email), User.deleted_at.is_(None))
    )
    ok = await verify_password(user.password_hash if user else _DUMMY_HASH, password)
    if user is None or not ok or not user.is_active:
        raise InvalidCredentials()
    return user


async def issue_token_pair(
    session: AsyncSession, user: User, *, family_id: uuid.UUID | None = None
) -> TokenPair:
    raw = secrets.token_urlsafe(48)
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=_hash_token(raw),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=get_settings().refresh_token_ttl_days),
        )
    )
    await session.flush()
    access, ttl = create_access_token(user)
    return TokenPair(access, raw, ttl)


async def login(session: AsyncSession, email: str, password: str) -> TokenPair:
    user = await authenticate(session, email, password)
    pair = await issue_token_pair(session, user)
    await session.commit()
    return pair


# ---------- refresh / logout ----------
async def _revoke_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=func.now())
        .execution_options(synchronize_session=False)
    )


async def refresh(session: AsyncSession, raw_token: str) -> TokenPair:
    row = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == _hash_token(raw_token))
    )
    if row is None:
        raise InvalidToken("Invalid refresh token")

    reuse_msg = "Refresh token reuse detected; session revoked"
    if row.revoked_at is not None:
        await _revoke_family(session, row.family_id)
        await session.commit()
        raise InvalidToken(reuse_msg)
    if row.expires_at <= datetime.now(timezone.utc):
        raise InvalidToken("Refresh token expired")

    # Atomic claim: exactly one concurrent request can flip revoked_at.
    claimed = await session.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=func.now())
        .returning(RefreshToken.id)
        .execution_options(synchronize_session=False)
    )
    if claimed.first() is None:
        await _revoke_family(session, row.family_id)
        await session.commit()
        raise InvalidToken(reuse_msg)

    user = await session.get(User, row.user_id)
    if user is None or user.deleted_at is not None or not user.is_active:
        await session.rollback()
        raise InvalidToken("Invalid refresh token")

    pair = await issue_token_pair(session, user, family_id=row.family_id)
    await session.commit()
    return pair


async def revoke_refresh_family(session: AsyncSession, raw_token: str) -> None:
    """Idempotent: unknown tokens are ignored."""
    row = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == _hash_token(raw_token))
    )
    if row is not None:
        await _revoke_family(session, row.family_id)
        await session.commit()
