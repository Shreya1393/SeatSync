import { Link } from "react-router-dom";
import type { Booking, Venue } from "../api/types";
import { formatMoney, formatSlotTime, shortId } from "../lib/format";
import StatusBadge from "./StatusBadge";

interface Props {
  items: Booking[];
  venues: Map<string, Venue>;
  showUser?: boolean;
}

export default function BookingsTable({ items, venues, showUser = false }: Props) {
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Booking</th>
          {showUser ? <th>User</th> : null}
          <th>Venue and time</th>
          <th>Seats</th>
          <th>Total</th>
          <th>Status</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {items.map((b) => {
          const venue = venues.get(b.slot.venue_id);
          return (
            <tr key={b.id}>
              <td>{shortId(b.id)}</td>
              {showUser ? <td>{shortId(b.user_id)}</td> : null}
              <td>
                <strong>{venue?.name ?? "Venue"}</strong>
                <br />
                <span className="muted">{formatSlotTime(b.slot.start_time, b.slot.end_time, venue?.timezone)}</span>
              </td>
              <td>{b.quantity}</td>
              <td>{formatMoney(b.total_cents, b.slot.currency)}</td>
              <td><StatusBadge status={b.status} /></td>
              <td><Link to={`/bookings/${b.id}`}>Details</Link></td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
