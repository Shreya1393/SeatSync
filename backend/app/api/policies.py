from fastapi import APIRouter

from app.schemas.policy import CancellationPolicy, PolicyTier
from app.services.refunds import policy_tiers

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("/cancellation", response_model=CancellationPolicy)
async def cancellation_policy():
    return CancellationPolicy(tiers=[PolicyTier(**t) for t in policy_tiers()], admin_refund_percent=100)
