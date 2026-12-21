import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.hold_store import HoldStore
from app.cache.redis import redis_client
from app.core.errors import Forbidden, InvalidToken, Unauthorized
from app.db.session import get_session
from app.models import User
from app.services.auth import decode_access_token, is_denylisted
from app.services.payments import PaymentGateway, get_default_gateway

bearer_scheme = HTTPBearer(auto_error=False)


def get_redis() -> Redis:
    return redis_client


def get_gateway() -> PaymentGateway:
    return get_default_gateway()


def get_hold_store(redis: Redis = Depends(get_redis)) -> HoldStore:
    return HoldStore(redis)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> User:
    if creds is None:
        raise Unauthorized("Missing bearer token")
    claims = decode_access_token(creds.credentials)
    if await is_denylisted(redis, claims["jti"]):
        raise InvalidToken("Token has been revoked")
    try:
        user_id = uuid.UUID(claims["sub"])
    except ValueError:
        raise InvalidToken("Invalid access token")
    user = await session.get(User, user_id)
    if user is None or user.deleted_at is not None or not user.is_active:
        raise Unauthorized("Account is unavailable")
    return user


def require_role(*roles: str):
    async def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden()
        return user

    return checker


from app.core.config import get_settings
from app.services.search_cache import SearchCache

require_admin = require_role("admin")


def get_search_cache(redis: Redis = Depends(get_redis)) -> SearchCache:
    return SearchCache(redis, get_settings().search_cache_ttl_seconds)
