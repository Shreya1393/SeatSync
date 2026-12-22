import { useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { useCreateHold, useRooms, useSlot, useVenue } from "../api/queries";
import { useAuth } from "../auth/AuthContext";
import ErrorMessage from "../components/ErrorMessage";
import { formatMoney, formatSlotTime } from "../lib/format";

export default function SlotPage() {
  const { slotId } = useParams();
  const slot = useSlot(slotId);
  const venue = useVenue(slot.data?.venue_id);
  const rooms = useRooms(slot.data?.venue_id);
  const { status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [quantity, setQuantity] = useState(1);
  const createHold = useCreateHold();

  if (slot.isPending) return <p className="muted">Loading…</p>;
  if (slot.error || !slot.data) {
    return (
      <section>
        <ErrorMessage error={slot.error} />
        <p><Link to="/">Back to search</Link></p>
      </section>
    );
  }

  const s = slot.data;
  const room = rooms.data?.find((r) => r.id === s.room_id);
  const started = new Date(s.start_time).getTime() <= Date.now();
  const maxQty = Math.max(1, Math.min(10, s.available));
  const qty = Math.min(quantity, maxQty);

  function placeHold() {
    createHold.mutate(
      { slotId: s.id, quantity: qty },
      {
        onSuccess: (h) => navigate(`/checkout/${h.id}`),
        onError: (err) => {
          // The server tells us which hold we already own; resume it instead of failing.
          if (err instanceof ApiError && err.code === "already_held") {
            const id = (err.details as { hold_id?: string } | null)?.hold_id;
            if (id) navigate(`/checkout/${id}`);
          }
        },
      },
    );
  }

  let action: ReactNode;
  if (started) {
    action = <p className="muted">This slot has already started.</p>;
  } else if (status === "loading") {
    action = null;
  } else if (status !== "authenticated") {
    action = <Link className="button" to="/login" state={{ from: location }}>Log in to hold seats</Link>;
  } else if (s.available <= 0) {
    action = <button type="button" disabled>Sold out</button>;
  } else {
    action = (
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); placeHold(); }}>
        <label>Seats
          <input
            type="number" min={1} max={maxQty} value={qty}
            onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
          />
        </label>
        <button type="submit" disabled={createHold.isPending}>
          {createHold.isPending ? "Holding…" : "Hold seats"}
        </button>
      </form>
    );
  }

  return (
    <section>
      <p><Link to="/">← Back to search</Link></p>
      <h1>{venue.data?.name ?? "Slot"}</h1>
      <p className="muted">{room?.name ?? "Room"}{venue.data ? ` · ${venue.data.city}` : ""}</p>
      <div className="card detail">
        <p>{formatSlotTime(s.start_time, s.end_time, venue.data?.timezone)}</p>
        <p>{`${formatMoney(s.price_cents, s.currency)} per seat`}</p>
        <dl className="stats">
          <div><dt>Available now</dt><dd>{s.available}</dd></div>
          <div><dt>Held by others</dt><dd>{s.held}</dd></div>
          <div><dt>Booked</dt><dd>{`${s.booked_count} / ${s.capacity}`}</dd></div>
        </dl>
        {action}
        <ErrorMessage error={createHold.error} />
      </div>
    </section>
  );
}
