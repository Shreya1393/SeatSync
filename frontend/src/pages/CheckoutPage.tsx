import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { useConfirmBooking, useHold, useReleaseHold, useSlot, useVenueMap } from "../api/queries";
import ErrorMessage from "../components/ErrorMessage";
import { formatCountdown, useCountdown } from "../lib/countdown";
import { formatMoney, formatSlotTime } from "../lib/format";
import { clearIdempotencyKey, getIdempotencyKey } from "../lib/idempotency";

export default function CheckoutPage() {
  const { holdId } = useParams();
  const navigate = useNavigate();
  const hold = useHold(holdId);
  const slot = useSlot(hold.data?.slot_id);
  const venues = useVenueMap();
  const confirm = useConfirmBooking();
  const release = useReleaseHold();
  const remaining = useCountdown(hold.data?.expires_at);

  if (hold.isPending) return <p className="muted">Loading…</p>;
  if (hold.error || !hold.data) {
    return (
      <section>
        <ErrorMessage error={hold.error} />
        <p><Link to="/">Back to search</Link></p>
      </section>
    );
  }

  const h = hold.data;
  const s = slot.data;
  const venue = s ? venues.get(s.venue_id) : undefined;
  const live = h.status === "active" && remaining > 0;
  const total = s ? s.price_cents * h.quantity : null;
  const paymentFailed = confirm.error instanceof ApiError && confirm.error.code === "payment_failed";

  function pay() {
    if (!holdId) return;
    // Same key on every retry for this hold: a double-click or timeout retry cannot charge twice.
    confirm.mutate(
      { holdId, key: getIdempotencyKey(holdId) },
      {
        onSuccess: (booking) => {
          clearIdempotencyKey(holdId);
          navigate(`/bookings/${booking.id}`, { replace: true });
        },
      },
    );
  }

  function releaseSeats() {
    if (!holdId) return;
    release.mutate(holdId, { onSuccess: () => navigate(`/slots/${h.slot_id}`, { replace: true }) });
  }

  return (
    <section className="narrow">
      <h1>Checkout</h1>
      <div className="card detail">
        <h3>{venue?.name ?? "Your seats"}</h3>
        {s ? <p>{formatSlotTime(s.start_time, s.end_time, venue?.timezone)}</p> : null}
        <p>{`${h.quantity} seat${h.quantity === 1 ? "" : "s"}`}</p>

        {live ? (
          <p className={remaining < 60 ? "countdown warn" : "countdown"} aria-live="polite">
            Seats held for <strong>{formatCountdown(remaining)}</strong>
          </p>
        ) : (
          <div className="error" role="status">
            <strong>
              {h.status === "converted"
                ? "This hold has already been booked."
                : h.status === "active" || h.status === "expired"
                  ? "Your hold has expired."
                  : `This hold is ${h.status}.`}
            </strong>
            {h.status === "converted"
              ? <Link to="/bookings">See your bookings</Link>
              : <Link to={`/slots/${h.slot_id}`}>Choose seats again</Link>}
          </div>
        )}

        {live ? (
          <>
            <p className="muted">Payments are simulated. No real money moves.</p>
            <div className="actions">
              <button type="button" onClick={pay} disabled={confirm.isPending}>
                {confirm.isPending ? "Confirming…" : total !== null && s ? `Pay ${formatMoney(total, s.currency)}` : "Pay"}
              </button>
              <button type="button" className="secondary" onClick={releaseSeats} disabled={release.isPending}>
                Release seats
              </button>
            </div>
          </>
        ) : null}

        <ErrorMessage error={confirm.error ?? release.error} />
        {paymentFailed ? (
          <p className="muted">
            Your seats are still held. Retrying is safe: the same request key is reused, so you cannot be charged twice.
          </p>
        ) : null}
      </div>
    </section>
  );
}
