import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useBooking, useCancelBooking, useVenueMap } from "../api/queries";
import ErrorMessage from "../components/ErrorMessage";
import StatusBadge from "../components/StatusBadge";
import { formatDateTime, formatMoney, formatSlotTime } from "../lib/format";

export default function BookingDetailPage() {
  const { bookingId } = useParams();
  const booking = useBooking(bookingId);
  const venues = useVenueMap();
  const cancel = useCancelBooking();
  const [confirming, setConfirming] = useState(false);
  const [reason, setReason] = useState("");

  if (booking.isPending) return <p className="muted">Loading…</p>;
  if (booking.error || !booking.data) {
    return (
      <section>
        <ErrorMessage error={booking.error} />
        <p><Link to="/bookings">Back to your bookings</Link></p>
      </section>
    );
  }

  const b = booking.data;
  const venue = venues.get(b.slot.venue_id);
  const pay = b.payment;

  function onCancel(e: FormEvent) {
    e.preventDefault();
    cancel.mutate({ id: b.id, reason: reason.trim() || undefined }, { onSuccess: () => setConfirming(false) });
  }

  return (
    <section className="narrow">
      <p><Link to="/bookings">← My bookings</Link></p>
      <h1>Booking details</h1>
      <div className="card detail">
        <p><StatusBadge status={b.status} /></p>
        <h3>{venue?.name ?? "Venue"}</h3>
        <p>{formatSlotTime(b.slot.start_time, b.slot.end_time, venue?.timezone)}</p>
        <dl className="stats">
          <div><dt>Seats</dt><dd>{b.quantity}</dd></div>
          <div><dt>Total</dt><dd>{formatMoney(b.total_cents, b.slot.currency)}</dd></div>
          {pay ? <div><dt>Payment</dt><dd>{pay.status}</dd></div> : null}
          {pay && pay.refunded_cents > 0
            ? <div><dt>Refunded</dt><dd>{formatMoney(pay.refunded_cents, pay.currency)}</dd></div>
            : null}
        </dl>
        <p className="muted">Booked {formatDateTime(b.created_at)}</p>
        {b.cancelled_at ? <p className="muted">Cancelled {formatDateTime(b.cancelled_at)}</p> : null}

        {b.status === "confirmed" && !confirming ? (
          <button type="button" className="danger" onClick={() => setConfirming(true)}>Cancel booking</button>
        ) : null}
        {b.status === "confirmed" && confirming ? (
          <form onSubmit={onCancel}>
            <label>Reason (optional)
              <textarea value={reason} maxLength={200} rows={2} onChange={(e) => setReason(e.target.value)} />
            </label>
            <div className="actions">
              <button type="submit" className="danger" disabled={cancel.isPending}>
                {cancel.isPending ? "Cancelling…" : "Confirm cancellation"}
              </button>
              <button type="button" className="secondary" onClick={() => setConfirming(false)}>Keep booking</button>
            </div>
          </form>
        ) : null}
        <ErrorMessage error={cancel.error} />
      </div>
    </section>
  );
}
