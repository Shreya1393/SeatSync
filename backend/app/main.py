import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.cache.redis import redis_client
from app.core.config import get_settings
from app.db.session import engine

settings = get_settings()
logging.basicConfig(level=settings.log_level)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(
    title="SeatSync API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
