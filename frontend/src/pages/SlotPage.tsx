import { ArrowLeft, Clock, MapPin } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "../api/client";
import { useCreateHold, useRooms, useSlot, useVenue } from "../api/queries";
import { useAuth } from "../auth/AuthContext";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Stepper from "../components/Stepper";
import { Button, buttonVariants } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Skeleton } from "../components/ui/skeleton";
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

  if (slot.isPending) {
    return (
      <div aria-busy="true" aria-label="Loading slot" className="space-y-4">
        <Skeleton className="h-9 w-64" />
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-56 w-full" />
      </div>
    );
  }
  if (slot.error || !slot.data) {
    return (
      <section>
        <ErrorMessage error={slot.error} />
        <Link className={buttonVariants({ variant: "outline" })} to="/">Back to search</Link>
      </section>
    );
  }

  const s = slot.data;
  const room = rooms.data?.find((r) => r.id === s.room_id);
  const started = new Date(s.start_time).getTime() <= Date.now();
  const maxQty = Math.max(1, Math.min(10, s.available));
  const qty = Math.min(quantity, maxQty);
  const taken = Math.min(s.capacity, s.booked_count + s.held);

  function placeHold() {
    createHold.mutate(
      { slotId: s.id, quantity: qty },
      {
        onSuccess: (h) => {
          toast.success("Seats held", { description: "Complete checkout before the timer runs out." });
          navigate(`/checkout/${h.id}`);
        },
        onError: (err) => {
          // The server tells us which hold we already own; resume it instead of failing.
          if (err instanceof ApiError && err.code === "already_held") {
            const id = (err.details as { hold_id?: string } | null)?.hold_id;
            if (id) {
              toast.info("You already hold seats here", { description: "Resuming your checkout." });
              navigate(`/checkout/${id}`);
            }
          }
        },
      },
    );
  }

  let action: ReactNode;
  if (started) {
    action = <p className="text-sm text-muted-foreground">This slot has already started.</p>;
  } else if (status === "loading") {
    action = null;
  } else if (status !== "authenticated") {
    action = (
      <Link className={buttonVariants({ size: "lg", className: "w-full" })} to="/login" state={{ from: location }}>
        Log in to hold seats
      </Link>
    );
  } else if (s.available <= 0) {
    action = <Button type="button" size="lg" className="w-full" disabled>Sold out</Button>;
  } else {
    action = (
      <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); placeHold(); }}>
        <div className="grid gap-2">
          <Label htmlFor="hold-seats">Seats</Label>
          <Input
            id="hold-seats" type="number" min={1} max={maxQty} value={qty}
            onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
          />
        </div>
        <Button type="submit" size="lg" disabled={createHold.isPending}>
          {createHold.isPending ? "Holding…" : "Hold seats"}
        </Button>
      </form>
    );
  }

  return (
    <section>
      <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "mb-4" })} to="/">
        <ArrowLeft aria-hidden="true" />
        Back to search
      </Link>
      <Stepper current={0} />
      <PageHeader title={venue.data?.name ?? "Slot"} />
      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Slot details</CardTitle>
            <CardDescription className="flex items-center gap-1.5">
              <MapPin className="size-4" aria-hidden="true" />
              <span>{room?.name ?? "Room"}{venue.data ? ` · ${venue.data.city}` : ""}</span>
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-5">
            <p className="flex items-center gap-2">
              <Clock className="size-4 text-muted-foreground" aria-hidden="true" />
              <span>{formatSlotTime(s.start_time, s.end_time, venue.data?.timezone)}</span>
            </p>
            <div>
              <div
                role="progressbar"
                aria-label="Seats taken"
                aria-valuemin={0}
                aria-valuemax={s.capacity}
                aria-valuenow={taken}
                className="h-2 overflow-hidden rounded-full bg-muted"
              >
                <div className="h-full rounded-full bg-primary" style={{ width: `${Math.round((taken / s.capacity) * 100)}%` }} />
              </div>
              <dl className="mt-4 grid grid-cols-3 gap-4">
                <div><dt className="text-xs text-muted-foreground">Available now</dt><dd className="text-xl font-semibold">{s.available}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Held by others</dt><dd className="text-xl font-semibold">{s.held}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Booked</dt><dd className="text-xl font-semibold">{`${s.booked_count} / ${s.capacity}`}</dd></div>
              </dl>
            </div>
          </CardContent>
        </Card>

        <Card className="h-fit lg:sticky lg:top-24">
          <CardHeader>
            <CardTitle>Reserve</CardTitle>
            <CardDescription>{`${formatMoney(s.price_cents, s.currency)} per seat`}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3">
            {action}
            <ErrorMessage error={createHold.error} />
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
