import { apiFetch } from "./client";
import type { Page, Room, SlotDetail, SlotSearchItem, SlotSearchParams, Venue } from "./types";

export const catalogApi = {
  venue: (id: string) => apiFetch<Venue>(`/venues/${id}`),
  rooms: (venueId: string) => apiFetch<Room[]>(`/venues/${venueId}/rooms`),
  slot: (id: string) => apiFetch<SlotDetail>(`/slots/${id}`),
  venues: () => apiFetch<Page<Venue>>("/venues", { query: { limit: 100 } }),
  searchSlots: (p: SlotSearchParams, signal?: AbortSignal) =>
    apiFetch<Page<SlotSearchItem>>("/slots", {
      query: {
        venue_id: p.venueId,
        date: p.date,
        time_of_day: p.timeOfDay,
        min_capacity: p.minCapacity,
        limit: p.pageSize,
        offset: (p.page - 1) * p.pageSize,
      },
      signal,
    }),
};
