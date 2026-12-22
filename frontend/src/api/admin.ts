import { apiFetch } from "./client";
import type { BookingListParams } from "./booking";
import type {
  AdminFilters, Booking, CancellationReport, DashboardSummary, GroupBy, OccupancyRow, Page, RevenueRow,
} from "./types";

const base = (f: AdminFilters) => ({ date_from: f.dateFrom, date_to: f.dateTo, venue_id: f.venueId });

export const adminApi = {
  summary: (f: AdminFilters) =>
    apiFetch<DashboardSummary>("/admin/dashboard/summary", { auth: true, query: base(f) }),
  occupancy: (f: AdminFilters, groupBy: GroupBy) =>
    apiFetch<OccupancyRow[]>("/admin/dashboard/occupancy", { auth: true, query: { ...base(f), group_by: groupBy } }),
  revenue: (f: AdminFilters, groupBy: GroupBy) =>
    apiFetch<RevenueRow[]>("/admin/dashboard/revenue", { auth: true, query: { ...base(f), group_by: groupBy } }),
  cancellations: (f: AdminFilters, page: number, pageSize: number) =>
    apiFetch<CancellationReport>("/admin/dashboard/cancellations", {
      auth: true,
      query: { ...base(f), limit: pageSize, offset: (page - 1) * pageSize },
    }),
  bookings: (p: BookingListParams) =>
    apiFetch<Page<Booking>>("/admin/bookings", {
      auth: true,
      query: { status: p.status, limit: p.pageSize, offset: (p.page - 1) * p.pageSize },
    }),
};
