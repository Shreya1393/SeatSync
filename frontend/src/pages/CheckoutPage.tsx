import { Timer, TriangleAlert } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "../api/client";
import { useConfirmBooking, useHold, useReleaseHold, useSlot, useVenueMap } from "../api/queries";
import CancellationPolicyCard from "../components/CancellationPolicyCard";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Stepper from "../components/Stepper";
import { Alert } from "../components/ui/alert";
import { Button, buttonVariants } from "../components/ui/button";
import { Card, CardContent } from "../components/ui/card";
import { Skeleton } from "../components/ui/skeleton";
import { formatCountdown, useCountdown } from "../lib/countdown";
import { formatMoney, formatSlotTime } from "../lib/format";
import { clearIdempotencyKey, getIdempotencyKey } from "../lib/idempotency";
import { cn } from "../lib/utils";

export default function CheckoutPage() {
  const { holdId } = useParams();
  const navigate = useNavigate();
  const hold = useHold(holdId);
  const slot = useSlot(hold.data?.slot_id);
  const venues = useVenueMap();
  const confirm = useConfirmBooking();
  const release = useReleaseHold();
  const remaining = useCountdown(hold.data?.expires_at);

  if (hold.isPending) {
    return (
      <div aria-busy="true" aria-label="Loading checkout" className="mx-auto max-w-xl space-y-4">
        <Skeleton className="h-9 w-48" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (hold.error || !hold.data) {
    return (
      <section className="mx-auto max-w-xl">
        <ErrorMessage error={hold.error} />
        <Link className={buttonVariants({ variant: "outline" })} to="/">Back to search</Link>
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
          toast.success("Booking confirmed");
          navigate(`/bookings/${booking.id}`, { replace: true, state: { justBooked: true } });
        },
      },
    );
  }

  function releaseSeats() {
    if (!holdId) return;
    release.mutate(holdId, {
      onSuccess: () => {
        toast("Seats released");
        navigate(`/slots/${h.slot_id}`, { replace: true });
      },
    });
  }

  return (
    <section className="mx-auto max-w-xl">
      <Stepper current={live ? 2 : 1} />
      <PageHeader title="Checkout" description="Confirm before the timer runs out to keep your seats." />
      <Card>
        <CardContent className="grid gap-5 p-6">
          <div>
            <h2 className="text-lg font-semibold">{venue?.name ?? "Your seats"}</h2>
            {s ? <p className="text-sm text-muted-foreground">{formatSlotTime(s.start_time, s.end_time, venue?.timezone)}</p> : null}
          </div>

          <dl className="grid gap-2 text-sm">
            <div className="flex justify-between"><dt className="text-muted-foreground">Seats</dt><dd>{h.quantity}</dd></div>
            {s ? (
              <div className="flex justify-between">
                <dt className="text-muted-foreground">Price per seat</dt>
                <dd>{formatMoney(s.price_cents, s.currency)}</dd>
              </div>
            ) : null}
            {s && total !== null ? (
              <div className="flex justify-between border-t pt-2 text-base font-semibold">
                <dt>Total</dt>
                <dd>{formatMoney(total, s.currency)}</dd>
              </div>
            ) : null}
          </dl>

          {live ? (
            <div
              className={cn(
                "flex items-center gap-3 rounded-lg border p-4",
                remaining < 60 ? "border-destructive/40 bg-destructive/10 text-destructive" : "bg-muted/50",
              )}
            >
              <Timer className="size-5 shrink-0" aria-hidden="true" />
              <p aria-live="polite">
                Seats held for <strong className="font-mono text-lg">{formatCountdown(remaining)}</strong>
              </p>
            </div>
          ) : (
            <Alert variant="warning" role="status">
              <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <div className="flex flex-col gap-2">
                <strong>
                  {h.status === "converted"
                    ? "This hold has already been booked."
                    : h.status === "active" || h.status === "expired"
                      ? "Your hold has expired."
                      : `This hold is ${h.status}.`}
                </strong>
                {h.status === "converted"
                  ? <Link className={buttonVariants({ variant: "outline", size: "sm" })} to="/bookings">See your bookings</Link>
                  : <Link className={buttonVariants({ variant: "outline", size: "sm" })} to={`/slots/${h.slot_id}`}>Choose seats again</Link>}
              </div>
            </Alert>
          )}

          {live ? <CancellationPolicyCard /> : null}

          {live ? (
            <>
              <p className="text-xs text-muted-foreground">Payments are simulated. No real money moves.</p>
              <div className="flex flex-wrap gap-3">
                <Button type="button" size="lg" onClick={pay} disabled={confirm.isPending}>
                  {confirm.isPending ? "Confirming…" : total !== null && s ? `Pay ${formatMoney(total, s.currency)}` : "Pay"}
                </Button>
                <Button type="button" size="lg" variant="outline" onClick={releaseSeats} disabled={release.isPending}>
                  Release seats
                </Button>
              </div>
            </>
          ) : null}

          <ErrorMessage error={confirm.error ?? release.error} />
          {paymentFailed ? (
            <p className="text-sm text-muted-foreground">
              Your seats are still held. Retrying is safe: the same request key is reused, so you cannot be charged twice.
            </p>
          ) : null}
        </CardContent>
      </Card>
    </section>
  );
}
