import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, bookings, health, holds, payments, policies, slots, venues, webhooks
from app.api.error_handlers import register_exception_handlers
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


app = FastAPI(title="SeatSync API", version="0.10.0", lifespan=lifespan)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request.state.request_id = rid
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


# Added last so it is the outermost middleware and also decorates error responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=False,  # bearer tokens in headers, no cookies
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Cache", "X-RateLimit-Limit", "X-RateLimit-Remaining",
                    "Retry-After", "Idempotent-Replayed"],
    max_age=600,
)

register_exception_handlers(app)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(venues.router)
app.include_router(venues.rooms_router)
app.include_router(slots.router)
app.include_router(holds.router)
app.include_router(bookings.router)
app.include_router(payments.router)
app.include_router(admin.router)
app.include_router(webhooks.router)
app.include_router(policies.router)
