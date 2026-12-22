import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";
import { adminApi } from "./admin";
import { bookingsApi, holdsApi, policyApi, type BookingListParams } from "./booking";
import { catalogApi } from "./catalog";
import type { AdminFilters, GroupBy, SlotSearchParams, Venue } from "./types";

// ---------- catalog ----------
export function useVenues() {
  return useQuery({ queryKey: ["venues"], queryFn: () => catalogApi.venues(), staleTime: 5 * 60_000 });
}

/** id -> venue, for screens that only have venue ids (bookings, admin tables). */
export function useVenueMap(): Map<string, Venue> {
  const { data } = useVenues();
  return useMemo(() => new Map((data?.items ?? []).map((v) => [v.id, v] as const)), [data]);
}

export function useVenue(id: string | undefined) {
  return useQuery({
    queryKey: ["venue", id], queryFn: () => catalogApi.venue(id!), enabled: !!id, staleTime: 5 * 60_000,
  });
}

export function useRooms(venueId: string | undefined) {
  return useQuery({
    queryKey: ["rooms", venueId], queryFn: () => catalogApi.rooms(venueId!), enabled: !!venueId, staleTime: 5 * 60_000,
  });
}

export function useSlotSearch(params: SlotSearchParams) {
  return useQuery({
    queryKey: ["slots", "search", params],
    queryFn: ({ signal }) => catalogApi.searchSlots(params, signal),
    placeholderData: keepPreviousData, // no empty flash while paging
    staleTime: 30_000, // matches the server-side cache TTL
  });
}

export function useSlot(id: string | undefined) {
  return useQuery({
    queryKey: ["slots", "detail", id],
    queryFn: () => catalogApi.slot(id!),
    enabled: !!id,
    refetchInterval: 15_000, // live "available" count includes other people's holds
  });
}

// ---------- holds and bookings ----------
export function useHold(id: string | undefined) {
  return useQuery({ queryKey: ["hold", id], queryFn: () => holdsApi.get(id!), enabled: !!id, staleTime: 10_000 });
}

export function useCreateHold() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { slotId: string; quantity: number }) => holdsApi.create(v.slotId, v.quantity),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["slots"] }),
  });
}

export function useReleaseHold() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => holdsApi.release(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["slots"] }),
  });
}

export function useConfirmBooking() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { holdId: string; key: string }) => bookingsApi.confirm(v.holdId, v.key),
    onSuccess: (booking) => {
      qc.setQueryData(["booking", booking.id], booking);
      void qc.invalidateQueries({ queryKey: ["bookings"] });
      void qc.invalidateQueries({ queryKey: ["slots"] });
      void qc.invalidateQueries({ queryKey: ["hold"] });
    },
  });
}

export function useBooking(id: string | undefined) {
  return useQuery({ queryKey: ["booking", id], queryFn: () => bookingsApi.get(id!), enabled: !!id });
}

export function useBookings(params: BookingListParams) {
  return useQuery({
    queryKey: ["bookings", "list", params],
    queryFn: () => bookingsApi.list(params),
    placeholderData: keepPreviousData,
  });
}

export function useCancelBooking() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: string; reason?: string }) => bookingsApi.cancel(v.id, v.reason),
    onSuccess: (booking) => {
      qc.setQueryData(["booking", booking.id], booking);
      void qc.invalidateQueries({ queryKey: ["bookings"] });
      void qc.invalidateQueries({ queryKey: ["slots"] }); // freed seats show up in search
    },
  });
}

// ---------- admin ----------
export function useAdminSummary(f: AdminFilters, enabled = true) {
  return useQuery({ queryKey: ["admin", "summary", f], queryFn: () => adminApi.summary(f), enabled });
}
export function useAdminOccupancy(f: AdminFilters, groupBy: GroupBy) {
  return useQuery({ queryKey: ["admin", "occupancy", f, groupBy], queryFn: () => adminApi.occupancy(f, groupBy) });
}
export function useAdminRevenue(f: AdminFilters, groupBy: GroupBy) {
  return useQuery({ queryKey: ["admin", "revenue", f, groupBy], queryFn: () => adminApi.revenue(f, groupBy) });
}
export function useAdminCancellations(f: AdminFilters, page: number, pageSize: number) {
  return useQuery({
    queryKey: ["admin", "cancellations", f, page, pageSize],
    queryFn: () => adminApi.cancellations(f, page, pageSize),
    placeholderData: keepPreviousData,
  });
}
export function useAdminBookings(params: BookingListParams) {
  return useQuery({
    queryKey: ["admin", "bookings", params],
    queryFn: () => adminApi.bookings(params),
    placeholderData: keepPreviousData,
  });
}

// ---------- cancellation ----------
export function useCancellationPolicy() {
  return useQuery({
    queryKey: ["policy", "cancellation"],
    queryFn: () => policyApi.cancellation(),
    staleTime: 60 * 60_000,
  });
}

/** Refunds depend on the time left, so this is never served from a stale cache. */
export function useCancellationPreview(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["booking", id, "preview"],
    queryFn: () => bookingsApi.preview(id!),
    enabled: enabled && !!id,
    staleTime: 0,
    gcTime: 0,
  });
}
