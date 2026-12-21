import pytest

from app.services.payments import GatewayError, SimulatedGateway


async def test_same_idempotency_key_gives_same_charge_ref():
    gw = SimulatedGateway()
    a = await gw.charge(amount_cents=100, currency="INR", idempotency_key="k")
    b = await gw.charge(amount_cents=100, currency="INR", idempotency_key="k")
    c = await gw.charge(amount_cents=100, currency="INR", idempotency_key="other")
    assert a.ref == b.ref != c.ref and a.ref.startswith("sim_")


async def test_failure_rate_controls_errors():
    with pytest.raises(GatewayError):
        await SimulatedGateway(failure_rate=1.0).charge(amount_cents=1, currency="INR", idempotency_key="k")
    await SimulatedGateway(failure_rate=0.0).charge(amount_cents=1, currency="INR", idempotency_key="k")
