import { useSearchParams } from "react-router-dom";
import {
  useAdminCancellations, useAdminOccupancy, useAdminRevenue, useAdminSummary, useVenues,
} from "../../api/queries";
import type { AdminFilters, GroupBy } from "../../api/types";
import AdminNav from "../../components/AdminNav";
import ErrorMessage from "../../components/ErrorMessage";
import Pagination from "../../components/Pagination";
import { formatDateTime, formatMoney, formatPercent, shortId } from "../../lib/format";

const CURRENCY = "INR";
const PAGE_SIZE = 10;

export default function AdminDashboardPage() {
  const [params, setParams] = useSearchParams();
  const dateFrom = params.get("date_from") ?? "";
  const dateTo = params.get("date_to") ?? "";
  const venueId = params.get("venue_id") ?? "";
  const groupBy: GroupBy = params.get("group_by") === "day" ? "day" : "venue";
  const cPage = Math.max(1, Number(params.get("c_page") ?? "1") || 1);

  const filters: AdminFilters = {
    dateFrom: dateFrom || undefined, dateTo: dateTo || undefined, venueId: venueId || undefined,
  };
  const venues = useVenues();
  const summary = useAdminSummary(filters);
  const occupancy = useAdminOccupancy(filters, groupBy);
  const revenue = useAdminRevenue(filters, groupBy);
  const cancellations = useAdminCancellations(filters, cPage, PAGE_SIZE);

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v) merged.set(k, v);
      else merged.delete(k);
    }
    if (!("c_page" in next)) merged.delete("c_page");
    setParams(merged);
  }

  const s = summary.data;
  const c = cancellations.data;
  const error = summary.error ?? occupancy.error ?? revenue.error ?? cancellations.error;

  return (
    <section>
      <h1>Admin dashboard</h1>
      <AdminNav />
      <form className="filters" onSubmit={(e) => e.preventDefault()}>
        <label>From
          <input type="date" value={dateFrom} onChange={(e) => update({ date_from: e.target.value })} />
        </label>
        <label>To
          <input type="date" value={dateTo} onChange={(e) => update({ date_to: e.target.value })} />
        </label>
        <label>Venue
          <select value={venueId} onChange={(e) => update({ venue_id: e.target.value })}>
            <option value="">All venues</option>
            {venues.data?.items.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
        </label>
        <label>Group by
          <select value={groupBy} onChange={(e) => update({ group_by: e.target.value === "day" ? "day" : "" })}>
            <option value="venue">Venue</option>
            <option value="day">Day</option>
          </select>
        </label>
      </form>

      <ErrorMessage error={error} />
      {summary.isPending ? <p className="muted">Loading…</p> : null}

      {s ? (
        <>
          <p className="muted">{`Showing ${s.window.date_from} to ${s.window.date_to}`}</p>
          <div className="stat-grid">
            <div className="card stat">
              <h3>Occupancy</h3>
              <p className="big">{formatPercent(s.occupancy.occupancy_rate)}</p>
              <p className="muted">{`${s.occupancy.seats_booked} of ${s.occupancy.capacity} seats · ${s.occupancy.slots} slots`}</p>
            </div>
            <div className="card stat">
              <h3>Bookings</h3>
              <p className="big">{s.bookings.confirmed}</p>
              <p className="muted">{`${s.bookings.cancelled} cancelled · ${formatPercent(s.bookings.cancellation_rate)} rate`}</p>
            </div>
            <div className="card stat">
              <h3>Net revenue</h3>
              <p className="big">{formatMoney(s.revenue.net_cents, CURRENCY)}</p>
              <p className="muted">{`${formatMoney(s.revenue.gross_cents, CURRENCY)} gross · ${formatMoney(s.revenue.refunded_cents, CURRENCY)} refunded`}</p>
            </div>
          </div>
        </>
      ) : null}

      <h2>Occupancy</h2>
      {occupancy.data && occupancy.data.length === 0 ? <p className="muted">No data in this range.</p> : null}
      {occupancy.data && occupancy.data.length > 0 ? (
        <table className="table">
          <thead><tr><th>{groupBy === "day" ? "Day" : "Venue"}</th><th>Slots</th><th>Seats booked</th><th>Occupancy</th></tr></thead>
          <tbody>
            {occupancy.data.map((r) => (
              <tr key={r.key}>
                <td>{r.label}</td><td>{r.slots}</td>
                <td>{`${r.seats_booked} / ${r.capacity}`}</td><td>{formatPercent(r.occupancy_rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      <h2>Revenue</h2>
      {revenue.data && revenue.data.length === 0 ? <p className="muted">No data in this range.</p> : null}
      {revenue.data && revenue.data.length > 0 ? (
        <table className="table">
          <thead><tr><th>{groupBy === "day" ? "Day" : "Venue"}</th><th>Bookings</th><th>Gross</th><th>Refunded</th><th>Net</th></tr></thead>
          <tbody>
            {revenue.data.map((r) => (
              <tr key={r.key}>
                <td>{r.label}</td><td>{r.bookings}</td>
                <td>{formatMoney(r.gross_cents, CURRENCY)}</td>
                <td>{formatMoney(r.refunded_cents, CURRENCY)}</td>
                <td>{formatMoney(r.net_cents, CURRENCY)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      <h2>Cancellations</h2>
      {c ? (
        <>
          <p className="muted">
            {`Total ${c.total} · Refunded ${formatMoney(c.refunded_cents, CURRENCY)} · By users ${c.cancelled_by_user} · By admins ${c.cancelled_by_admin}`}
          </p>
          {c.items.length > 0 ? (
            <table className="table">
              <thead><tr><th>Booking</th><th>Slot start</th><th>Seats</th><th>Paid</th><th>Refunded</th><th>Cancelled</th><th>By</th></tr></thead>
              <tbody>
                {c.items.map((i) => (
                  <tr key={i.booking_id}>
                    <td>{shortId(i.booking_id)}</td>
                    <td>{formatDateTime(i.slot_start)}</td>
                    <td>{i.quantity}</td>
                    <td>{formatMoney(i.amount_cents, CURRENCY)}</td>
                    <td>{formatMoney(i.refunded_cents, CURRENCY)}</td>
                    <td>{formatDateTime(i.cancelled_at)}</td>
                    <td>{i.cancelled_by_role ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p className="muted">No cancellations in this range.</p>}
          {c.total > 0 ? (
            <Pagination page={cPage} pageSize={PAGE_SIZE} total={c.total}
                        onChange={(p) => update({ c_page: p === 1 ? "" : String(p) })} />
          ) : null}
        </>
      ) : null}
    </section>
  );
}
