import { ArrowLeft, CalendarPlus, CircleCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { toast } from "sonner";
import { useBooking, useCancelBooking, useCancellationPreview, useVenueMap } from "../api/queries";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Stepper from "../components/Stepper";
import StatusBadge from "../components/StatusBadge";
import { Alert } from "../components/ui/alert";
import { Button, buttonVariants } from "../components/ui/button";
import { Card, CardContent } from "../components/ui/card";
import { Label } from "../components/ui/label";
import { Skeleton } from "../components/ui/skeleton";
import { Textarea } from "../components/ui/textarea";
import { formatDateTime, formatMoney, formatSlotTime, shortId } from "../lib/format";
import { buildIcs, downloadIcs } from "../lib/ics";

export default function BookingDetailPage() {
  const { bookingId } = useParams();
  const location = useLocation();
  const justBooked = Boolean((location.state as { justBooked?: boolean } | null)?.justBooked);
  const booking = useBooking(bookingId);
  const venues = useVenueMap();
  const cancel = useCancelBooking();
  const [confirming, setConfirming] = useState(false);
  const [reason, setReason] = useState("");
  const preview = useCancellationPreview(bookingId, confirming);

  if (booking.isPending) {
    return (
      <div aria-busy="true" aria-label="Loading booking" className="mx-auto max-w-xl space-y-4">
        <Skeleton className="h-9 w-56" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (booking.error || !booking.data) {
    return (
      <section className="mx-auto max-w-xl">
        <ErrorMessage error={booking.error} />
        <Link className={buttonVariants({ variant: "outline" })} to="/bookings">Back to your bookings</Link>
      </section>
    );
  }

  const b = booking.data;
  const venue = venues.get(b.slot.venue_id);
  const pay = b.payment;
  const p = preview.data;
  const blocked = p ? !p.cancellable : false;

  function onCancel(e: FormEvent) {
    e.preventDefault();
    cancel.mutate(
      { id: b.id, reason: reason.trim() || undefined },
      {
        onSuccess: () => {
          setConfirming(false);
          toast.success("Booking cancelled");
        },
      },
    );
  }

  function addToCalendar() {
    const where = [venue?.name, venue?.address, venue?.city].filter(Boolean).join(", ");
    downloadIcs(
      `seatsync-${shortId(b.id)}.ics`,
      buildIcs({
        uid: b.id,
        title: `Seats at ${venue?.name ?? "SeatSync"}`,
        start: b.slot.start_time,
        end: b.slot.end_time,
        location: where || undefined,
        description: `${b.quantity} seat${b.quantity === 1 ? "" : "s"}. Booking ${shortId(b.id)}.`,
      }),
    );
  }

  return (
    <section className="mx-auto max-w-xl">
      {justBooked && b.status === "confirmed" ? <Stepper current={4} /> : null}
      <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "mb-4" })} to="/bookings">
        <ArrowLeft aria-hidden="true" />
        My bookings
      </Link>
      <PageHeader title="Booking details" />

      {justBooked && b.status === "confirmed" ? (
        <Alert variant="success" className="mb-4">
          <CircleCheck className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
          <div>
            <h2 className="font-semibold">You are booked</h2>
            <p>Your seats are confirmed. Add them to your calendar so you do not miss the slot.</p>
          </div>
        </Alert>
      ) : null}

      <Card>
        <CardContent className="grid gap-5 p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">{venue?.name ?? "Venue"}</h2>
              <p className="text-sm text-muted-foreground">{formatSlotTime(b.slot.start_time, b.slot.end_time, venue?.timezone)}</p>
            </div>
            <StatusBadge status={b.status} />
          </div>

          <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div><dt className="text-muted-foreground">Seats</dt><dd className="font-semibold">{b.quantity}</dd></div>
            <div><dt className="text-muted-foreground">Total</dt><dd className="font-semibold">{formatMoney(b.total_cents, b.slot.currency)}</dd></div>
            {pay ? <div><dt className="text-muted-foreground">Payment</dt><dd className="font-semibold">{pay.status}</dd></div> : null}
            {pay && pay.refunded_cents > 0
              ? <div><dt className="text-muted-foreground">Refunded</dt><dd className="font-semibold">{formatMoney(pay.refunded_cents, pay.currency)}</dd></div>
              : null}
          </dl>

          <div className="text-sm text-muted-foreground">
            <p>Booked {formatDateTime(b.created_at)}</p>
            {b.cancelled_at ? <p>Cancelled {formatDateTime(b.cancelled_at)}</p> : null}
          </div>

          {b.status === "confirmed" ? (
            <div className="flex flex-wrap gap-3">
              <Button type="button" variant="outline" onClick={addToCalendar}>
                <CalendarPlus aria-hidden="true" />
                Add to calendar
              </Button>
              {!confirming ? (
                <Button type="button" variant="destructive" onClick={() => setConfirming(true)}>Cancel booking</Button>
              ) : null}
            </div>
          ) : null}

          {b.status === "confirmed" && confirming ? (
            <form className="grid gap-3 rounded-lg border p-4" onSubmit={onCancel}>
              {preview.isPending ? <Skeleton className="h-10 w-full" /> : null}
              {p && p.cancellable ? (
                <p className="rounded-md bg-muted/60 p-3 text-sm">
                  {p.refund_cents > 0
                    ? `You will be refunded ${formatMoney(p.refund_cents, p.currency)} (${p.refund_percent}% of ${formatMoney(p.amount_cents, p.currency)}).`
                    : "No refund applies at this point, but the seats will be released."}
                </p>
              ) : null}
              {p && !p.cancellable ? (
                <Alert variant="warning">
                  <p>
                    {p.reason === "slot_started"
                      ? "This slot has already started, so the booking can no longer be cancelled."
                      : "This booking can no longer be cancelled."}
                  </p>
                </Alert>
              ) : null}
              <div className="grid gap-2">
                <Label htmlFor="cancel-reason">Reason (optional)</Label>
                <Textarea id="cancel-reason" value={reason} maxLength={200} rows={2} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="flex flex-wrap gap-3">
                <Button type="submit" variant="destructive" disabled={cancel.isPending || blocked}>
                  {cancel.isPending ? "Cancelling…" : "Confirm cancellation"}
                </Button>
                <Button type="button" variant="outline" onClick={() => setConfirming(false)}>Keep booking</Button>
              </div>
            </form>
          ) : null}
          <ErrorMessage error={cancel.error} />
        </CardContent>
      </Card>
    </section>
  );
}
