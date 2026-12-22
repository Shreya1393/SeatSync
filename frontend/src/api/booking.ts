import { apiFetch } from "./client";
import type { Booking, BookingStatus, BookingWhen, CancellationPolicy, CancellationPreview, Hold, Page } from "./types";

export const holdsApi = {
  create: (slotId: string, quantity: number) =>
    apiFetch<Hold>("/holds", { method: "POST", auth: true, body: { slot_id: slotId, quantity } }),
  get: (id: string) => apiFetch<Hold>(`/holds/${id}`, { auth: true }),
  release: (id: string) => apiFetch<void>(`/holds/${id}`, { method: "DELETE", auth: true }),
};

export interface BookingListParams {
  status?: BookingStatus;
  when?: BookingWhen;
  page: number;
  pageSize: number;
}

export const bookingsApi = {
  confirm: (holdId: string, idempotencyKey: string) =>
    apiFetch<Booking>("/bookings", {
      method: "POST",
      auth: true,
      body: { hold_id: holdId },
      headers: { "Idempotency-Key": idempotencyKey },
    }),
  list: (p: BookingListParams) =>
    apiFetch<Page<Booking>>("/bookings", {
      auth: true,
      query: { status: p.status, when: p.when, limit: p.pageSize, offset: (p.page - 1) * p.pageSize },
    }),
  get: (id: string) => apiFetch<Booking>(`/bookings/${id}`, { auth: true }),
  preview: (id: string) => apiFetch<CancellationPreview>(`/bookings/${id}/cancellation-preview`, { auth: true }),
  cancel: (id: string, reason?: string) =>
    apiFetch<Booking>(`/bookings/${id}/cancel`, {
      method: "POST",
      auth: true,
      body: reason ? { reason } : {},
    }),
};

export const policyApi = {
  cancellation: () => apiFetch<CancellationPolicy>("/policies/cancellation"),
};
