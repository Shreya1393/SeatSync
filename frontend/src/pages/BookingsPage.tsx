import { Ticket } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { useBookings, useVenueMap } from "../api/queries";
import type { BookingStatus, BookingWhen } from "../api/types";
import BookingsTable from "../components/BookingsTable";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import { buttonVariants } from "../components/ui/button";
import { Skeleton } from "../components/ui/skeleton";
import { Tabs } from "../components/ui/tabs";

const PAGE_SIZE = 10;

export function parseStatus(raw: string | null): BookingStatus | undefined {
  return raw === "confirmed" || raw === "cancelled" ? raw : undefined;
}

type View = "upcoming" | "past" | "cancelled" | "all";

const TABS = [
  { value: "upcoming", label: "Upcoming" },
  { value: "past", label: "Past" },
  { value: "cancelled", label: "Cancelled" },
  { value: "all", label: "All" },
];

const EMPTY: Record<View, string> = {
  upcoming: "Nothing coming up. Find a slot and it will show here.",
  past: "Bookings whose slot has already started appear here.",
  cancelled: "Bookings you cancel appear here.",
  all: "When you book a seat it will show up here.",
};

function parseView(raw: string | null): View {
  return raw === "past" || raw === "cancelled" || raw === "all" ? raw : "upcoming";
}

export default function BookingsPage() {
  const [params, setParams] = useSearchParams();
  const view = parseView(params.get("view"));
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const when: BookingWhen | undefined = view === "upcoming" || view === "past" ? view : undefined;
  const list = useBookings({
    status: view === "cancelled" ? "cancelled" : undefined,
    when,
    page,
    pageSize: PAGE_SIZE,
  });
  const venues = useVenueMap();

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v) merged.set(k, v);
      else merged.delete(k);
    }
    if (!("page" in next)) merged.delete("page");
    setParams(merged);
  }

  const data = list.data;
  return (
    <section>
      <PageHeader title="My bookings" description="Everything you have booked, with its payment and refund status." />
      <div className="mb-6">
        <Tabs
          label="Booking filter"
          tabs={TABS}
          value={view}
          onChange={(v) => update({ view: v === "upcoming" ? "" : v })}
        />
      </div>
      <ErrorMessage error={list.error} />
      {list.isPending ? (
        <div aria-busy="true" aria-label="Loading bookings" className="space-y-2">
          {Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}
        </div>
      ) : null}
      {data && data.items.length === 0 ? (
        <EmptyState
          icon={Ticket}
          title="No bookings found."
          description={EMPTY[view]}
          action={<Link className={buttonVariants({ variant: "outline" })} to="/">Find a seat</Link>}
        />
      ) : null}
      {data && data.items.length > 0 ? <BookingsTable items={data.items} venues={venues} /> : null}
      {data && data.total > 0 ? (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total}
                    onChange={(p) => update({ page: p === 1 ? "" : String(p) })} />
      ) : null}
    </section>
  );
}
