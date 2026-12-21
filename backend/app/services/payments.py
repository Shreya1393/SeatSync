import asyncio
import hashlib
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings


class GatewayError(Exception):
    """Transient gateway failure; safe to retry."""


@dataclass(frozen=True)
class ChargeResult:
    ref: str


class PaymentGateway(Protocol):
    async def charge(self, *, amount_cents: int, currency: str, idempotency_key: str) -> ChargeResult: ...

    async def refund(self, *, charge_ref: str, amount_cents: int,
                     idempotency_key: str | None = None) -> None: ...


class SimulatedGateway:
    """Stand-in for a real payment provider. No money moves anywhere."""

    def __init__(self, failure_rate: float = 0.0, latency_ms: int = 0, rng=random.random):
        self.failure_rate = failure_rate
        self.latency_ms = latency_ms
        self._rng = rng

    async def _delay(self) -> None:
        if self.latency_ms:
            await asyncio.sleep(self.latency_ms / 1000)

    async def charge(self, *, amount_cents: int, currency: str, idempotency_key: str) -> ChargeResult:
        await self._delay()
        if self._rng() < self.failure_rate:
            raise GatewayError("simulated gateway timeout")
        digest = hashlib.sha256(idempotency_key.encode()).hexdigest()[:20]
        return ChargeResult(ref=f"sim_{digest}")  # same key -> same charge

    async def refund(self, *, charge_ref: str, amount_cents: int,
                     idempotency_key: str | None = None) -> None:
        await self._delay()


@lru_cache
def get_default_gateway() -> SimulatedGateway:
    s = get_settings()
    return SimulatedGateway(s.payment_failure_rate, s.payment_latency_ms)
