import { Link } from "react-router-dom";
import type { Booking, Venue } from "../api/types";
import { formatMoney, formatSlotTime, shortId } from "../lib/format";
import StatusBadge from "./StatusBadge";
import { buttonVariants } from "./ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./ui/table";

interface Props {
  items: Booking[];
  venues: Map<string, Venue>;
  showUser?: boolean;
}

export default function BookingsTable({ items, venues, showUser = false }: Props) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Booking</TableHead>
          {showUser ? <TableHead>User</TableHead> : null}
          <TableHead>Venue and time</TableHead>
          <TableHead>Seats</TableHead>
          <TableHead>Total</TableHead>
          <TableHead>Status</TableHead>
          <TableHead />
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((b) => {
          const venue = venues.get(b.slot.venue_id);
          return (
            <TableRow key={b.id}>
              <TableCell className="font-mono text-xs">{shortId(b.id)}</TableCell>
              {showUser ? <TableCell className="font-mono text-xs">{shortId(b.user_id)}</TableCell> : null}
              <TableCell>
                <strong className="font-medium">{venue?.name ?? "Venue"}</strong>
                <br />
                <span className="text-muted-foreground">{formatSlotTime(b.slot.start_time, b.slot.end_time, venue?.timezone)}</span>
              </TableCell>
              <TableCell>{b.quantity}</TableCell>
              <TableCell>{formatMoney(b.total_cents, b.slot.currency)}</TableCell>
              <TableCell><StatusBadge status={b.status} /></TableCell>
              <TableCell>
                <Link className={buttonVariants({ variant: "link", size: "sm" })} to={`/bookings/${b.id}`}>Details</Link>
              </TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}
