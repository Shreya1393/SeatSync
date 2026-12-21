from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


@asynccontextmanager
async def worker_resources():
    """Fresh engine and Redis client per task run: each task owns its own event loop (asyncio.run)."""
    s = get_settings()
    engine = create_async_engine(s.database_url, poolclass=NullPool)
    redis = aioredis.from_url(s.redis_url, decode_responses=True)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False), redis
    finally:
        await redis.aclose()
        await engine.dispose()
