import hashlib

from app.services.payments import ChargeResult, GatewayError


class FakeGateway:
    """Records calls; can fail charges/refunds or run a hook mid-charge."""

    def __init__(self, fail_first: int = 0, always_fail: bool = False, on_charge=None,
                 refund_fail_first: int = 0, refund_always_fail: bool = False):
        self.fail_first, self.always_fail, self.on_charge = fail_first, always_fail, on_charge
        self.refund_fail_first, self.refund_always_fail = refund_fail_first, refund_always_fail
        self.charge_calls = 0
        self.refund_calls = 0
        self.charges: list[str] = []
        self.refunds: list[str] = []
        self.refund_amounts: list[int] = []

    async def charge(self, *, amount_cents, currency, idempotency_key):
        self.charge_calls += 1
        if self.always_fail or self.charge_calls <= self.fail_first:
            raise GatewayError("boom")
        if self.on_charge:
            await self.on_charge()
        ref = "fake_" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]
        self.charges.append(ref)
        return ChargeResult(ref=ref)

    async def refund(self, *, charge_ref, amount_cents, idempotency_key=None):
        self.refund_calls += 1
        if self.refund_always_fail or self.refund_calls <= self.refund_fail_first:
            raise GatewayError("refund boom")
        self.refunds.append(charge_ref)
        self.refund_amounts.append(amount_cents)
