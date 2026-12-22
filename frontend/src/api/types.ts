export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown; request_id: string | null };
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "user" | "admin";
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Venue {
  id: string;
  name: string;
  address: string | null;
  city: string;
  timezone: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface SlotSearchItem {
  slot_id: string;
  venue: { id: string; name: string; city: string; timezone: string };
  room: { id: string; name: string };
  start_time: string;
  end_time: string;
  capacity: number;
  seats_left: number;
  price_cents: number;
  currency: string;
}

export type TimeOfDay = "morning" | "afternoon" | "evening";

export interface SlotSearchParams {
  venueId?: string;
  date?: string;
  timeOfDay?: TimeOfDay;
  minCapacity?: number;
  page: number;
  pageSize: number;
}

export type BookingStatus = "confirmed" | "cancelled";
export type GroupBy = "venue" | "day";

export interface Room {
  id: string;
  venue_id: string;
  name: string;
}

export interface SlotDetail {
  id: string;
  venue_id: string;
  room_id: string;
  start_time: string;
  end_time: string;
  capacity: number;
  booked_count: number;
  price_cents: number;
  currency: string;
  created_at: string;
  held: number;
  available: number;
}

export interface Hold {
  id: string;
  slot_id: string;
  quantity: number;
  status: string;
  expires_at: string;
}

export interface PaymentSummary {
  id: string;
  status: string;
  amount_cents: number;
  refunded_cents: number;
  currency: string;
  provider_ref: string | null;
}

export interface Booking {
  id: string;
  user_id: string;
  slot_id: string;
  hold_id: string | null;
  quantity: number;
  status: BookingStatus;
  total_cents: number;
  created_at: string;
  cancelled_at: string | null;
  slot: {
    id: string;
    venue_id: string;
    room_id: string;
    start_time: string;
    end_time: string;
    price_cents: number;
    currency: string;
  };
  payment: PaymentSummary | null;
}

export interface AdminFilters {
  dateFrom?: string;
  dateTo?: string;
  venueId?: string;
}

export interface DashboardSummary {
  window: { date_from: string; date_to: string };
  occupancy: { slots: number; capacity: number; seats_booked: number; occupancy_rate: number };
  bookings: { confirmed: number; cancelled: number; cancellation_rate: number };
  revenue: { gross_cents: number; refunded_cents: number; net_cents: number };
}

export interface OccupancyRow {
  key: string;
  label: string;
  slots: number;
  capacity: number;
  seats_booked: number;
  occupancy_rate: number;
}

export interface RevenueRow {
  key: string;
  label: string;
  bookings: number;
  gross_cents: number;
  refunded_cents: number;
  net_cents: number;
}

export interface CancellationItem {
  booking_id: string;
  user_id: string;
  slot_id: string;
  venue_id: string;
  slot_start: string;
  quantity: number;
  amount_cents: number;
  refunded_cents: number;
  cancelled_at: string;
  cancelled_by: string | null;
  cancelled_by_role: string | null;
}

export interface CancellationReport {
  total: number;
  refunded_cents: number;
  cancelled_by_user: number;
  cancelled_by_admin: number;
  items: CancellationItem[];
  limit: number;
  offset: number;
}

export type BookingWhen = "upcoming" | "past";

export interface PolicyTier {
  min_hours_before: number;
  refund_percent: number;
}

export interface CancellationPolicy {
  tiers: PolicyTier[];
  admin_refund_percent: number;
}

export interface CancellationPreview {
  booking_id: string;
  cancellable: boolean;
  reason: string;
  refund_percent: number;
  refund_cents: number;
  amount_cents: number;
  currency: string;
}
