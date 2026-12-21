import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import Date, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.errors import InvalidRange
from app.models import Booking, Payment, Slot, User, Venue
from app.schemas.admin import (
    BookingCounts, CancellationItem, CancellationReport, DashboardSummary, OccupancyRow,
    OccupancySummary, RevenueRow, RevenueSummary, Window,
)

MAX_RANGE_DAYS = 366


def _rate(n: int, d: int) -> float:
    return round(n / d, 4) if d else 0.0


def resolve_window(date_from: date | None, date_to: date | None):
    today = datetime.now(timezone.utc).date()
    d_from = date_from or today - timedelta(days=30)
    d_to = date_to or today + timedelta(days=30)
    if d_to < d_from:
        raise InvalidRange("date_to must be on or after date_from")
    if (d_to - d_from).days > MAX_RANGE_DAYS:
        raise InvalidRange(f"date range cannot exceed {MAX_RANGE_DAYS} days")
    lo = datetime.combine(d_from, time.min, tzinfo=timezone.utc)
    hi = datetime.combine(d_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return d_from, d_to, lo, hi


def _slot_window(lo, hi, venue_id):
    conds = [Slot.start_time >= lo, Slot.start_time < hi]
    if venue_id:
        conds.append(Slot.venue_id == venue_id)
    return conds


def _utc_day():
    # literal_column avoids a bind parameter so SELECT and GROUP BY expressions match exactly
    return cast(func.timezone(literal_column("'UTC'"), Slot.start_time), Date)


async def summary(session: AsyncSession, d_from, d_to, lo, hi, venue_id) -> DashboardSummary:
    conds = _slot_window(lo, hi, venue_id)
    occ = (await session.execute(
        select(func.count(Slot.id), func.coalesce(func.sum(Slot.capacity), 0),
               func.coalesce(func.sum(Slot.booked_count), 0))
        .where(Slot.deleted_at.is_(None), *conds)
    )).one()
    b = (await session.execute(
        select(
            func.count(Booking.id).filter(Booking.status == "confirmed"),
            func.count(Booking.id).filter(Booking.status == "cancelled"),
            func.coalesce(func.sum(Payment.amount_cents), 0),
            func.coalesce(func.sum(Payment.refunded_cents), 0),
        )
        .select_from(Booking)
        .join(Slot, Slot.id == Booking.slot_id)
        .join(Payment, Payment.booking_id == Booking.id)
        .where(*conds)
    )).one()
    slots, capacity, booked = int(occ[0]), int(occ[1]), int(occ[2])
    confirmed, cancelled, gross, refunded = int(b[0]), int(b[1]), int(b[2]), int(b[3])
    return DashboardSummary(
        window=Window(date_from=d_from, date_to=d_to),
        occupancy=OccupancySummary(slots=slots, capacity=capacity, seats_booked=booked,
                                   occupancy_rate=_rate(booked, capacity)),
        bookings=BookingCounts(confirmed=confirmed, cancelled=cancelled,
                               cancellation_rate=_rate(cancelled, confirmed + cancelled)),
        revenue=RevenueSummary(gross_cents=gross, refunded_cents=refunded, net_cents=gross - refunded),
    )


async def occupancy(session: AsyncSession, lo, hi, venue_id, group_by: str) -> list[OccupancyRow]:
    conds = [Slot.deleted_at.is_(None), *_slot_window(lo, hi, venue_id)]
    aggs = (func.count(Slot.id), func.coalesce(func.sum(Slot.capacity), 0),
            func.coalesce(func.sum(Slot.booked_count), 0))
    if group_by == "venue":
        q = (select(Venue.id, Venue.name, *aggs).select_from(Slot)
             .join(Venue, Venue.id == Slot.venue_id).where(*conds)
             .group_by(Venue.id, Venue.name).order_by(Venue.name, Venue.id))
    else:
        day = _utc_day()
        q = select(day, day, *aggs).where(*conds).group_by(day).order_by(day)
    rows = (await session.execute(q)).all()
    return [
        OccupancyRow(key=str(k), label=str(lbl), slots=int(n), capacity=int(cap),
                     seats_booked=int(bk), occupancy_rate=_rate(int(bk), int(cap)))
        for k, lbl, n, cap, bk in rows
    ]


async def revenue(session: AsyncSession, lo, hi, venue_id, group_by: str) -> list[RevenueRow]:
    conds = _slot_window(lo, hi, venue_id)
    aggs = (func.count(Booking.id), func.coalesce(func.sum(Payment.amount_cents), 0),
            func.coalesce(func.sum(Payment.refunded_cents), 0))
    if group_by == "venue":
        q = (select(Venue.id, Venue.name, *aggs).select_from(Booking)
             .join(Slot, Slot.id == Booking.slot_id)
             .join(Payment, Payment.booking_id == Booking.id)
             .join(Venue, Venue.id == Slot.venue_id).where(*conds)
             .group_by(Venue.id, Venue.name).order_by(Venue.name, Venue.id))
    else:
        day = _utc_day()
        q = (select(day, day, *aggs).select_from(Booking)
             .join(Slot, Slot.id == Booking.slot_id)
             .join(Payment, Payment.booking_id == Booking.id)
             .where(*conds).group_by(day).order_by(day))
    rows = (await session.execute(q)).all()
    return [
        RevenueRow(key=str(k), label=str(lbl), bookings=int(n), gross_cents=int(g),
                   refunded_cents=int(r), net_cents=int(g) - int(r))
        for k, lbl, n, g, r in rows
    ]


async def cancellations(session: AsyncSession, lo, hi, venue_id, limit: int, offset: int) -> CancellationReport:
    actor = aliased(User)
    conds = [Booking.status == "cancelled", *_slot_window(lo, hi, venue_id)]

    def joined(q):
        return (q.select_from(Booking)
                .join(Slot, Slot.id == Booking.slot_id)
                .join(Payment, Payment.booking_id == Booking.id)
                .outerjoin(actor, actor.id == Booking.cancelled_by))

    t = (await session.execute(
        joined(select(
            func.count(Booking.id),
            func.coalesce(func.sum(Payment.refunded_cents), 0),
            func.count(Booking.id).filter(actor.role == "admin"),
        )).where(*conds)
    )).one()
    total, refunded, by_admin = int(t[0]), int(t[1]), int(t[2])

    rows = (await session.execute(
        joined(select(Booking, Slot, Payment, actor.role)).where(*conds)
        .order_by(Booking.cancelled_at.desc(), Booking.id).limit(limit).offset(offset)
    )).all()
    items = [
        CancellationItem(
            booking_id=b.id, user_id=b.user_id, slot_id=b.slot_id, venue_id=s.venue_id,
            slot_start=s.start_time, quantity=b.quantity, amount_cents=p.amount_cents,
            refunded_cents=p.refunded_cents, cancelled_at=b.cancelled_at,
            cancelled_by=b.cancelled_by, cancelled_by_role=role,
        )
        for b, s, p, role in rows
    ]
    return CancellationReport(total=total, refunded_cents=refunded,
                              cancelled_by_user=total - by_admin, cancelled_by_admin=by_admin,
                              items=items, limit=limit, offset=offset)
