import { useSearchParams } from "react-router-dom";
import { useBookings, useVenueMap } from "../api/queries";
import type { BookingStatus } from "../api/types";
import BookingsTable from "../components/BookingsTable";
import ErrorMessage from "../components/ErrorMessage";
import Pagination from "../components/Pagination";

const PAGE_SIZE = 10;

export function parseStatus(raw: string | null): BookingStatus | undefined {
  return raw === "confirmed" || raw === "cancelled" ? raw : undefined;
}

export default function BookingsPage() {
  const [params, setParams] = useSearchParams();
  const status = parseStatus(params.get("status"));
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const list = useBookings({ status, page, pageSize: PAGE_SIZE });
  const venues = useVenueMap();

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v) merged.set(k, v);
      else merged.delete(k);
    }
    if (!("page" in next)) merged.delete("page");
    setParams(merged);
  }

  const data = list.data;
  return (
    <section>
      <h1>My bookings</h1>
      <form className="filters" onSubmit={(e) => e.preventDefault()}>
        <label>Status
          <select value={status ?? ""} onChange={(e) => update({ status: e.target.value })}>
            <option value="">All</option>
            <option value="confirmed">Confirmed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </label>
      </form>
      <ErrorMessage error={list.error} />
      {list.isPending ? <p className="muted">Loading…</p> : null}
      {data && data.items.length === 0 ? <p className="muted">No bookings found.</p> : null}
      {data && data.items.length > 0 ? <BookingsTable items={data.items} venues={venues} /> : null}
      {data && data.total > 0 ? (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total}
                    onChange={(p) => update({ page: p === 1 ? "" : String(p) })} />
      ) : null}
    </section>
  );
}
