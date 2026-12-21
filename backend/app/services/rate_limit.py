import logging
import math
from dataclasses import dataclass
from uuid import UUID

from redis.asyncio import Redis

log = logging.getLogger(__name__)

# KEYS[1] bucket hash; ARGV: capacity, refill tokens per ms, cost.
# Returns {allowed (0/1), tokens left, retry_after_ms}.
BUCKET_LUA = """
local t = redis.call('TIME')
local now_ms = t[1] * 1000 + math.floor(t[2] / 1000)
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])

local data = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(data[1])
local ts = tonumber(data[2])
if tokens == nil then
  tokens = capacity
  ts = now_ms
end

tokens = math.min(capacity, tokens + math.max(0, now_ms - ts) * rate)
local allowed = 0
local retry_ms = 0
if tokens >= cost then
  tokens = tokens - cost
  allowed = 1
else
  retry_ms = math.ceil((cost - tokens) / rate)
end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now_ms)
redis.call('PEXPIRE', KEYS[1], math.ceil(capacity / rate) + 1000)
return {allowed, math.floor(tokens), retry_ms}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after_seconds: int
    degraded: bool = False  # True when Redis was unavailable and the limiter failed open


class RateLimiter:
    def __init__(self, redis: Redis):
        self._script = redis.register_script(BUCKET_LUA)

    async def check(self, scope: str, user_id: UUID | str, capacity: int, per_minute: int,
                    cost: int = 1) -> RateLimitResult:
        key = f"rl:{scope}:{user_id}"
        try:
            allowed, tokens, retry_ms = await self._script(
                keys=[key], args=[capacity, per_minute / 60000, cost])
        except Exception:
            log.warning("rate limiter unavailable; failing open", exc_info=True)
            return RateLimitResult(True, capacity, 0, degraded=True)
        retry_ms = int(retry_ms)
        retry_after = max(1, math.ceil(retry_ms / 1000)) if retry_ms else 0
        return RateLimitResult(bool(int(allowed)), int(tokens), retry_after)
