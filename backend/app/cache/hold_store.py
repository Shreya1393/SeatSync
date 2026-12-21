import json
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import redis.asyncio as aioredis

# Shared prologue: KEYS[1]=expiry zset, KEYS[2]=holds hash, KEYS[3]=owners hash.
# Uses Redis server time and drops every hold whose expiry has passed.
_PURGE = """
local t = redis.call('TIME')
local now_ms = t[1] * 1000 + math.floor(t[2] / 1000)
local expired = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', now_ms)
for _, hid in ipairs(expired) do
  local v = redis.call('HGET', KEYS[2], hid)
  if v then
    local user = string.match(v, '^%d+|(.+)$')
    if user and redis.call('HGET', KEYS[3], user) == hid then
      redis.call('HDEL', KEYS[3], user)
    end
    redis.call('HDEL', KEYS[2], hid)
  end
end
if #expired > 0 then
  redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now_ms)
end
"""

_SUM_HELD = """
local held = 0
for _, v in ipairs(redis.call('HVALS', KEYS[2])) do
  held = held + tonumber(string.match(v, '^(%d+)|'))
end
"""

# ARGV: 1 hold_id, 2 user_id, 3 qty, 4 available, 5 ttl_ms, 6 json payload
# KEYS[4] = hold:{id}
RESERVE_LUA = (
    _PURGE
    + """
local existing = redis.call('HGET', KEYS[3], ARGV[2])
if existing then return {2, 0, existing} end
"""
    + _SUM_HELD
    + """
local qty = tonumber(ARGV[3])
if held + qty > tonumber(ARGV[4]) then return {0, held, ''} end
local ttl_ms = tonumber(ARGV[5])
local expires = now_ms + ttl_ms
redis.call('ZADD', KEYS[1], expires, ARGV[1])
redis.call('HSET', KEYS[2], ARGV[1], ARGV[3] .. '|' .. ARGV[2])
redis.call('HSET', KEYS[3], ARGV[2], ARGV[1])
redis.call('SET', KEYS[4], ARGV[6], 'PX', ttl_ms)
for i = 1, 3 do redis.call('PEXPIRE', KEYS[i], ttl_ms + 60000) end
return {1, held + qty, ARGV[1], expires}
"""
)

HELD_LUA = _PURGE + _SUM_HELD + "return held"

# ARGV: 1 hold_id, 2 required owner user_id ('' = skip owner check)
RELEASE_LUA = """
local v = redis.call('HGET', KEYS[2], ARGV[1])
if not v then return 0 end
local user = string.match(v, '^%d+|(.+)$')
if ARGV[2] ~= '' and ARGV[2] ~= user then return -1 end
redis.call('HDEL', KEYS[2], ARGV[1])
redis.call('ZREM', KEYS[1], ARGV[1])
if redis.call('HGET', KEYS[3], user) == ARGV[1] then
  redis.call('HDEL', KEYS[3], user)
end
redis.call('DEL', KEYS[4])
return 1
"""


def _s(value) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


@dataclass(frozen=True)
class ReserveResult:
    status: Literal["ok", "insufficient", "already_held"]
    held_total: int = 0
    hold_id: str | None = None
    expires_at_ms: int | None = None


class HoldStore:
    """Redis-backed hold accounting. All multi-key mutations are single Lua scripts."""

    def __init__(self, client: aioredis.Redis):
        self._r = client
        self._reserve = client.register_script(RESERVE_LUA)
        self._held = client.register_script(HELD_LUA)
        self._release = client.register_script(RELEASE_LUA)

    @staticmethod
    def _slot_keys(slot_id: UUID | str) -> list[str]:
        return [
            f"slot:{slot_id}:hold_expiry",
            f"slot:{slot_id}:holds",
            f"slot:{slot_id}:hold_owners",
        ]

    async def reserve(
        self, *, slot_id, hold_id, user_id, quantity: int, available: int, ttl_ms: int
    ) -> ReserveResult:
        payload = json.dumps(
            {
                "hold_id": str(hold_id),
                "user_id": str(user_id),
                "slot_id": str(slot_id),
                "quantity": quantity,
            }
        )
        res = await self._reserve(
            keys=[*self._slot_keys(slot_id), f"hold:{hold_id}"],
            args=[str(hold_id), str(user_id), quantity, available, ttl_ms, payload],
        )
        code = int(res[0])
        if code == 1:
            return ReserveResult("ok", int(res[1]), _s(res[2]), int(res[3]))
        if code == 2:
            return ReserveResult("already_held", hold_id=_s(res[2]))
        return ReserveResult("insufficient", held_total=int(res[1]))

    async def held_quantity(self, slot_id) -> int:
        keys = self._slot_keys(slot_id)
        return int(await self._held(keys=keys))

    async def release(self, *, slot_id, hold_id, user_id=None) -> int:
        """Returns 1 released, 0 not found/expired, -1 wrong owner."""
        res = await self._release(
            keys=[*self._slot_keys(slot_id), f"hold:{hold_id}"],
            args=[str(hold_id), str(user_id) if user_id else ""],
        )
        return int(res)

    async def get(self, hold_id) -> dict | None:
        raw = await self._r.get(f"hold:{hold_id}")
        if raw is None:
            return None
        data = json.loads(_s(raw))
        data["ttl_ms"] = await self._r.pttl(f"hold:{hold_id}")
        return data
