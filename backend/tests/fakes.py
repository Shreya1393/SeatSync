import hashlib

from app.services.payments import ChargeResult, GatewayError


class FakeGateway:
    """Records calls; can fail the first N charges, always fail, or run a hook mid-charge."""

    def __init__(self, fail_first: int = 0, always_fail: bool = False, on_charge=None):
        self.fail_first, self.always_fail, self.on_charge = fail_first, always_fail, on_charge
        self.charge_calls = 0
        self.charges: list[str] = []
        self.refunds: list[str] = []

    async def charge(self, *, amount_cents, currency, idempotency_key):
        self.charge_calls += 1
        if self.always_fail or self.charge_calls <= self.fail_first:
            raise GatewayError("boom")
        if self.on_charge:
            await self.on_charge()
        ref = "fake_" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]
        self.charges.append(ref)
        return ChargeResult(ref=ref)

    async def refund(self, *, charge_ref, amount_cents):
        self.refunds.append(charge_ref)
