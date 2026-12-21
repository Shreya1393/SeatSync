import uuid
from datetime import date as date_type
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.db.session import get_session
from app.schemas.admin import CancellationReport, DashboardSummary, OccupancyRow, RevenueRow
from app.schemas.bookings import BookingPage
from app.services import admin_stats, bookings as booking_svc

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

GroupBy = Literal["venue", "day"]


@router.get("/dashboard/summary", response_model=DashboardSummary)
async def dashboard_summary(
    date_from: date_type | None = None, date_to: date_type | None = None,
    venue_id: uuid.UUID | None = None, session: AsyncSession = Depends(get_session),
):
    d_from, d_to, lo, hi = admin_stats.resolve_window(date_from, date_to)
    return await admin_stats.summary(session, d_from, d_to, lo, hi, venue_id)


@router.get("/dashboard/occupancy", response_model=list[OccupancyRow])
async def dashboard_occupancy(
    group_by: GroupBy = "venue", date_from: date_type | None = None,
    date_to: date_type | None = None, venue_id: uuid.UUID | None = None,
    session: AsyncSession = Depends(get_session),
):
    _, _, lo, hi = admin_stats.resolve_window(date_from, date_to)
    return await admin_stats.occupancy(session, lo, hi, venue_id, group_by)


@router.get("/dashboard/revenue", response_model=list[RevenueRow])
async def dashboard_revenue(
    group_by: GroupBy = "venue", date_from: date_type | None = None,
    date_to: date_type | None = None, venue_id: uuid.UUID | None = None,
    session: AsyncSession = Depends(get_session),
):
    _, _, lo, hi = admin_stats.resolve_window(date_from, date_to)
    return await admin_stats.revenue(session, lo, hi, venue_id, group_by)


@router.get("/dashboard/cancellations", response_model=CancellationReport)
async def dashboard_cancellations(
    date_from: date_type | None = None, date_to: date_type | None = None,
    venue_id: uuid.UUID | None = None, limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0), session: AsyncSession = Depends(get_session),
):
    _, _, lo, hi = admin_stats.resolve_window(date_from, date_to)
    return await admin_stats.cancellations(session, lo, hi, venue_id, limit, offset)


@router.get("/bookings", response_model=BookingPage)
async def admin_list_bookings(
    user_id: uuid.UUID | None = None, venue_id: uuid.UUID | None = None,
    status: Literal["confirmed", "cancelled"] | None = None,
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    return await booking_svc.list_bookings(
        session, user_id=user_id, venue_id=venue_id, status=status, limit=limit, offset=offset)
