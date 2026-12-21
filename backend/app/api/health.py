import asyncio
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.cache.redis import redis_client
from app.db.session import engine

router = APIRouter(tags=["health"])
log = logging.getLogger(__name__)

CHECK_TIMEOUT_S = 2.0


async def check_postgres() -> None:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))


async def check_redis() -> None:
    await redis_client.ping()


async def _run(check) -> str:
    try:
        await asyncio.wait_for(check(), timeout=CHECK_TIMEOUT_S)
        return "ok"
    except Exception as exc:  # report any failure as "down"
        log.warning("health check %s failed: %r", check.__name__, exc)
        return "down"


@router.get("/health", summary="Liveness and dependency check")
async def health() -> JSONResponse:
    pg, rd = await asyncio.gather(_run(check_postgres), _run(check_redis))
    healthy = pg == "ok" and rd == "ok"
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "checks": {"postgres": pg, "redis": rd},
        },
    )
