import { SearchX, Clock, MapPin, RotateCcw, Users } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { useSlotSearch, useVenues } from "../api/queries";
import type { SlotSearchItem } from "../api/types";
import DateStrip from "../components/DateStrip";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import TimeChips, { parseTimeOfDay } from "../components/TimeChips";
import { Badge } from "../components/ui/badge";
import { Button, buttonVariants } from "../components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "../components/ui/card";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Select } from "../components/ui/select";
import { Skeleton } from "../components/ui/skeleton";
import { formatDuration, formatMoney, formatSlotTime } from "../lib/format";
import { cn } from "../lib/utils";

const PAGE_SIZE = 12;

function SlotCard({ slot }: { slot: SlotSearchItem }) {
  const booked = slot.capacity - slot.seats_left;
  const almostFull = slot.seats_left <= 2;
  return (
    <Card className="flex flex-col transition-shadow hover:shadow-md">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle>{slot.venue.name}</CardTitle>
          {almostFull ? <Badge variant="warning">Almost full</Badge> : null}
        </div>
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <MapPin className="size-4 shrink-0" aria-hidden="true" />
          <span>{slot.room.name} · {slot.venue.city}</span>
        </p>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-3">
        <p className="flex items-center gap-1.5 text-sm">
          <Clock className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          <span>{formatSlotTime(slot.start_time, slot.end_time, slot.venue.timezone)}</span>
          <span className="text-muted-foreground">{`· ${formatDuration(slot.start_time, slot.end_time)}`}</span>
        </p>
        <div>
          <p className="mb-1.5 flex items-center gap-1.5 text-sm">
            <Users className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
            <strong className="font-semibold">{`${slot.seats_left} seat${slot.seats_left === 1 ? "" : "s"} left`}</strong>
          </p>
          <div
            role="progressbar"
            aria-label="Seats booked"
            aria-valuemin={0}
            aria-valuemax={slot.capacity}
            aria-valuenow={booked}
            className="h-1.5 overflow-hidden rounded-full bg-muted"
          >
            <div
              className={cn("h-full rounded-full", almostFull ? "bg-warning" : "bg-primary")}
              style={{ width: `${Math.round((booked / slot.capacity) * 100)}%` }}
            />
          </div>
        </div>
      </CardContent>
      <CardFooter className="justify-between">
        <span className="text-lg font-semibold">{formatMoney(slot.price_cents, slot.currency)}</span>
        <Link className={buttonVariants({ size: "sm" })} to={`/slots/${slot.slot_id}`}>View seats</Link>
      </CardFooter>
    </Card>
  );
}

function SlotSkeletons() {
  return (
    <div aria-busy="true" aria-label="Loading slots" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: 6 }, (_, i) => (
        <Card key={i} className="p-5">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="mt-3 h-4 w-1/2" />
          <Skeleton className="mt-6 h-4 w-3/4" />
          <Skeleton className="mt-4 h-1.5 w-full" />
          <div className="mt-6 flex items-center justify-between">
            <Skeleton className="h-6 w-16" />
            <Skeleton className="h-9 w-24" />
          </div>
        </Card>
      ))}
    </div>
  );
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const venueId = params.get("venue_id") ?? "";
  const date = params.get("date") ?? "";
  const timeOfDay = parseTimeOfDay(params.get("time_of_day"));
  const minCapacity = Number(params.get("min_capacity") ?? "1") || 1;
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const hasFilters = Boolean(venueId || date || timeOfDay || minCapacity > 1);

  const venues = useVenues();
  const search = useSlotSearch({
    venueId: venueId || undefined,
    date: date || undefined,
    timeOfDay: timeOfDay || undefined,
    minCapacity,
    page,
    pageSize: PAGE_SIZE,
  });

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [key, value] of Object.entries(next)) {
      if (value) merged.set(key, value);
      else merged.delete(key);
    }
    if (!("page" in next)) merged.delete("page"); // changing a filter resets paging
    setParams(merged);
  }

  const clearFilters = () => setParams(new URLSearchParams());
  const data = search.data;

  return (
    <section>
      <div className="mb-8 rounded-2xl border bg-gradient-to-br from-primary/10 via-background to-background p-6 sm:p-10">
        <PageHeader
          title="Find a seat"
          description="Browse rooms and reserve seats in real time. Your seats are held while you check out."
        />
        <form
          className="grid gap-4 rounded-xl border bg-card p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-[2fr_1.2fr_1fr_auto]"
          onSubmit={(e) => e.preventDefault()}
        >
          <div className="grid gap-2">
            <Label htmlFor="filter-venue">Venue</Label>
            <Select id="filter-venue" value={venueId} onChange={(e) => update({ venue_id: e.target.value })}>
              <option value="">All venues</option>
              {venues.data?.items.map((v) => (
                <option key={v.id} value={v.id}>{v.name} ({v.city})</option>
              ))}
            </Select>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="filter-date">Date</Label>
            <Input id="filter-date" type="date" value={date} onChange={(e) => update({ date: e.target.value })} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="filter-seats">Minimum seats</Label>
            <Input
              id="filter-seats" type="number" min={1} max={1000} value={minCapacity}
              onChange={(e) => update({ min_capacity: e.target.value === "1" ? "" : e.target.value })}
            />
          </div>
          <div className="flex items-end">
            <Button type="button" variant="outline" aria-label="Reset filters" disabled={!hasFilters} onClick={clearFilters}>
              <RotateCcw aria-hidden="true" />
              Reset
            </Button>
          </div>
        </form>
        <div className="mt-4 grid gap-3">
          <DateStrip value={date} onChange={(d) => update({ date: d })} />
          <TimeChips value={timeOfDay} onChange={(t) => update({ time_of_day: t })} />
        </div>
      </div>

      <ErrorMessage error={search.error} />
      {search.isPending ? <SlotSkeletons /> : null}

      {data ? (
        <p className="mb-4 text-sm text-muted-foreground" aria-live="polite">
          {`${data.total} slot${data.total === 1 ? "" : "s"} found`}
        </p>
      ) : null}

      {data && data.items.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No slots match your filters"
          description="Try another date, a different venue, or fewer seats."
          action={hasFilters ? <Button type="button" variant="outline" onClick={clearFilters}>Clear filters</Button> : undefined}
        />
      ) : null}

      <div
        aria-label="Search results"
        aria-busy={search.isPlaceholderData}
        className={cn("grid gap-4 transition-opacity sm:grid-cols-2 lg:grid-cols-3", search.isPlaceholderData && "opacity-60")}
      >
        {data?.items.map((slot) => <SlotCard key={slot.slot_id} slot={slot} />)}
      </div>

      {data && data.total > 0 ? (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total}
                    onChange={(p) => update({ page: p === 1 ? "" : String(p) })} />
      ) : null}
    </section>
  );
}
