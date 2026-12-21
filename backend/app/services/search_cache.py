import hashlib
import json
import logging
from dataclasses import dataclass

from redis.asyncio import Redis

log = logging.getLogger(__name__)
VERSION_KEY = "search:version"


@dataclass(frozen=True)
class CacheLookup:
    key: str | None      # None => cache unavailable, do not store
    payload: str | None  # None => miss


class SearchCache:
    """Version-stamped cache. bump() invalidates every cached search at once."""

    def __init__(self, redis: Redis, ttl: int):
        self._r = redis
        self._ttl = ttl

    async def lookup(self, params: dict) -> CacheLookup:
        try:
            version = await self._r.get(VERSION_KEY) or "0"
            digest = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()
            key = f"search:v{version}:{digest}"
            return CacheLookup(key, await self._r.get(key))
        except Exception:
            log.warning("search cache lookup failed; falling back to database", exc_info=True)
            return CacheLookup(None, None)

    async def store(self, key: str, payload: str) -> None:
        try:
            await self._r.set(key, payload, ex=self._ttl)
        except Exception:
            log.warning("search cache store failed", exc_info=True)

    async def bump(self) -> None:
        try:
            await self._r.incr(VERSION_KEY)
        except Exception:
            log.warning("search cache invalidation failed; entries expire by TTL", exc_info=True)
